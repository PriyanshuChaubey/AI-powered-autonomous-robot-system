"""Agent 5: review Agent 4 evidence and perform a bounded, validated repair.

A model-proposed sketch is never accepted just because it is syntactically JSON:
it must pass the existing pin-map and firmware validators and (when available)
Arduino CLI compilation. Failed candidates are discarded. This agent never
flashes the robot or sends movement commands.
"""
from __future__ import annotations
import json, shutil, subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import validators

SYSTEM = """You are Agent 5, a cautious embedded-firmware review and repair engineer.
Target: Arduino Uno R3 (ATmega328P). Use ONLY the supplied approved architecture
and pin map. Do not change the board, components, pin assignments, baud rate,
power assumptions, or safety behaviour. Do not add unsupported libraries.
Return one JSON object with keys: summary (string), repairs (array of objects
with issue_id, explanation), files (array containing exactly one object with
path, language, content). The file must be the complete corrected .ino sketch.
Do not include markdown fences. Preserve fail-safe motor stop, sensor timeout,
serial timeout, and non-blocking millis-based control. Never add arbitrary
serial command execution. If safe repair is not possible, return files: []."""


def _load(path: Path) -> dict[str, Any]:
    if not path.exists(): raise FileNotFoundError(f"Missing required Agent output: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict): raise ValueError(f"Invalid JSON object: {path}")
    return data


def _primary_sketch(firmware: dict[str, Any]) -> tuple[str, str]:
    for f in firmware.get("files", []):
        if isinstance(f, dict) and str(f.get("path", "")).lower().endswith(".ino"):
            return str(f["path"]), str(f.get("content", ""))
    raise ValueError("No .ino file found in Agent 3 firmware output")


def _validate_candidate(code: str, arch: dict[str, Any], out: Path, relative: str) -> list[dict[str, str]]:
    issues = validators.lint_firmware(code, arch)
    # Candidate must not contain any validator errors.
    return issues


def _compile(code_path: Path) -> dict[str, Any]:
    cli = shutil.which("arduino-cli")
    if not cli:
        return {"status": "not_available", "reason": "arduino-cli not installed; compile in Arduino IDE."}
    try:
        p = subprocess.run([cli, "compile", "--fqbn", "arduino:avr:uno", str(code_path.parent)],
                           capture_output=True, text=True, timeout=120)
        return {"status": "passed" if p.returncode == 0 else "failed",
                "return_code": p.returncode, "stdout": p.stdout[-4000:], "stderr": p.stderr[-4000:]}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"status": "failed", "reason": str(exc)}


