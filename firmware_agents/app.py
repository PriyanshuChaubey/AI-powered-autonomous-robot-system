"""
Streamlit UI for the Arduino Uno three-agent robotics pipeline.

Run from this folder:
    streamlit run app.py
"""

from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime
from pathlib import Path

import streamlit as st

import agent1_requirements
import agent2_architecture
import agent3_firmware
import agent4_testing
import agent5_review_repair
from llm import LLMClient

HERE = Path(__file__).resolve().parent
CATALOG_PATH = HERE / "hardware_catalog.json"


def load_catalog() -> dict:
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


def find_firmware_file(result: dict) -> tuple[str, str]:
    for item in result.get("files", []):
        if str(item.get("path", "")).lower().endswith(".ino"):
            return str(item.get("path")), str(item.get("content", ""))
    return "firmware.cpp", ""


st.set_page_config(
    page_title="AI Robot Engineering Pipeline",
    page_icon="🤖",
    layout="wide",
)

st.title("🤖 AI-Powered Autonomous Robot System")
st.caption("Five-agent engineering pipeline · Requirements → Architecture → Firmware → Testing → Review & Repair")

with st.sidebar:
    st.header("Model settings")
    mode_label = st.radio(
        "Execution mode",
        ["Mock preview", "Live LLM"],
        help="Mock preview uses fixed example outputs. Live LLM sends your mission to the configured model.",
    )
    st.divider()
    st.markdown("**Live model configuration**")
    provider = st.selectbox("Provider", ["OpenAI-compatible API", "Ollama"])
    default_base = "https://api.openai.com/v1" if provider == "OpenAI-compatible API" else "http://localhost:11434/v1"
    base_url = st.text_input("API base URL", value=default_base)
    model_name = st.text_input("Model name", value="gpt-4o-mini" if provider == "OpenAI-compatible API" else "llama3.1")
    api_key = ""
    if provider == "OpenAI-compatible API":
        api_key = st.text_input("API key", type="password", help="Used only for this Streamlit session; do not share your key.")
    st.caption("For Groq or another compatible provider, enter its compatible base URL and model name.")

st.markdown(
    """
    Enter one high-level robot mission below. The system passes the result of
    each agent to the next agent automatically. The physical target is **Arduino Uno R3**.
    """
)

default_mission = (
    "Build a two-wheeled autonomous robot using an Arduino Uno R3. "
    "Use an L298N motor driver to control two DC gear motors. "
    "Use an HC-SR04 ultrasonic sensor mounted on an MG995 servo to scan "
    "left, front and right for obstacles. Stop both motors when an obstacle "
    "is within a safe distance. Communicate with a Python computer over USB "
    "serial at 115200 baud. Use safe startup, sensor-timeout and communication-timeout behaviour."
)

with st.form("mission_form"):
    mission = st.text_area(
        "User mission / prompt",
        value=default_mission,
        height=150,
        placeholder="Describe what the robot should do, the hardware available, and any constraints...",
    )
    submitted = st.form_submit_button("▶ Run Agents 1–5", type="primary", use_container_width=True)

if mode_label == "Mock preview":
    st.info(
        "Mock preview mode: the agents return fixed, prewritten example outputs from mock_data.py. "
        "It is useful for demonstrating the screen and pipeline flow, but the outputs do not change "
        "based on the mission you type. Choose Live LLM to process your actual prompt."
    )

