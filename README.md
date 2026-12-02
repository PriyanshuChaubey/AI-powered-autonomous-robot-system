# AI-Powered Autonomous Robot System

An AI-powered multi-agent engineering workflow that assists in developing a two-wheel robotic system. The project uses five specialised AI agents to analyse requirements, design the system architecture, generate Arduino firmware, validate generated outputs, and review potential issues.

The workflow is coordinated using Python, with Streamlit providing the user interface and JSON files supporting structured communication between agents.

## Project Overview

Developing a robotic system involves multiple engineering stages, including requirement analysis, hardware selection, architecture design, firmware development, testing and debugging.

This project addresses the coordination of these stages through a five-agent AI workflow. Each agent performs a specific engineering task and passes its output to the next stage.

The target hardware platform is an Arduino-based two-wheel robot designed with obstacle-distance sensing and servo-based sensor positioning.

## System Workflow

```text
                 Mission Description
                         |
                         v
              [Streamlit User Interface]
                         |
                         v
                 [Python Orchestrator]
                         |
                         v
             Agent 1: Requirements Analyst
                         |
                         v
                1_requirements.json
                         |
                         v
               Agent 2: System Architect
                         |
                         v
                2_architecture.json
                 pin_map_report.txt
                         |
                         v
              Agent 3: Firmware Engineer
                         |
                         v
                robot_controller.ino
              firmware_lint_report.txt
                         |
                         v
           Agent 4: Testing and Validation
                         |
                         v
                Testing Report
                         |
                         v
             Agent 5: Review and Repair
                         |
                         v
                 Review Report
                         |
                         v
                   Run Summary
```

The Python orchestrator coordinates the execution sequence, while structured JSON artefacts transfer information between the agents.

## Five-Agent Architecture

### Agent 1 – Requirements Analyst

Converts the user's natural-language robot mission into structured engineering requirements.

Responsibilities:

- Understand the mission description.
- Generate functional requirements (FR).
- Generate non-functional requirements (NFR).
- Generate acceptance tests.
- Produce structured requirement outputs.

Recorded example output:

- 6 Functional Requirements
- 5 Non-Functional Requirements
- 5 Acceptance Tests

Output: `1_requirements.json`

### Agent 2 – System Architect

Converts the requirements into a hardware and software architecture.

Responsibilities:

- Identify the required hardware components.
- Define component interfaces.
- Generate the Arduino pin map.
- Provide hardware and power guidance.
- Define the system architecture and control logic.

Outputs:

- `2_architecture.json`
- `pin_map_report.txt`

### Agent 3 – Firmware Engineer

Generates Arduino C++ firmware based on the architecture.

Responsibilities:

- Generate motor-control functions.
- Implement ultrasonic distance measurement.
- Implement servo positioning.
- Handle serial commands.
- Include safe-stop behaviour.
- Perform firmware lint checks.

Outputs:

- `robot_controller.ino`
- `firmware_lint_report.txt`

### Agent 4 – Testing and Validation

Checks the generated architecture and firmware against the defined requirements and validation rules.

Responsibilities:

- Check the target Arduino board.
- Validate pin assignments.
- Perform firmware static/lint checks.
- Check requirement and acceptance-test traceability.
- Check compilation availability where supported.

Output: Testing and validation report.

### Agent 5 – Review and Repair

Reviews the validation results produced by Agent 4.

Responsibilities:

- Analyse validation results.
- Identify issues requiring correction.
- Decide whether a repair is necessary.
- Record the review decision.
- Support correction and re-validation when required.

Output: Review report.

In the recorded execution, Agent 5 returned `no_repair_required`. No repair was applied during that run.

---

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Agent implementation and orchestration |
| Streamlit | Interactive user interface |
| JSON | Structured communication between agents |
| Arduino C++ | Robot firmware |
| Arduino Uno R3 | Main robot controller |
| L298N | Dual DC motor driver |
| HC-SR04 | Ultrasonic distance measurement |
| SG90 | Servo-based sensor positioning |

## Hardware Components

| Component | Quantity | Function |
|---|---:|---|
| Arduino Uno R3 | 1 | Main controller |
| L298N Motor Driver | 1 | Controls two DC motors |
| DC Geared Motors | 2 | Robot movement |
| HC-SR04 Ultrasonic Sensor | 1 | Measures obstacle distance |
| SG90 Servo Motor | 1 | Positions the ultrasonic sensor |
| Two-Wheel Robot Chassis | 1 | Mechanical platform |
| Jumper Wires | As required | Electrical connections |
| Battery / Power Supply | As required | Powers the hardware |

## Arduino Pin Mapping

The following assignments are recorded in the project's architecture and firmware configuration.

