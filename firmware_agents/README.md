# AI-Powered Autonomous Robot System — Three-Agent Pipeline

This folder contains the current Arduino Uno R3 implementation of Agents 1–3 and a Streamlit presentation UI.

## Run the presentation UI

From this `firmware_agents` folder:

```bash
pip install streamlit
streamlit run app.py
```

A browser page opens. Enter a robot mission in the text area and click **Run Agents 1–3**.
The page displays the output of each agent separately:

1. **Agent 1 — Requirements Analyst:** functional/non-functional requirements, hardware requirements and acceptance tests.
2. **Agent 2 — System Architect:** components, power requirements, safety behaviour and validated Arduino pin map.
3. **Agent 3 — Firmware Engineer:** generated Arduino `.ino` sketch and firmware lint status.

The UI also provides downloads for the requirements JSON, architecture JSON and Arduino sketch.

## Important: Mock preview vs Live LLM

- **Mock preview** uses fixed golden examples in `mock_data.py`. It is useful for testing the UI and demonstrating the pipeline sequence, but its output does not change when the user changes the mission.
- **Live LLM** processes the actual mission using an OpenAI-compatible API or Ollama. Configure the provider, base URL, model and (where required) API key in the UI sidebar.

For a live OpenAI-compatible run, the default base URL is `https://api.openai.com/v1`. For Groq or another compatible service, enter that provider's compatible base URL and model. API usage may incur charges.

## Run the original command-line pipeline

```bash
python pipeline.py
```

By default, the pipeline reads `examples/mission.txt`. You can provide a different mission file:

```bash
python pipeline.py path/to/mission.txt
```

To force the deterministic mock outputs:

```bash
python pipeline.py --mock
```

## Agent flow

```text
User mission
    |
    v
Agent 1 — Requirements Analyst
    |  1_requirements.json
    v
Agent 2 — System Architect
    |  2_architecture.json + pin_map_report.txt
    v
Agent 3 — Firmware Engineer
       robot_controller.ino + firmware_lint_report.txt
```

The pipeline uses the hardware inventory in `hardware_catalog.json` and prompts in `prompts.py`.
Agent 2 validates the pin map against the catalog. Agent 3 generates firmware from the validated architecture and runs static lint checks.

## Target hardware

The current source code and prompts target **Arduino Uno R3 (ATmega328P)**, with:
- L298N dual H-bridge motor driver
- HC-SR04 ultrasonic sensor
- MG995 servo
- Two DC geared motors and two-wheel chassis

The MG995 requires a separate regulated 5–6 V supply with adequate current. The motors require an external supply matched to their ratings. Relevant grounds must be connected together. Do not assume the battery configuration until it is confirmed.

## Current implementation boundary

Agents 1–3 are implemented in the supplied pipeline. Agents 4 (Testing & Validation) and 5 (Review & Repair) are planned and are not invoked by this UI. Firmware compilation/linting is not proof of correct physical operation. Verify wiring and power, compile in Arduino IDE, and test with the wheels lifted before floor testing.

## Files

| File | Purpose |
|---|---|
| `app.py` | Streamlit UI for entering the mission and viewing each agent's output |
| `pipeline.py` | Command-line orchestration of Agents 1–3 |
| `agent1_requirements.py` | Mission to structured requirements |
| `agent2_architecture.py` | Requirements to hardware architecture and validated pin map |
| `agent3_firmware.py` | Architecture to Arduino firmware and lint |
| `prompts.py` | System and user prompts for all three agents |
| `validators.py` | Hardware pin-map and firmware checks |
| `llm.py` | Mock, OpenAI-compatible and Ollama model client |
| `mock_data.py` | Fixed sample outputs for mock preview |
| `hardware_catalog.json` | Arduino Uno hardware inventory and constraints |

## Five-agent pipeline (Agents 4 and 5 added)

The workflow now runs in this order:

1. `agent1_requirements.py` — generates `1_requirements.json`.
2. `agent2_architecture.py` — generates `2_architecture.json` and the pin-map report.
3. `agent3_firmware.py` — generates the Arduino sketch and firmware lint report.
4. `agent4_testing.py` — checks the approved pin map, firmware lint, requirement traceability, acceptance-test presence, and (when installed) compiles the sketch with Arduino CLI. Results are saved as `4_testing_report.json` and `.txt`.
5. `agent5_review_repair.py` — reviews Agent 4 failures. In live LLM mode it may propose one complete sketch repair; the candidate is accepted only if static validation passes and Arduino CLI compilation passes when available. It saves `5_review_repair_report.json` and `.txt`.

If Agent 5 applies a repair, the pipeline automatically runs Agent 4 again. A repaired sketch is not considered approved until this re-test passes. Agent 5 never uploads firmware or controls the physical robot.

### Run the complete pipeline

From this `firmware_agents` directory:

```bash
python pipeline.py --mock
```

For live model mode, configure the same environment variables used by the existing agents:

```powershell
$env:FIRM_LLM_MODE="openai"
$env:FIRM_LLM_API_KEY="YOUR_API_KEY"
$env:FIRM_LLM_MODEL="gpt-4o-mini"
python pipeline.py
```

For actual Arduino Uno compilation inside Agent 4/5, install Arduino CLI and the AVR core first:

```powershell
arduino-cli core update-index
arduino-cli core install arduino:avr
```

Without Arduino CLI, the compilation check is explicitly marked `skipped`; open the `.ino` sketch in Arduino IDE and click Verify. Static checks are not proof of physical robot behaviour. Test wiring and power carefully, then test with wheels lifted before any floor test.