if submitted:
    if not mission.strip():
        st.error("Please enter a robot mission before running the agents.")
        st.stop()

    llm = LLMClient.from_env()
    if mode_label == "Mock preview":
        llm.mode = "mock"
    else:
        llm.mode = "openai" if provider == "OpenAI-compatible API" else "ollama"
        llm.base_url = base_url.strip().rstrip("/")
        llm.model = model_name.strip()
        llm.api_key = api_key.strip()
        if not llm.model:
            st.error("Please enter a model name.")
            st.stop()
        if llm.mode == "openai" and not llm.api_key:
            st.error("Enter an API key for the selected OpenAI-compatible provider.")
            st.stop()

    catalog = load_catalog()
    run_dir = HERE / "artifacts" / "ui_runs" / datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)

    try:
        with st.status("Running the five-agent pipeline...", expanded=True) as status:
            st.write("**Agent 1 — Requirements Analyst:** converting your mission into structured requirements.")
            req = agent1_requirements.run(
                mission, catalog, llm, run_dir / "1_requirements.json"
            )
            st.write(f"Agent 1 complete: {len(req.get('functional_requirements', []))} functional requirements.")

            st.write("**Agent 2 — System Architect:** designing components, power plan and Arduino pin map.")
            arch = agent2_architecture.run(
                req,
                catalog,
                llm,
                str(run_dir / "2_architecture.json"),
                str(run_dir / "pin_map_report.txt"),
            )
            st.write(f"Agent 2 complete: {len(arch.get('pin_map', []))} pin assignments validated.")

            st.write("**Agent 3 — Firmware Engineer:** generating Arduino code and running firmware lint checks.")
            firmware = agent3_firmware.run(
                arch,
                llm,
                run_dir / "robot_controller",
                run_dir / "firmware_lint_report.txt",
            )
            sketch_name, sketch_code = find_firmware_file(firmware)
            st.write(f"Agent 3 complete: firmware lint {firmware.get('_meta', {}).get('lint_status', 'unknown')}.")
            st.write("**Agent 4 — Testing & Validation:** checking pin map, firmware lint, requirements traceability and optional Arduino CLI compilation.")
            testing = agent4_testing.run(req, arch, firmware, catalog, run_dir)
            st.write(f"Agent 4 complete: {testing['overall_status']} ({testing['summary']['passed']}/{testing['summary']['total']} checks passed).")

            st.write("**Agent 5 — Review & Repair:** reviewing failed checks and preparing a bounded repair when live LLM mode is enabled.")
            review = agent5_review_repair.run(req, arch, firmware, testing, llm, run_dir, max_repair_attempts=1)
            if review.get("repair_applied"):
                firmware = json.loads((run_dir / "firmware.json").read_text(encoding="utf-8"))
                testing = agent4_testing.run(req, arch, firmware, catalog, run_dir)
                review["retest_status"] = testing["overall_status"]
                review["final_status"] = "passed" if testing["overall_status"] == "passed" else "needs_attention"
                (run_dir / "5_review_repair_report.json").write_text(json.dumps(review, indent=2), encoding="utf-8")
            status.update(label="Agents 1–5 completed", state="complete", expanded=False)

        st.session_state["pipeline_result"] = {
            "mission": mission,
            "mode": llm.mode,
            "requirements": req,
            "architecture": arch,
            "firmware": firmware,
            "testing": testing,
            "review": review,
            "sketch_name": sketch_name,
            "sketch_code": sketch_code,
            "run_dir": str(run_dir),
        }
        st.success(f"Pipeline completed. Outputs saved in: {run_dir}")

    except Exception as exc:
        st.error(f"Pipeline stopped: {type(exc).__name__}: {exc}")
        st.info("Check the validation message above and the generated reports in the artifacts folder.")

result = st.session_state.get("pipeline_result")

