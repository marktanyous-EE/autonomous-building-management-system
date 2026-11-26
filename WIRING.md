# Wiring and components
Existing UNO pin assignments, unchanged. Turn off USB and all external supplies before wiring. Use common ground across supplies; do not join Arduino +5V with external +5V. Verify module polarity and actual transistor pinout before powering. Rectangular 9V batteries are poor motor power sources; use a properly rated regulated 5V supply (2A is a starting point, verify actual stall current and driver ratings). Do not connect motors to GPIO directly.

| Component | Connections |
|---|---|
| DHT11 | Signal D2, 5V, GND; bare sensor needs pull-up per datasheet |
| LCD1602 | Pins 1 GND, 2 5V, 3 potentiometer wiper, 4 D12, 5 GND, 6 D11, 7–10 unused, 11 D10, 12 D8, 13 D7, 14 D4, 15 5V via 220Ω, 16 GND |
| Contrast potentiometer | Outer legs 5V/GND, center LCD pin 3 |
| L293D | Pin 1 D3, 2 D5, 7 D6, 3/6 motor, 16 Arduino 5V, 8 external regulated 5V, 4/5/12/13 GND. Unused channel inputs 10/15 and enable 9 GND. |
| White LED | D9 → 220Ω → anode, cathode GND |
| LDR | Arduino 5V → LDR → A0 node → 10kΩ → GND |
| SG90 | Signal A1, red external regulated 5V, brown common GND; check wire colors |
| IR receiver | Signal A2, 5V/GND (verify module markings) |
| Red LED | A3 → 220Ω → anode, cathode GND |
| Active buzzer | Positive external 5V; negative transistor collector; A4 → 1kΩ → base; emitter common GND; diode across buzzer, stripe at positive, other end collector |

Components: UNO R3, two breadboards, DHT11, LCD1602, contrast potentiometer, L293D, DC motor/fan, SG90, IR receiver/remote, LDR, white/red LEDs, active buzzer, 2N2222A-family transistor (verify exact E/B/C), rectifier diode, three 220Ω resistors, 1kΩ resistor, 10kΩ resistor, jumpers, regulated external power. Add decoupling appropriate to motor and supply. Verify each module's pinout and supply rating. Wiring reference is functional, not a physical breadboard placement map.
