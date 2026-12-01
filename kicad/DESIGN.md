# Quiz buzzer in real 74HC parts (design spec, fixed)

Reference: the Logisim circuit `../quiz-buzzer.circ` (v2) and `../v1/quiz-buzzer.circ`.
Logic, unchanged from Logisim:
- S1 = P1 AND NOT L2
- S2 = P2 AND NOT P1 AND NOT L1   (exact tie goes to P1)
- Latch n: L = NOR(RESET, nL), nL = NOR(Sn, L)  (a NOR SR latch, as in v1; RESET dominates while held, like v2's clear pin)
- LED1 = L1 AND CLK, LED2 = L2 AND CLK

Supply 5 V on J1 (pin 1 +5V, pin 2 GND). Every IC: VCC pin 14, GND pin 7.

| Ref | Part | Purpose |
|---|---|---|
| U1 | 74HC14 hex Schmitt inverter | NOT L2, NOT P1, NOT L1, and the blink clock oscillator |
| U2 | 74HC08 quad AND | S1, P2·¬P1, S2, LED1 gate |
| U3 | 74HC08 quad AND | LED2 gate (3 gates unused) |
| U4 | 74HC02 quad NOR | the two SR latches |
| SW1, SW2, SW3 | Tactile push button | P1, P2, RESET (to +5V when pressed) |
| R1, R2, R3 | 10 kΩ | Pull-downs so P1, P2, RESET read 0 when released |
| R4 | 100 kΩ | Oscillator feedback |
| C6 | 4.7 µF | Oscillator timing, about 2.5 Hz blink |
| R5, R6 | 1 kΩ | LED current limit, about 3 mA red and 2 mA blue, inside the 74HC08's rated 4 mA output |
| D1 | Red LED | P1 winner |
| D2 | Blue LED | P2 winner |
| C1–C4 | 100 nF ceramic | Decoupling, one per IC, close to pins 14 and 7 |
| C5 | 10 µF | Bulk supply capacitor at J1 |
| J1 | 2-pin header | 5 V input |

## Pin-by-pin wiring (net: pins)

| Net | Connections |
|---|---|
| +5V | J1.1, U1.14, U2.14, U3.14, U4.14, SW1.1, SW2.1, SW3.1, C1–C5 + side |
| GND | J1.2, U1.7, U2.7, U3.7, U4.7, R1.2, R2.2, R3.2, C1–C5 − side, C6.2, D1 cathode, D2 cathode, U1.11, U1.13, U3.4, U3.5, U3.9, U3.10, U3.12, U3.13 |
| P1 | SW1.2, R1.1, U1.3, U2.1 |
| P2 | SW2.2, R2.1, U2.4 |
| RESET | SW3.2, R3.1, U4.2, U4.8 |
| nL2 | U1.2, U2.2 |
| nP1 | U1.4, U2.5 |
| nL1 | U1.6, U2.10 |
| S1 | U2.3, U4.5 |
| P2_NOT_P1 | U2.6, U2.9 |
| S2 | U2.8, U4.11 |
| L1 | U4.1, U4.6, U1.5, U2.12 |
| nQ1 | U4.4, U4.3 |
| L2 | U4.10, U4.12, U1.1, U3.1 |
| nQ2 | U4.13, U4.9 |
| CLK | U1.8, R4.1, U2.13, U3.2 |
| OSC | U1.9, R4.2, C6.1 |
| LED1_DRV | U2.11, R5.1 |
| LED2_DRV | U3.3, R6.1 |
| D1_A | R5.2, D1 anode |
| D2_A | R6.2, D2 anode |

Unused outputs (U1.10, U1.12, U3.6, U3.8, U3.11) stay unconnected; mark with no-connect flags.
Pinouts (DIP-14): 74HC08 1A1 1B2 1Y3 2A4 2B5 2Y6 GND7 3Y8 3A9 3B10 4Y11 4A12 4B13 VCC14.
74HC02 1Y1 1A2 1B3 2Y4 2A5 2B6 GND7 3A8 3B9 3Y10 4A11 4B12 4Y13 VCC14.
74HC14 1A1 1Y2 2A3 2Y4 3A5 3Y6 GND7 4Y8 4A9 5Y10 5A11 6Y12 6A13 VCC14.
Power-up: the NOR latches start in an unknown state, exactly like v1 before RESET. Press RESET once after power-up.
Tie: Logisim gives an exact tie to P1. In real chips, presses closer than about 20 ns can light both LEDs, because NOT P1 trails P2 by one gate delay. Human presses are never that close, and RESET clears it.
Bounce: the first contact edge sets the latch and lockout holds it, so the buttons need no debounce.
