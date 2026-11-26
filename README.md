# Autonomous Building Management System | Final release

Arduino UNO R3 educational building automation prototype with autonomous environmental control, IR override, and a local Python/Flask supervisory dashboard.

## Install on macOS
1. Keep your working V3 files. Stop the old dashboard (Control+C) and turn off external power. Disconnect motor loads for initial tests.
2. Open `BMS_FINAL/BMS_FINAL.ino` in Arduino IDE. Select Arduino Uno and the current USB port. Install DHT sensor library (Adafruit, with Adafruit Unified Sensor), IRremote 4.x (developed against 4.7.1), and use the Arduino Servo, LiquidCrystal and EEPROM libraries. Verify and upload. Close Serial Monitor.
3. Copy `BMS_FINAL.py` into your existing `~/Desktop/BMS-Dashboard` directory. In Terminal:
   ```sh
   cd ~/Desktop/BMS-Dashboard
   source .venv/bin/activate
   python BMS_FINAL.py
   ```
   For a new environment: `python3 -m venv .venv`, activate it, then `python -m pip install -r requirements.txt` (or `python -m pip install flask pyserial`).
4. Browse to http://127.0.0.1:5001. With multiple serial devices use `python BMS_FINAL.py --port /dev/cu.usbmodem101` (replace with your actual port, found with `python -m serial.tools.list_ports`).

The service binds to loopback only. No cloud account, internet dependency or remote access. USB reconnection may reset the UNO; settings persist, but mode and software shutdown latch do not. Never rely on software shutdown as a physical emergency stop.

## Architecture
```mermaid
flowchart LR
  DHT[DHT11] --> UNO[Arduino UNO R3]
  LDR[Photoresistor] --> UNO
  IR[IR remote receiver] --> UNO
  UNO --> LCD[LCD1602]
  UNO --> FAN[L293D / fan]
  UNO --> SERVO[Servo damper]
  UNO --> LED[White LED / red LED]
  UNO --> BUZZ[Transistor / buzzer]
  UNO <-->|USB serial 9600 baud| PY[Python / Flask]
  PY <-->|Local HTTP| WEB[Browser dashboard]
  PY --> CSV[Local CSV logs]
  UNO <--> EE[EEPROM settings]
```

## Control and alarms
Defaults: ventilation begins at 75°F; additional stages at +5°F and +10°F (0/50/75/100% fan commands and 0/45/67/90° damper commands). Lighting turns on below 300 and off above 340 ADC counts. Alarm if temperature exceeds 90°F, humidity exceeds 70%, or sensor readings fail/stale. Acknowledge silences the buzzer, leaves the red LED lit, and resets when faults clear or a new fault occurs. Settings are range checked and stored in EEPROM only when changed. Threshold ranges: ventilation 65–85°F, heat 86–105°F and at least 10°F above ventilation, humidity 40–90%, darkness 100–900.

IR: POWER standby/wake, EQ manual, 0 auto (0x16 still to verify), 1–4 fan/damper levels, 5/6 lights on/off. Browser manual controls operate fan and damper independently. Software shutdown stops fan and lighting, commands damper closed, and disables alarm outputs; resume explicitly returns to AUTO. Hardware reset returns to AUTO. Diagnostic lasts 18 seconds: lighting, fan, servo, buzzer/red LED; cancel or shutdown from dashboard. It exercises outputs, not automatic proof of physical operation; sensor readings are live throughout. A real alarm may sound during diagnostics.

Data logging: `bms_final_readings.csv`, `bms_final_alarms.csv` beside Python file; use download links. Separate filenames protect V3 logs. Graphs show last 120 valid samples in current server session; alarm history loads latest 50 recorded events. Logging is only active when dashboard receives telemetry. Commands are sent over serial, not guaranteed applied until confirmed by telemetry. Uptime is Arduino runtime, not server runtime.

## Wiring
See [WIRING.md](WIRING.md) and [wiring.svg](wiring.svg). Fan speed and damper position are commanded values, not tachometer/position feedback. Software PWM is approximate and briefly interrupted by sensor reads/telemetry. DHT11 is a low-cost sensor, not calibrated instrumentation. This is a low-voltage educational prototype, not a life-safety or real building controller.

## Final acceptance checklist (not yet verified for final release)
- [ ] Compile/upload final firmware; confirm LCD and dashboard live readings.
- [ ] Test light on/off with sensor and manual control; confirm IR commands.
- [ ] With loads isolated, test fan and servo separately; inspect supply voltage and current capability.
- [ ] Test alarm using temporarily lowered humidity threshold (if ambient permits) or a safely induced sensor disconnect while unpowered; restore normal threshold and verify recovery. Never overheat hardware or expose it to water.
- [ ] Acknowledge alarm; verify red LED remains and buzzer stops; confirm new fault re-arms.
- [ ] Change ventilation threshold, reboot, verify settings retained, restore defaults.
- [ ] Confirm diagnostic sequence and cancellation; software shutdown and explicit resume.
- [ ] Unplug/reconnect USB; verify reconnect and note reset behavior. Export CSV; check history.
- [ ] Validate simultaneous motor operation with suitable regulated supply, inspect wiring and temperatures, and document actual results before final assembly.

## Resume draft (verify final features before claiming)
**Autonomous Building Management System — Arduino/C++, Python, Flask**
- Developed an embedded environmental control prototype using temperature, humidity and light sensors, staged ventilation, servo-driven damper, and audible/visual fault alerts.
- Built a local supervisory dashboard with bidirectional USB serial communication, live trends, browser-based manual controls, and CSV data logging.
- Implemented configurable control thresholds, persistent EEPROM settings, alarm acknowledgment, and diagnostic routines (claim after final validation).

## GitHub
Create a repository, upload the source, README, wiring reference and your own project photos. Exclude `.venv`, personal logs, and `__pycache__`. Add photos and measured test results after acceptance testing. No repository has been published by this package.



## Project Demonstrations

Watch the system operate in real time:

- [Full System Demonstration]((https://youtube.com/shorts/tilnjQ5o3qY?feature=share))
- [Automatic Lighting](https://youtube.com/shorts/ASgoHSvsO4Q?feature=share)
- [Ventilation and Damper Control] (https://youtube.com/shorts/jFOuxmyJkxw?feature=share)
- [Alarm Detection and Acknowledgment](https://youtube.com/shorts/1oRGBJlvLOw?feature=share)
- [Live Dashboard and Manual Controls](https://youtube.com/shorts/5Gi2GDq1d-s?feature=share))
