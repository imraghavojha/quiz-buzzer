# Quiz buzzer hardware verification

Reviewed the December 1, 2026 version of `kicad/DESIGN.md` with SHA-256 `d88014d106a475fa255fae48cf9418952cb0992005da52c7030da3c280013e04`. This is a schematic-level review. The timing and LED currents below are estimates.

| Check | Result | Finding |
|---|---|---|
| Logic equivalence | **FAIL** | A simultaneous press gives P1 priority in both Logisim references. A pin-level simulation of the discrete circuit can latch both players. |
| IC pin numbers | **PASS** | All 56 pins match the TI N-package (PDIP-14) assignments, including supplies and unused gates. |
| Electrical design at 5 V | **FAIL** | The proposed LED loads exceed the current at which TI specifies the HC08 output-high voltage near 5 V. Use 1 kΩ for both LED resistors and remove the 150 Ω option. |

## Logic and test evidence

Logisim-evolution 5.1.0 ran 42 sequential vectors on each reference. The original circuits present buttons and LEDs. The CLI truth table had no pin columns, and the vector runner reported that P1 had no matching pin. In temporary copies, each button and LED was replaced at its existing connection by a test pin. Two output pins tapped the existing L1 and L2 wires. All gates, latch components, feedback wiring and the native clock were preserved. The vectors checked both latch outputs, the clock phase and both LEDs.

The board simulator read the IC pin nets from the reviewed wiring table, instantiated each TI gate by pin number and settled simultaneous events iteratively using inertial delays. It sampled the two sides of the oscillator thresholds at U1.9 to exercise both CLK phases. With HC14/HC08/HC02 gate delays of 12/10/9 ns, the results were as follows.

| Sequence | Logisim v1 and v2 | Discrete board model |
|---|---|---|
| Reset, P1 press and release, P2 attempts to win | L1 holds, LED1 follows CLK, L2 stays low | Pass |
| Reset after the P1 round, P2 press and release, P1 attempts to win | L2 holds, LED2 follows CLK, L1 stays low | Pass |
| Press P1 and P2 simultaneously after reset | Only L1 sets and remains set after release | **Both latch and both LEDs blink** |
| Hold RESET while either winner keeps pressing | Both latch outputs stay low across clock phases | Pass |
| Release RESET with the winning button still pressed | Held button wins again without a fresh edge | Pass |
| Release the winner's button before releasing RESET, then press the other button | Both outputs stay clear until the new press, then the other player wins | Pass |

