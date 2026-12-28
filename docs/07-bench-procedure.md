# 7. Bench procedure

How to connect the Squid Debugger to a board, power it, and disconnect it without damaging anything.
New to the debugger: read the five rules, then follow 7.1. A newly built debugger goes through [7.4](#74-first-power-up-of-a-new-debugger) first.

| I want to... | Go to |
|---|---|
| Debug one board on the bench | [7.1](#71-one-board-on-the-bench) |
| Debug a board inside a powered stack | [7.2](#72-board-in-a-powered-stack) |
| Know if I need the CAN terminator | [7.3](#73-can-terminator) |
| Test a newly built debugger | [7.4](#74-first-power-up-of-a-new-debugger), then [7.5](#75-test-current-limit-each-bench-rail) and [7.6](#76-test-switch-over-from-bench-supply-to-usb) |
| Make a cable or adapter | [7.7](#77-cable-and-adapter) |
| Find out why it does not work | [7.8](#78-troubleshooting) |

## Five rules

1. **Plug and unplug J1 only with all debugger rails off.**
2. **Board in a stack: debugger rails stay off, always.** Today's boards connect the debug-header 3.3 V straight to the
   stack's 3.3 V, so a rail turned on by mistake drives the stack.
3. **USB in before the target has power**, and USB out after the target is off or unplugged. A powered target feeds an
   unpowered Pico through SWO and UART_RX (about 3 mA each).
4. **Check polarity and voltage at the banana jacks before switching the supply on.** The jacks have no
   reverse-polarity protection.
5. **At most 0.8 A per rail and 1.6 A for all rails together.** On USB alone: 0.3 A in total.

## What is where

Hold the board with J1 at the bottom edge, facing you.

| Part | What it does |
|---|---|
| J1 | 12-pin cable to the target |
| P2 | UART: 1 = TX (out of the debugger), 2 = RX (into the debugger). No ground pin |
| P3 | Rail test points, **pin 1 at the right end**: 1 = 3.3 V, 2 = 5 V, 3 = 12 V, 4 = 5 V RF, 5 and 6 = GND |
| P4 | Signals, **pin 1 at the left end**: 1 = MCU_RESET, 2 = SWDIO, 3 = SWCLK, 4 = SWO, 5 = CAN_L, 6 = CAN_H |
| SW1 | Turns rails on by hand: 1 = 3.3 V, 2 = 5 V, 3 = 5 V RF, 4 = 12 V |
| D1 (red) | USB power is overloaded |

SW1 and P3 do not use the same order: 12 V is SW1 position 4 but P3 pin 3.

**Turning rails on:** there is only [demo code](04-firmware-notes.md#demo-code) so far, no finished firmware or PC tool, so use SW1. Later the Pico does the
same job on GP16 to GP19. A rail is on if SW1 **or** the Pico asks for it, so software cannot turn off a rail that SW1
holds on.

## 7.1 One board on the bench

**Set the supply first**, with its outputs off and nothing plugged in. Use only the rails the target needs.

| Jack | Set to | Never above | Supply current limit |
|---|---|---|---|
| TP3 (+3.3V) | 3.3 V | 3.4 V | 1.2 A |
| TP1 (+5V) | 5.0 V | 5.2 V | 1.2 A |
| TP4 (+5V RF) | 5.0 V | 5.2 V | 1.2 A |
| TP2 (+12V) | 12.0 V | 12.5 V | 1.2 A |
| TP5 (GND) | supply "−" of every channel | | |

**Connect**

1. Everything off: SW1 all off, supply outputs off, USB unplugged, target unpowered.
2. Plug in GND (TP5), then the rail jacks.
3. Connect the J1 cable to the target.
4. Measure the CAN bus and fit the terminator plug if needed ([7.3](#73-can-terminator)).
5. Plug in USB. Without a PC, use any 5 V USB charger, so the Pico has power.
6. Switch the supply outputs on.
7. Turn on **one rail at a time** and measure it at P3 before the next one. Expect the supply voltage, up to 0.2 V
   lower under load. Wrong voltage or supply in current limit: turn the rail off and go to [7.8](#78-troubleshooting).
8. Start debugging.

**Disconnect**

1. Rails off (SW1 and firmware).
2. Supply outputs off.
3. Unplug the J1 cable.
4. Unplug USB, then the rail jacks, then GND.

**USB only, no bench supply:** skip steps 2 and 6. Only 3.3 V and 5 V work, 0.3 A in total. 5 V RF and 12 V need the
bench supply.

## 7.2 Board in a powered stack

The stack powers the board. The debugger only uses SWD, UART, CAN and GND.

1. SW1 all off. **Leave the bench supply disconnected.** Firmware must not enable a rail.
2. Leave the CAN terminator plug **off**: the stack has its own terminators.
3. Use an adapter without power wires if you can ([7.7](#77-cable-and-adapter)). Then a rail cannot reach the stack at all.
4. **If the stack can be switched off:** switch it off, connect J1, plug in USB, switch the stack on.
   **If it must stay on:** plug in USB first, connect a ground wire from TP5 to the stack, then connect J1.
5. When done: stack off, or unplug J1 first if the stack stays on. USB comes out last.

## 7.3 CAN terminator

A CAN bus needs a 120 Ω resistor at each end. The debugger has none on the board. Its terminator is a **120 Ω resistor in
a 2-pin plug** that goes on P4 pins 5 and 6 (CAN_L, CAN_H). Keep the plug with the debugger.

**Measure to decide.** Everything unpowered (stack too), J1 connected, plug **not** fitted. Multimeter in ohms across P4
pins 5 and 6:

| Reading | Meaning | Do this |
|---|---|---|
| kΩ or open | No terminator on the bus | Fit the plug |
| about 120 Ω | One terminator | Fit the plug |
| about 60 Ω | Two terminators, bus complete | Leave the plug off |
| 40 Ω or less | Too many terminators, or a short | Stop and find it |

**What to expect in each case**

| Use case | Debugger rails | Terminator plug | CAN_H to CAN_L with the plug as shown, power off | Notes |
|---|---|---|---|---|
| One board without a terminator (OBC Rev2) | On as needed | Fitted | about 120 Ω | One terminator is enough on a short cable |
| One board with its own 120 Ω (EPS V1, antenna Rev1) | On as needed | Fitted | about 60 Ω | Two terminators, the normal case |
| Board in a powered, terminated stack | **All off**: the stack powers the board | Removed | about 60 Ω | Use SWD, UART, CAN and GND only. A third terminator gives 40 Ω and weakens the bus |
| Bench power without a PC | On by SW1 | As in the first two rows | as above | Power the USB port from any 5 V source first, so the Pico is not fed through the signal pins |
| USB only, no bench supply | 3.3 V and 5 V only, 0.3 A in total | As in the first two rows | as above | 12 V and 5 V RF come from the bench supply only |

The fitted plug covers P4 pins 5 and 6, so measure at the target's CAN pins to confirm the final value.

## 7.4 First power-up of a new debugger

Do this once per board, before any target is connected. Pico fitted, J1 empty, SW1 all off, supply limit **50 mA** per
channel. **Stop at the first line that fails.**

| # | Do this | Expect |
|---|---|---|
| 1 | Unpowered, ohmmeter from each jack to GND | above 1 kΩ |
| 2 | 3.3 V on TP3 only | below 20 mA; 2.50 V at C29 |
| 3 | Add 5 V, 5 V RF and 12 V, one at a time | below 20 mA each; 3.3 V at C28 |
| 4 | Measure P3 pins 1 to 4 with SW1 all off | below 0.2 V on all four |
| 5 | SW1 on, one position at a time | only that rail comes up, within 30 mV of its jack |
| 6 | SW1 off, supplies off, USB in | Pico has 3.3 V, D1 dark, P3 rails below 0.2 V |
| 7 | SW1 positions 1 and 2 on, USB only | 3.3 V and about 5 V at P3 |

Then set the supply limits back to 1.2 A and run 7.5 and 7.6. The full engineering version, with the internal nodes to
probe, is in the [review, section 8](../design/ORDER_READINESS_REVIEW.md#8-first-power-up-checklist).

## 7.5 Test: current limit (each bench rail)

No target connected. **USB unplugged:** otherwise a shorted 3.3 V or 5 V rail jumps between the supply and USB. Turn the
rail on with SW1.

| Step | Expect |
|---|---|
| Electronic load, 0 → 1.2 A | output follows up to 0.83–0.97 A, then the voltage folds back |
| Short the rail at P3 through an ammeter | about 0.9 A; when hot, the eFuse shuts down and retries every 95 ms; the other rails stay up |
| Remove the short | the rail comes back by itself within about 0.1 s |

Mind 12 V at P3 pin 3: it sits between the two 5 V pins, so a slipped probe puts 12 V on a 5 V rail.

## 7.6 Test: switch-over from bench supply to USB

Checks that losing the bench supply does not reset a target. Only 3.3 V and 5 V have a USB backup.

1. USB in, supply on, one rail on, 0.3 A load. Scope at P3, **DC-coupled**, 20 µs/div, falling-edge trigger. Second
   channel on the mux status: R17 for 3.3 V, R26 for 5 V (the end that is not +3V3_AUX).
2. Pull that rail's banana plug.
3. **Pass:** the rail sags to the switch-over point, then recovers to the USB source, and never goes below the minimum:

   | Rail | Switches to USB at (jack) | Lowest allowed at P3 |
   |---|---|---|
   | 3.3 V | about 3.00 V | 2.87 V |
   | 5 V | about 4.52 V | 4.35 V |

4. Plug the supply back in. The rail returns to the supply without a dip.

The minimum is the switch-over voltage minus the droop at 1 A (5 µs switch-over, real capacitance of the output
capacitors; [numbers](../design/V1_ORDERING.md)). If it fails, check the two 22 µF output capacitors and that C29 reads
2.50 V.

## 7.7 Cable and adapter

**J1 cable (JST-GH both ends):** pin N to pin N, 150 mm or shorter, pins 7 and 8 twisted. Two housings on parallel wires
can come out mirrored, which puts **12 V on SWCLK**. Before first use, check with a multimeter: 1 to 1, 3 to 3 and 12 to
12 connected, 3 to 10 open.

**Adapter for today's boards (OBC, EPS V1, antenna Rev1):** they have a 2x6 2.54 mm header, not the JST-GH port. Use the
J1 cable for everything except UART, which comes from P2. P4 then stays free for the terminator plug.

| Target header pin | Signal | From the debugger |
|---|---|---|
| 1 | GND | J1 pins 5 and 6 |
| 2 | +5 V (not connected on some boards) | J1 pin 2, bench adapter only |
| 3 | SWCLK | J1 pin 10 |
| 4 | CAN_L | J1 pin 8 |
| 5 | SWO | J1 pin 9 |
| 6 | CAN_H | J1 pin 7 |
| 7 | SWDIO | J1 pin 11 |
| 8 | UART_RX | P2 pin 1 (TX) |
| 9 | RESET | J1 pin 12 |
| 10 | UART_TX | P2 pin 2 (RX) |
| 11 | +3.3 V | J1 pin 1, bench adapter only |
| 12 | BOOT | not connected |

Check this against the target's own schematic before building one. For stack work, make a second adapter **without the two
power wires** and label it "STACK".

## 7.8 Troubleshooting

| Symptom | Check |
|---|---|
| Rail reads 0 V | SW1 position (12 V is position 4). Supply output on? Supply set too high also turns the rail off |
| 12 V and 5 V RF dead, 3.3 V and 5 V fine | Running on USB only: those two need the bench supply |
| Rail low, or pulsing about 10 times a second | Current limit: short or overload on the target. Rail off, unplug J1, measure again |
| D1 is lit | USB overload (about 0.4 A). Use the bench supply |
| PC cannot find the target over SWD | Target rail present? GND connected? SWCLK and SWDIO swapped? RESET stuck low? Try 1 MHz |
| Target held in reset or never resets | Firmware must drive MCU_RESET (GP4) low or Hi-Z, never high |
| UART silent or garbage | TX and RX swapped, baud rate, common ground (P2 has no GND pin) |
| CAN errors | Measure the terminator (7.3), then CAN_H and CAN_L swapped, then bit rate |
| Noise on 5 V RF | Supply outputs floating (no link from "−" to earth), laptop on battery, scope ground on TP5 only |

## For firmware developers

- Pin map: [overview](01-overview.md#pico-pin-map-v1). Rules the hardware depends on: [firmware notes](04-firmware-notes.md).
- **Do not flash the stock Raspberry Pi `debugprobe` unchanged.** SWCLK (GP2) and SWDIO (GP3) match, but its UART TX is on
  GP4, which is MCU_RESET here. Change it to RESET = GP4, UART TX = GP8, UART RX = GP9.
- Boot with all rails off. After enabling a rail, wait at least 40 ms before trusting the ADC. 5 V RF has no ADC.