def run(requirements: dict[str, Any] | None = None,
        architecture: dict[str, Any] | None = None,
        firmware: dict[str, Any] | None = None,
        testing_report: dict[str, Any] | None = None,
        llm: Any = None,
        out_dir: str | Path = "artifacts",
        max_repair_attempts: int = 1) -> dict[str, Any]:
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    requirements = requirements or _load(out / "1_requirements.json")
    architecture = architecture or _load(out / "2_architecture.json")
    firmware = firmware or _load(out / "firmware.json")
    testing_report = testing_report or _load(out / "4_testing_report.json")
    sketch_rel, original_code = _primary_sketch(firmware)

    checks = testing_report.get("checks", [])
    failures = [c for c in checks if c.get("status") == "failed" and c.get("severity", "error") == "error"]
    review = {
        "agent": "agent5_review_repair", "created_at": datetime.now(timezone.utc).isoformat(),
        "input_test_status": testing_report.get("overall_status", "unknown"),
        "issues_reviewed": failures,
        "decision": "no_repair_required" if not failures else "repair_required",
        "repair_attempted": False, "repair_applied": False,
        "repairs": [], "rejected_candidates": [],
        "final_status": "passed" if not failures else "needs_attention",
    }

    if failures and llm is not None and getattr(llm, "mode", "mock") != "mock" and max_repair_attempts > 0:
        issue_text = "\n".join(f"{x.get('id')} {x.get('name')}: {x.get('details')}" for x in failures)
        user = ("Repair the following failed validation findings. Return the complete corrected sketch only "
                "inside the required JSON structure.\n\nARCHITECTURE:\n" + json.dumps(architecture, indent=2)[:12000] +
                "\n\nREQUIREMENTS:\n" + json.dumps(requirements, indent=2)[:8000] +
                "\n\nCURRENT SKETCH:\n" + original_code[:18000] +
                "\n\nFAILED TESTS:\n" + issue_text)
        for attempt in range(1, max_repair_attempts + 1):
            review["repair_attempted"] = True
            try:
                candidate = llm.complete_json(SYSTEM, user, mock_key=None)
                files = candidate.get("files", [])
                if len(files) != 1 or not str(files[0].get("path", "")).lower().endswith(".ino"):
                    raise ValueError("Repair response must contain exactly one .ino file")
                code = files[0].get("content", "")
                if not isinstance(code, str) or not code.strip():
                    raise ValueError("Repair candidate is empty")
                candidate_issues = _validate_candidate(code, architecture, out, sketch_rel)
                candidate_errors = validators.errors(candidate_issues)
                if candidate_errors:
                    review["rejected_candidates"].append({"attempt": attempt, "reason": validators.format_report(candidate_errors)})
                    break
                # Compile candidate before replacing original, if compiler exists.
                temp_dir = out / "agent5_candidate" / "robot_controller"
                temp_dir.mkdir(parents=True, exist_ok=True)
                candidate_path = temp_dir / "robot_controller.ino"
                candidate_path.write_text(code, encoding="utf-8")
                compile_result = _compile(candidate_path)
                if compile_result["status"] == "failed":
                    review["rejected_candidates"].append({"attempt": attempt, "reason": compile_result.get("stderr", compile_result.get("reason", "compile failed"))})
                    break
                target = out / sketch_rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(code, encoding="utf-8")
                firmware["files"] = [dict(f, content=code) if str(f.get("path", "")).lower().endswith(".ino") else f for f in firmware.get("files", [])]
                firmware.setdefault("_meta", {})["agent5_repair_applied"] = True
                firmware["_meta"]["lint_status"] = "passed"
                (out / "firmware.json").write_text(json.dumps(firmware, indent=2), encoding="utf-8")
                review["repair_applied"] = True
                review["repairs"] = candidate.get("repairs", [])
                review["repair_summary"] = candidate.get("summary", "Validated firmware repair applied.")
                review["compile_after_repair"] = compile_result
                review["final_status"] = "repaired_pending_retest"
                review["retest_required"] = True
            except Exception as exc:
                review["rejected_candidates"].append({"attempt": attempt, "reason": f"{type(exc).__name__}: {exc}"})
            break
    elif failures:
        review["repair_note"] = ("No live LLM repair was attempted. In mock mode Agent 5 reports a repair plan "
                                 "instead of inventing modified firmware. Switch to live mode to request a candidate.")
        review["repairs"] = [{"issue_id": x.get("id"), "explanation": x.get("details"),
                              "action": "Correct the reported issue in the relevant upstream agent and rerun Agent 4."}
                             for x in failures]

    (out / "5_review_repair_report.json").write_text(json.dumps(review, indent=2), encoding="utf-8")
    lines = ["AGENT 5 - REVIEW & REPAIR REPORT", "="*45,
             f"Decision: {review['decision']}", f"Repair attempted: {review['repair_attempted']}",
             f"Repair applied: {review['repair_applied']}", f"Final status: {review['final_status']}", ""]
    for item in review.get("repairs", []): lines.append(f"- {item}")
    for item in review.get("rejected_candidates", []): lines.append(f"REJECTED: {item}")
    lines += ["", "A repaired sketch must be passed through Agent 4 again before approval.",
              "No firmware is uploaded to the physical robot by this agent."]
    (out / "5_review_repair_report.txt").write_text("\n".join(lines)+"\n", encoding="utf-8")
    print(f"[Agent 5] {review['final_status'].upper()}")
    return review

if __name__ == "__main__":
    result = run()
    raise SystemExit(0 if result["final_status"] in ("passed", "repaired_pending_retest") else 1)