**Tie mechanism.** At the simultaneous edge, P2 is already high at U2.4 while the old high value of nP1 still reaches U2.5. In the 12/10/9 ns run, U2.6 goes high at 10 ns, S2 pulses from 20 to 32 ns, L1 sets at 28 ns, and L2 sets at 38 ns. Both latches retain their state after the buttons are released. With a 6 ns inverter and the same AND and NOR delays, only P1 wins. The first delay set uses TI’s typical propagation times at 4.5 V. It illustrates a possible race, and actual 5 V pulse widths depend on parts, loads, thresholds and edge rates. The Logisim references use a single three-input AND with two inverted inputs for S2. The discrete design introduces a separately delayed nP1 signal. [TI HC14 §5.7](https://www.ti.com/lit/ds/symlink/sn74hc14.pdf) · [TI HC08 §5.7](https://www.ti.com/lit/ds/symlink/sn74hc08.pdf) · [TI HC02 §6.7](https://www.ti.com/lit/ds/symlink/sn74hc02.pdf)

**Correction.** State that near-coincident presses can latch both players on this board. If exclusive selection with deterministic tie priority is required, synchronize and sample both inputs using a common clock and store a single winner state. Define a tie as both inputs being observed in the same sample and give P1 priority in that case.

**Reset and bounce.** With S and RESET both high, the physical NOR pair has Q and its feedback output both low. RESET therefore clears the visible winner as in v2, where RESET also drives asynchronous clear. Releasing the two inputs together can race. For a clean new round, release both player buttons before releasing RESET. An isolated player's contact bounce after a successful set is harmless. That observation does not cover a bouncing RESET while a player is pressing or two nearly simultaneous players.

## PDIP wiring audit

All entries below are in ascending physical pin order for the N package. NC identifies a deliberately open output. The reviewed pin-name lists also match every row of TI’s pin-function tables. [TI SN74HC14, p. 3](https://www.ti.com/lit/ds/symlink/sn74hc14.pdf) · [TI SN74HC08, p. 3](https://www.ti.com/lit/ds/symlink/sn74hc08.pdf) · [TI SN74HC02, p. 3](https://www.ti.com/lit/ds/symlink/sn74hc02.pdf)

| IC | Pins 1 through 7 | Pins 8 through 14 |
|---|---|---|
| U1 HC14 | L2, nL2, P1, nP1, L1, nL1, GND | CLK, OSC, NC, GND, NC, GND, +5V |
| U2 HC08 | P1, nL2, S1, P2, nP1, P2_NOT_P1, GND | S2, P2_NOT_P1, nL1, LED1_DRV, L1, CLK, +5V |
| U3 HC08 | L2, CLK, LED2_DRV, GND, GND, NC, GND | NC, GND, GND, NC, GND, GND, +5V |
| U4 HC02 | L1, RESET, nQ1, nQ1, S1, L1, GND | RESET, nQ2, L2, S2, L2, nQ2, +5V |

## Electrical checks

- **LED drive.** At an ideal 5 V output, 330 Ω gives 9.1 mA red (2 V forward drop) and 6.1 mA blue (3 V). The proposed 150 Ω blue option gives 13.3 mA. Output droop reduces actual current. TI characterizes VOH at 4 mA source current at 4.5 V, guaranteeing at least 3.84 V from −40 to 85 °C. Its ±25 mA per-output figure is an absolute maximum. Fit 1 kΩ at R5 and R6 for approximately 3 mA red and 2 mA blue at nominal voltage. [TI SN74HC08 §§5.1, 5.5](https://www.ti.com/lit/ds/symlink/sn74hc08.pdf)
- **Blink oscillator.** R4 × C6 = 0.470 s. Interpolating TI’s typical 4.5 V and 6 V thresholds gives approximately 2.77 V rising and 1.73 V falling at 5 V. With rail-to-rail output, the charging interval is RC × ln[(5 − 1.73)/(5 − 2.77)] and the discharge interval is RC × ln(2.77/1.73). Their sum is about 0.40 s, or **2.5 Hz**. The stated 2.7 Hz is plausible as a rough estimate. Threshold spread and the effective capacitance and leakage of C6 determine the actual rate. [TI SN74HC14 §5.5](https://www.ti.com/lit/ds/symlink/sn74hc14.pdf)
- **Button pull-downs.** Each 10 kΩ pull-down draws 0.5 mA with its switch closed. Even 2 µA combined input leakage at a released two-input node produces only 20 mV. The values are suitable for short board connections. [TI HC08 §5.5](https://www.ti.com/lit/ds/symlink/sn74hc08.pdf) · [TI HC02 §6.5](https://www.ti.com/lit/ds/symlink/sn74hc02.pdf) · [TI HC14 §5.5](https://www.ti.com/lit/ds/symlink/sn74hc14.pdf)
- **Unused pins and decoupling.** U1.11 and U1.13 are grounded. U3.4, .5, .9, .10, .12 and .13 are grounded. Their five corresponding outputs are open. C1–C4 provide one 100 nF ceramic per IC across pins 14 and 7. Place each close to its IC with a short ground return. C5 supplies 10 µF of bulk capacitance at J1. These connections pass. [TI SN74HC08 §§5.3, 9](https://www.ti.com/lit/ds/symlink/sn74hc08.pdf)
- **Power-up.** Press RESET after the 5 V rail settles, with both player buttons released. The cross-coupled NORs have no guaranteed power-on winner state.

The requested simulator and test fixtures are in `/tmp/kv/`. Run `python3 /tmp/kv/check.py` for the hardware trace. The retained files `v1.log` and `v2.log` record 42 passes and zero failures each.
