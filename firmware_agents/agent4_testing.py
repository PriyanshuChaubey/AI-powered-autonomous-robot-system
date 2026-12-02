"""Agent 4: deterministic validation and test reporting for Agents 1-3.

Runs offline checks using the project's existing validators. If arduino-cli is
installed, it also compiles the generated sketch for Arduino Uno. No robot
movement commands are sent and no hardware is assumed to be connected.
"""
from __future__ import annotations
import json, re, shutil, subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import validators


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Required Agent output missing: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {path.name}")
    return data


def _source_from_firmware(firmware: dict[str, Any]) -> tuple[str, str]:
    for item in firmware.get("files", []):
        if isinstance(item, dict) and str(item.get("path", "")).lower().endswith(".ino"):
            return str(item.get("path")), str(item.get("content", ""))
    raise ValueError("Agent 3 firmware.json does not contain an .ino sketch")


def _add(results: list[dict[str, Any]], test_id: str, name: str,
         passed: bool, details: str, severity: str = "error") -> None:
    results.append({"id": test_id, "name": name,
                    "status": "passed" if passed else "failed",
                    "severity": severity, "details": details})


def run(requirements: dict[str, Any] | None = None,
        architecture: dict[str, Any] | None = None,
        firmware: dict[str, Any] | None = None,
        catalog: dict[str, Any] | None = None,
        out_dir: str | Path = "artifacts",
        compile_sketch: bool = True) -> dict[str, Any]:
    """Validate in-memory Agent outputs; missing arguments load standard artifacts."""
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    requirements = requirements or _read_json(out / "1_requirements.json")
    architecture = architecture or _read_json(out / "2_architecture.json")
    firmware = firmware or _read_json(out / "firmware.json")
    if catalog is None:
        catalog_path = Path(__file__).resolve().parent / "hardware_catalog.json"
        catalog = _read_json(catalog_path)

    sketch_rel, code = _source_from_firmware(firmware)
    checks: list[dict[str, Any]] = []

    board = architecture.get("board", "")
    board_name = board.get("name", "") if isinstance(board, dict) else str(board)
    _add(checks, "A4-01", "Architecture targets Arduino Uno R3",
         "uno" in board_name.lower(), f"Detected board: {board_name or 'not specified'}")

    pin_issues = validators.check_pin_map(architecture, catalog)
    pin_errors = validators.errors(pin_issues)
    _add(checks, "A4-02", "Architecture pin map validation", not pin_errors,
         validators.format_report(pin_issues) if pin_issues else "All pin assignments satisfy catalog constraints.")

    lint_issues = validators.lint_firmware(code, architecture)
    lint_errors = validators.errors(lint_issues)
    _add(checks, "A4-03", "Firmware static lint", not lint_errors,
         validators.format_report(lint_issues) if lint_issues else "No static lint issues detected.")

    req_ids = [str(x.get("id")) for x in requirements.get("functional_requirements", []) if isinstance(x, dict) and x.get("id")]
    _add(checks, "A4-04", "Functional requirements are identified", bool(req_ids),
         f"Found {len(req_ids)} functional requirement(s): {', '.join(req_ids) if req_ids else 'none'}")

    acceptance = requirements.get("acceptance_tests", [])
    _add(checks, "A4-05", "Acceptance tests are defined", bool(acceptance),
         f"Found {len(acceptance)} acceptance test(s).")

    # Traceability is a review aid, not proof of execution on the physical robot.
    required_terms = {
        "motor control": ("motor", "MOTOR_"),
        "ultrasonic sensing": ("sonar", "SONAR_"),
        "safe stop": ("stop", "stop"),
        "serial communication": ("serial", "Serial.begin"),
    }
    for idx, (label, (req_word, code_word)) in enumerate(required_terms.items(), start=6):
        req_text = " ".join(str(x.get("text", "")) for x in requirements.get("functional_requirements", []) if isinstance(x, dict)).lower()
        relevant = req_word in req_text
        present = code_word.lower() in code.lower()
        _add(checks, f"A4-{idx:02d}", f"Traceability: {label}", (not relevant) or present,
             "Relevant requirement appears represented in firmware." if (not relevant or present) else f"Requirement mentions {req_word}, but expected firmware marker {code_word!r} was not found.", "error")

    compile_result: dict[str, Any]
    cli = shutil.which("arduino-cli") if compile_sketch else None
    if not compile_sketch:
        compile_result = {"status": "skipped", "reason": "Compilation disabled by caller."}
    elif not cli:
        compile_result = {"status": "not_available", "reason": "arduino-cli is not installed; compile the sketch in Arduino IDE."}
    else:
        sketch_path = out / sketch_rel
        # Ensure a real file exists in the expected artifact directory.
        if not sketch_path.exists():
            fallback = out / "robot_controller" / "robot_controller.ino"
            sketch_path = fallback if fallback.exists() else sketch_path
        if not sketch_path.exists():
            compile_result = {"status": "failed", "reason": f"Sketch file not found: {sketch_path}"}
        else:
            try:
                proc = subprocess.run([cli, "compile", "--fqbn", "arduino:avr:uno", str(sketch_path.parent)],
                                      capture_output=True, text=True, timeout=120)
                compile_result = {"status": "passed" if proc.returncode == 0 else "failed",
                                  "return_code": proc.returncode,
                                  "stdout": proc.stdout[-5000:], "stderr": proc.stderr[-5000:]}
            except (subprocess.TimeoutExpired, OSError) as exc:
                compile_result = {"status": "failed", "reason": str(exc)}
    _add(checks, "A4-10", "Arduino Uno compilation", compile_result["status"] == "passed",
         compile_result.get("reason", "arduino-cli compile completed."), "warning" if compile_result["status"] != "failed" else "error")
    if compile_result["status"] in ("not_available", "skipped"):
        checks[-1]["status"] = "skipped"

    failed = [x for x in checks if x["status"] == "failed"]
    skipped = [x for x in checks if x["status"] == "skipped"]
    warnings = [x for x in checks if x["severity"] == "warning" and x["status"] == "failed"]
    report = {
        "agent": "agent4_testing", "created_at": datetime.now(timezone.utc).isoformat(),
        "target_board": "Arduino Uno R3 (ATmega328P)", "sketch": sketch_rel,
        "overall_status": "passed" if not failed else "failed",
        "summary": {"total": len(checks), "passed": sum(x["status"] == "passed" for x in checks), "failed": len(failed), "skipped": len(skipped), "warnings": len(warnings)},
        "checks": checks, "pin_map_issues": pin_issues, "firmware_lint_issues": lint_issues,
        "compile": compile_result,
        "limitations": ["Static checks do not prove physical robot behaviour.",
                        "Sensor accuracy, motor direction, servo power and obstacle stopping require hardware tests."],
    }
    (out / "4_testing_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    lines = ["AGENT 4 - TESTING & VALIDATION REPORT", "="*48,
             f"Overall status: {report['overall_status'].upper()}",
             f"Passed: {report['summary']['passed']} | Failed: {report['summary']['failed']} | Skipped: {report['summary']['skipped']}", ""]
    for c in checks:
        lines.append(f"[{c['status'].upper()}] {c['id']} {c['name']}: {c['details']}")
    lines += ["", f"Arduino CLI: {compile_result['status']}", str(compile_result.get('reason',''))]
    (out / "4_testing_report.txt").write_text("\n".join(lines)+"\n", encoding="utf-8")
    print(f"[Agent 4] {report['overall_status'].upper()} - {report['summary']['passed']} passed, {report['summary']['failed']} failed, {report['summary']['skipped']} skipped")
    return report

if __name__ == "__main__":
    result = run()
    raise SystemExit(0 if result["overall_status"] == "passed" else 1)