if result:
    st.divider()
    st.subheader("Agent outputs")
    st.caption(f"Execution mode: {result['mode']} · Target: Arduino Uno R3")

    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
        "1 · Requirements",
        "2 · Architecture",
        "3 · Firmware",
        "4 · Testing",
        "5 · Review & Repair",
        "Run summary",
    ])

    with tab1:
        req = result["requirements"]
        c1, c2, c3 = st.columns(3)
        c1.metric("Functional requirements", len(req.get("functional_requirements", [])))
        c2.metric("Non-functional requirements", len(req.get("non_functional_requirements", [])))
        c3.metric("Acceptance tests", len(req.get("acceptance_tests", [])))

        st.markdown("**Mission understood by Agent 1**")
        st.write(req.get("mission", result["mission"]))
        st.markdown("**Functional requirements**")
        st.dataframe(req.get("functional_requirements", []), use_container_width=True, hide_index=True)
        st.markdown("**Non-functional requirements**")
        st.dataframe(req.get("non_functional_requirements", []), use_container_width=True, hide_index=True)
        st.markdown("**Hardware requirements**")
        st.dataframe(req.get("hardware_requirements", []), use_container_width=True, hide_index=True)
        st.markdown("**Acceptance tests (Given / When / Then)**")
        st.dataframe(req.get("acceptance_tests", []), use_container_width=True, hide_index=True)
        with st.expander("View complete Agent 1 JSON"):
            st.json(req)
        st.download_button(
            "Download Agent 1 requirements JSON",
            data=json.dumps(req, indent=2),
            file_name="1_requirements.json",
            mime="application/json",
        )

    with tab2:
        arch = result["architecture"]
        st.metric("Pin-map validation", arch.get("_meta", {}).get("pin_map_status", "not reported").upper())
        st.markdown("**System summary**")
        st.write(arch.get("summary", ""))
        st.markdown("**Selected components**")
        st.dataframe(arch.get("components", []), use_container_width=True, hide_index=True)
        st.markdown("**Arduino Uno pin map**")
        st.dataframe(arch.get("pin_map", []), use_container_width=True, hide_index=True)
        st.markdown("**Power requirements**")
        st.json(arch.get("power", {}))
        st.markdown("**Safety behaviour**")
        st.write(arch.get("safety", ""))
        with st.expander("View complete Agent 2 JSON"):
            st.json(arch)
        st.download_button(
            "Download Agent 2 architecture JSON",
            data=json.dumps(arch, indent=2),
            file_name="2_architecture.json",
            mime="application/json",
        )

    with tab3:
        fw = result["firmware"]
        meta = fw.get("_meta", {})
        a, b, c = st.columns(3)
        a.metric("Firmware lint", str(meta.get("lint_status", "unknown")).upper())
        b.metric("Repair rounds", meta.get("repair_rounds", 0))
        c.metric("Warnings", meta.get("warnings", 0))
        st.markdown(f"**Generated file:** `{result['sketch_name']}`")
        st.code(result["sketch_code"], language="cpp", line_numbers=True)
        st.download_button(
            "Download Arduino sketch (.ino)",
            data=result["sketch_code"],
            file_name="robot_controller.ino",
            mime="text/plain",
            type="primary",
        )
        with st.expander("View complete Agent 3 firmware JSON"):
            st.json(fw)

    with tab4:
        report = result["testing"]
        st.metric("Agent 4 status", report["overall_status"].upper())
        a, b, c = st.columns(3)
        a.metric("Passed", report["summary"]["passed"])
        b.metric("Failed", report["summary"]["failed"])
        c.metric("Total checks", report["summary"]["total"])
        st.dataframe(report.get("checks", []), use_container_width=True, hide_index=True)
        st.markdown("**Arduino CLI compilation**")
        st.json(report.get("compile", {}))
        with st.expander("Full Agent 4 report"):
            st.json(report)
        st.download_button("Download Agent 4 report", json.dumps(report, indent=2), "4_testing_report.json", "application/json")

    with tab5:
        review = result["review"]
        st.metric("Agent 5 final status", review.get("final_status", "unknown").upper())
        st.write("**Decision:**", review.get("decision", ""))
        st.write("**Repair attempted:**", review.get("repair_attempted", False))
        st.write("**Repair applied:**", review.get("repair_applied", False))
        st.json(review.get("repairs", []))
        if review.get("rejected_candidates"):
            st.warning("A proposed repair was rejected by validation.")
            st.json(review["rejected_candidates"])
        with st.expander("Full Agent 5 report"):
            st.json(review)
        st.download_button("Download Agent 5 report", json.dumps(review, indent=2), "5_review_repair_report.json", "application/json")

    with tab6:
        st.markdown("**Original user mission**")
        st.write(result["mission"])
        st.markdown("**Pipeline sequence**")
        st.success("Agent 1 → Agent 2 → Agent 3 → Agent 4 → Agent 5 → Agent 4 re-test (if repaired)")
        st.markdown("**Generated artifacts**")
        st.code(result["run_dir"])
        st.write("1. `1_requirements.json` — requirements and acceptance tests")
        st.write("2. `2_architecture.json` — components, power plan and validated pin map")
        st.write("3. `robot_controller/robot_controller.ino` — generated Arduino firmware")
        st.write("4. `4_testing_report.json` / `.txt` — Agent 4 test results")
        st.write("5. `5_review_repair_report.json` / `.txt` — Agent 5 review and repair results")
        st.write("6. `pin_map_report.txt` and `firmware_lint_report.txt` — earlier validation reports")
        st.warning(
            "A successful JSON validation or firmware lint does not prove that the physical robot "
            "works. Verify the wiring, power supplies, compile the sketch in Arduino IDE, and test safely "
            "with the wheels lifted before floor operation."
        )
else:
    st.info("Enter a mission and click **Run Agents 1–5**. The outputs from each agent will appear here in separate tabs.")