| Signal | Arduino Uno Pin | Connection |
|---|---|---|
| L298N ENA | D5 | Motor A enable / PWM |
| L298N IN1 | D7 | Motor A direction |
| L298N IN2 | D8 | Motor A direction |
| L298N ENB | D6 | Motor B enable / PWM |
| L298N IN3 | D9 | Motor B direction |
| L298N IN4 | D10 | Motor B direction |
| HC-SR04 TRIG | D11 | Ultrasonic trigger |
| HC-SR04 ECHO | D12 | Ultrasonic echo |
| SG90 Signal | D13 | Servo signal |

The physical servo used in the project is SG90. Ensure that all architecture files, firmware configuration and generated reports consistently identify SG90.

## Firmware Functionality

The generated Arduino firmware includes:

- Independent control of the two DC motors.
- Forward and turning motor commands.
- Ultrasonic distance measurement.
- Servo positioning.
- USB serial communication.
- Robot-state and sensor telemetry.
- Safe-stop handling for invalid measurements or commands.

### Serial Commands

| Command | Function |
|---|---|
| `F` | Move forward |
| `R` | Turn right |
| `S` | Stop both motors |
| `C` | Centre the servo |
| `L` | Move the servo left |
| `Q` | Move the servo right |

Serial communication is configured at 115200 baud in the generated firmware.

**Current limitation:** The firmware uses serial commands from a computer. Complete standalone autonomous navigation has not yet been demonstrated.

---

## Testing and Validation Results

The recorded software validation run produced the following results:

| Validation Status | Count |
|---|---:|
| Passed | 9 |
| Failed | 0 |
| Skipped | 1 |
| Total | 10 |

The skipped check was Arduino Uno firmware compilation because Arduino CLI was unavailable in that execution environment.

The validation process includes checks related to:

- Arduino board target.
- Pin-map consistency.
- Firmware static lint.
- Functional requirements.
- Acceptance tests.
- Requirement-to-firmware traceability.

Agent 5 reviewed the validation report and recorded:

```text
no_repair_required
```

No repair was applied in that execution.

**Important:** These results represent software-level validation. They do not establish successful physical robot operation or autonomous navigation.

## Execution Modes

The Streamlit interface provides two execution modes:

### Mock Preview

- Uses predefined sample outputs.
- Allows the software workflow to be demonstrated without a live model API call.
- Useful for testing the agent pipeline and output structure.

### Live LLM

- Uses a configured compatible language-model provider.
- Generates outputs based on the supplied mission.
- Requires valid provider configuration and API credentials.

The execution mode should be identified when presenting results.

## Project Structure

The project contains the following main implementation areas:

```text
AI-Powered-Autonomous-Robot-System/
│
├── Streamlit Application
│
├── Agent 1 - Requirements Analyst
│
├── Agent 2 - System Architect
│
├── Agent 3 - Firmware Engineer
│
├── Agent 4 - Testing and Validation
│
├── Agent 5 - Review and Repair
│
├── Python Orchestrator
│
├── Hardware Configuration
│
├── Firmware
│   └── robot_controller.ino
│
├── Artifacts
│   ├── 1_requirements.json
│   ├── 2_architecture.json
│   ├── pin_map_report.txt
│   ├── firmware_lint_report.txt
│   ├── Testing Report
│   └── Review Report
│
└── README.md
```

This is a logical overview of the project structure; the actual folder and source filenames may differ.

## Current Implementation Status

### Implemented

- Five specialised AI agents.
- Python-based orchestration.
- Streamlit user interface.
- JSON-based agent communication.
- Requirements generation.
- Hardware architecture generation.
- Arduino firmware generation.
- Software testing and validation.
- Review and repair decision stage.
- Recorded mock-mode execution.

### Remaining Work

- Ensure SG90 configuration is consistent throughout the source code and generated artefacts.
- Compile the Arduino firmware.
- Verify physical wiring and power connections.
- Upload the firmware to the Arduino Uno R3.
- Test both DC motors independently.
- Test HC-SR04 distance measurements.
- Test SG90 servo positioning.
- Integrate and test serial communication.
- Conduct controlled obstacle-response tests.
- Complete physical robot validation.

## Future Enhancements

- Implement standalone autonomous navigation.
- Improve obstacle scanning and route selection.
- Add hardware-in-the-loop testing.
- Integrate automated Arduino compilation and upload checks.
- Improve agent feedback and correction mechanisms.
- Add real-time robot telemetry monitoring.
- Extend the framework to support additional microcontroller platforms.

## Conclusion

The AI-Powered Autonomous Robot System demonstrates a coordinated multi-agent approach to robot engineering. The five agents support requirements analysis, architecture generation, firmware development, software validation and review.

The Python orchestrator, Streamlit interface and structured JSON workflow have been implemented. The recorded software validation produced nine passed checks, zero failed checks and one skipped compilation check.

Physical integration, firmware deployment and hardware testing remain important next steps towards demonstrating the complete robotic system.
