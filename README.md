# Autonomous Building Management System (BMS)

**Embedded systems · Building automation · Environmental monitoring · Supervisory control**

![Arduino](https://img.shields.io/badge/Arduino-UNO_R3-00878F?logo=arduino&logoColor=white)
![C++](https://img.shields.io/badge/Firmware-C%2B%2B-00599C?logo=cplusplus&logoColor=white)
![Python](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-Local_dashboard-222222?logo=flask&logoColor=white)

## Overview

An Arduino-based, low-voltage building automation prototype that monitors environmental conditions and autonomously controls ventilation, lighting, and fault alerts. A local web dashboard provides real-time monitoring, manual actuator control, configurable automation thresholds, and historical data logging.

The project demonstrates integration across digital and analog electronics, embedded firmware, motor control, serial communication, and web software. The Arduino executes the automation logic independently of the dashboard, allowing automatic operation to continue without a browser connection.

## Project demonstrations

Watch the physical hardware and software operate together. Each link opens a short demonstration video.

| Demonstration | Video |
| --- | --- |
| Automatic lighting and photoresistor response | [Watch demonstration](https://youtube.com/shorts/ASgoHSvsO4Q?feature=share) |
| Ventilation and damper control | [Watch demonstration](https://youtube.com/shorts/jFOuxmyJkxw?feature=share) |
| Alarm detection and acknowledgment | [Watch demonstration](https://youtube.com/shorts/1oRGBJlvLOw?feature=share) |
| Live dashboard and manual controls | [Watch demonstration](https://youtube.com/shorts/5Gi2GDq1d-s?feature=share) |
| Additional demonstration 1 | [Watch demonstration](https://youtube.com/shorts/zCkk4-dsXfk?feature=share) |
| Additional demonstration 2 | [Watch demonstration](https://youtube.com/shorts/4bEdqgZ2k4M?feature=share) |

<!-- Optional: after uploading your photos with the matching filenames, remove the comment markers around the following gallery.
## Project gallery

![Complete BMS prototype and live dashboard](project-overview.jpg)

| Hardware prototype | LCD display |
| --- | --- |
| ![Hardware](hardware.jpg) | ![LCD](lcd-display.jpg) |

| Ventilation assembly | Automatic lighting |
| --- | --- |
| ![Fan and servo](ventilation.jpg) | ![Automatic lighting](automatic-lighting.jpg) |

![Live supervisory dashboard](dashboard.png)
-->

## Core functionality

| Subsystem | Functionality |
| --- | --- |
| Environmental sensing | DHT11 temperature and humidity readings; analog photoresistor for ambient light |
| Ventilation | Four fan duty-cycle settings and four servo damper positions based on temperature |
| Lighting | Automatic LED control with hysteresis to reduce switching near the light threshold |
| Operator controls | IR remote and browser-based automatic/manual mode selection and actuator control |
| Local interface | 16×2 LCD displaying environmental readings, mode, and alarm information |
| Alarm management | Visual and audible alerts for excessive temperature, humidity, and sensor faults; buzzer acknowledgment |
| Configuration | Adjustable thresholds with range checking and persistent Arduino EEPROM storage |
| Diagnostics | Timed actuator test sequence, uptime reporting, and software shutdown/resume |
| Supervisory dashboard | Live telemetry, trend charts, commanded-state visualization, and connection status |
| Data acquisition | Timestamped sensor readings and alarm events, stored locally and exportable as CSV |
| Communication recovery | Automatic serial reconnection after errors or a prolonged lack of valid telemetry |

## System architecture

```mermaid
flowchart LR
    DHT[Temperature / humidity sensor] --> MCU[Arduino UNO R3]
    LDR[Photoresistor] --> MCU
    IR[IR remote receiver] --> MCU
    MCU <--> EE[EEPROM settings]
    MCU --> LCD[16x2 LCD]
    MCU --> DRIVER[L293D motor driver]
    DRIVER --> FAN[DC fan]
    MCU --> SERVO[Servo damper]
    MCU --> LIGHT[Lighting LED]
    MCU --> ALARM[Warning LED / buzzer circuit]
    MCU <-->|USB serial - 9600 baud| SERVER[Python / Flask server]
    SERVER <-->|Local HTTP| UI[Browser dashboard]
    SERVER --> CSV[CSV data and alarm records]
```

The firmware handles sensor acquisition, autonomous control, IR commands, persistent settings, and physical outputs. Python receives and parses serial telemetry, logs records, and exposes local HTTP endpoints for the browser interface. Commands travel back to the microcontroller through the same serial connection.

## Hardware and software

| Hardware | Purpose |
| --- | --- |
| Arduino UNO R3 | Embedded controller |
| DHT11 | Temperature and humidity sensing |
| Photoresistor and 10 kΩ resistor | Analog light sensing via voltage divider |
| L293D and DC motor | Fan drive and ventilation demonstration |
| SG90 servo | Motorized damper demonstration |
| LCD1602 and potentiometer | Local status display and contrast adjustment |
| IR receiver and remote | Local manual override |
| White and red LEDs | Lighting and alarm indication |
| Active buzzer, 2N2222A-family transistor, and rectifier diode | Audible alarm output and transistor switching circuit |
| Breadboards, resistors, jumpers, regulated external power | Circuit integration and power distribution |

**Software:** Arduino C/C++, Arduino IDE, DHT sensor library, IRremote, Servo, LiquidCrystal, EEPROM, Python 3, Flask, PySerial, HTML, CSS, and JavaScript.

For detailed pin assignments and wiring, see [WIRING.md](WIRING.md) and the [functional wiring diagram](wiring.svg).

## Automation logic

### Temperature-based ventilation

Default control thresholds (adjustable through the dashboard):

| Temperature | Fan duty-cycle command | Damper angle command |
| --- | ---: | ---: |
| Below 75°F | 0% | 0° |
| 75°F to below 80°F | 50% | 45° |
| 80°F to below 85°F | 75% | 67° |
| 85°F and above | 100% | 90° |

Fan percentages are commanded duty cycles, not measured RPM. Damper angles are commanded servo positions, not independent position measurements.

### Automatic lighting

The photoresistor voltage divider is sampled through the Arduino's analog input. With default settings, the white LED turns on below 300 ADC counts and turns off above 340 counts. Between those thresholds, the previous lighting state is retained.

### Alarm management

Default alarm conditions are temperature above 90°F, humidity above 70%, or invalid/stale environmental sensor data. Active alarms pulse the red LED and buzzer. Acknowledgment silences the buzzer while retaining a steady visual warning. Acknowledgment resets when faults clear or a new fault appears. In automatic mode, an environmental sensor fault stops the fan and commands the damper closed.

### Operating modes

- **AUTO:** Firmware manages ventilation and lighting based on sensor inputs.
- **MANUAL:** Fan, damper, and lighting commands can be issued through the dashboard or IR remote; environmental alarms remain active.
- **TEST:** An 18-second diagnostic sequence exercises the outputs.
- **STANDBY:** Fan and lighting are switched off, damper closure is commanded, and alarm outputs are disabled. Software shutdown can be cleared using the resume command; a hardware reset returns to AUTO.

## Engineering challenges and solutions

| Challenge | Engineering approach |
| --- | --- |
| PWM timer conflicts between libraries | Used software-generated PWM for the L293D enable signal to avoid the IRremote hardware timer conflict. |
| Lighting instability near a threshold | Introduced a 40-count hysteresis band around the light-switching logic. |
| Motor and servo power requirements | Separated regulated actuator power from the Arduino logic supply while maintaining a common ground. |
| Loss of USB telemetry | Diagnosed serial communication with a minimal Arduino sketch and raw Python serial reads; added a telemetry timeout and automatic reconnection to the dashboard. |
| Sensor connection faults | Added invalid/stale reading detection, visual and audible warning, and a defined automatic ventilation response. |
| Configuration persistence | Validated settings before applying them and stored changes in EEPROM to retain thresholds across resets. |

## Getting started

### 1. Arduino firmware

1. Install Arduino IDE and select **Arduino Uno** and the correct USB serial port.
2. Install the Adafruit DHT sensor library (including Adafruit Unified Sensor), Arduino-IRremote 4.x, and Servo. The firmware also uses LiquidCrystal and EEPROM.
3. Build the circuit using the wiring reference. Disconnect external actuator power while uploading.
4. Open `BMS_FINAL.ino` in Arduino IDE, verify, and upload. Arduino may require the sketch to be inside a folder with the same base name (`BMS_FINAL`).
5. Close Arduino IDE's Serial Monitor to release the serial connection.

### 2. Dashboard installation (macOS)

From a terminal in the repository directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python BMS_FINAL_reconnect.py
```

If more than one serial device is detected, list available ports and select the Arduino explicitly:

```bash
python -m serial.tools.list_ports
python BMS_FINAL_reconnect.py --port /dev/cu.usbmodem101
```

Replace the example port with the port reported on your computer. Open [http://127.0.0.1:5001](http://127.0.0.1:5001) in a browser. Leave the terminal running. The server binds to the local machine; no cloud service is required.

### 3. Data logging

The dashboard writes `bms_final_readings.csv` and `bms_final_alarms.csv` alongside the Python script while receiving telemetry. Both files can be downloaded through the browser interface. The live trend charts display up to 120 valid samples from the current dashboard session.

## Repository files

| File | Description |
| --- | --- |
| `BMS_FINAL.ino` | Arduino firmware and autonomous control logic |
| `BMS_FINAL_reconnect.py` | Final Flask dashboard with improved serial recovery |
| `WIRING.md` | Component list and pin assignments |
| `wiring.svg` | Functional wiring diagram |
| `requirements.txt` | Python dependencies |
| `.gitignore` | Excludes local environments and generated files |

## Scope and limitations

This project is an educational engineering prototype, not a certified building controller or life-safety system. It uses low-voltage demonstration loads and uncalibrated environmental sensors. Software PWM is approximate, and displayed actuator states are commands rather than measured mechanical feedback. A software shutdown is not a physical emergency disconnect, and a hardware reset restores AUTO mode. External power must be appropriately rated for motor stall current, and the Arduino and external positive supply rails must remain separate with a shared ground.

The demonstrations showcase prototype functionality; they do not establish commercial reliability, calibrated accuracy, or quantified energy savings.

