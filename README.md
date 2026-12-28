# Squid Debugger

[![Film loop: the bare board, parts landing on both sides, then current running through the real copper](media/loop.webp)](https://github.com/bjornhbengtsson/squid-debugger/blob/main/media/squid_debugger_film.mp4)

*Click the loop to watch the [film with sound](https://github.com/bjornhbengtsson/squid-debugger/blob/main/media/squid_debugger_film.mp4) (30 s). Rendered from the V1 board file; how it is made is in [`film/`](film/scene/film.py).*

[![Design review clip: title, SquidSat boards, eFuse, source selection, firmware being typed, the four copper layers, the finished board](media/design_review_loop.webp)](https://youtu.be/y_n0sRXVQQA)

*Click the clip to watch the [design review film on YouTube](https://youtu.be/y_n0sRXVQQA) (4 min 30 s, with sound): power inputs, protections, source selection, firmware, rail control, CAN and the stack-up, as animated schematics beside the real copper. Source: [`film-review/`](film-review/BRIEF.md). The file is also [in this repo](https://github.com/bjornhbengtsson/squid-debugger/blob/main/media/squid_debugger_design_review.mp4).*

Bench and flight debugger for **SquidSat**, the modular 3U CubeSat of the Sun Devil Satellite Laboratory (ASU). It plugs into a SquidSat board through the 12-pin **Squid Standard Debug Port** and gives a PC SWD, CAN, UART and switched bench power. Designed in Altium Designer 26.

<p align="center"><img src="docs/img/pcb_3d.gif" width="760" alt="Squid Debugger V1 PCB in Altium 3D: bottom artwork, then the top side"></p>

<p align="center"><em>mantis grade bug hunting</em></p>

Design files are also on Altium 365 (team sign-in needed): <https://americas-sun-devil-satellite-laboratory-arizona-state.365.altium.com/designs/3DDC211A-8792-4F89-9523-84A1519A1630#design>

| Function | How |
|---|---|
| SWD | Raspberry Pi Pico (RP2040) as the probe: SWCLK, SWDIO, SWO, reset |
| CAN | MCP2515 controller + TCAN330G transceiver |
| UART | Serial console on header P2 |
| Bench power | 3.3 V, 5 V, 5 V RF and 12 V from a lab supply or USB. Each rail is switched (TPS2121), limited to 0.9 A (TPS259621), over-voltage protected and off by default |

**Status: GO, ready to order (Dec 27 2026).** V1 schematic and PCB are complete (6 sheets, 161 parts, 369 of 369 connections routed). The blockers of the [order-readiness review](design/ORDER_READINESS_REVIEW.md) are fixed, the fabrication files passed JLCPCB's upload preview, and the DigiKey, Mouser and LCSC carts are matched and in stock. Not ordered yet. J1 pin order is still "v1.0-draft".

## BOM and ordering

- [`design/V1_ORDERING.md`](design/V1_ORDERING.md): what to buy and where, with the JLCPCB order settings
- Order lists, parts for 2 boards plus spares: [`DigiKey`](design/V1_ORDER_DIGIKEY.csv), [`Mouser`](design/V1_ORDER_MOUSER.csv), [`LCSC`](design/V1_ORDER_LCSC.csv)
- [`fab/`](fab/): Gerber and drill files for the board order

## Debugging process

Work with everything off first: rails off (DIP switch SW1 all off), bench supply off, USB unplugged. Connect ground, then the J1 cable, then USB, and only then enable rails. Full steps and the reasons: [bench procedure](docs/07-bench-procedure.md).

The CAN terminator is a 120 Ω resistor in a 2-pin plug that goes on header P4 pins 5 and 6 (CAN_L, CAN_H). Before power-up, measure CAN_H to CAN_L with a multimeter and compare with the table.

| Use case | Debugger rails | CAN terminator plug | CAN_H to CAN_L, power off | Notes |
|---|---|---|---|---|
| One board on the bench that has no terminator (OBC Rev2) | On as needed, from the PC tool | Fitted | about 120 Ω | One terminator is enough on a short cable |
| One board on the bench that has its own 120 Ω (EPS V1, antenna Rev1) | On as needed, from the PC tool | Fitted | about 60 Ω | Two terminators, the normal case |
| Board in a powered, terminated stack | All off: the stack powers the board | Removed | about 60 Ω | Use SWD, UART, CAN and GND only. A third terminator gives 40 Ω and weakens the bus |
| Bench power without a PC | On by DIP switch SW1 | As in the rows above | as above | Power the USB port from any 5 V source first, so the Pico is not fed through the signal pins |
| USB only, no bench supply | 3.3 V and 5 V only, 0.3 A in total | As in the rows above | as above | 12 V and 5 V RF come from the bench supply only |

Kilohms between CAN_H and CAN_L means no terminator at all: CAN will not work reliably. Today's SquidSat boards carry a 2x6 2.54 mm debug header, not the JST-GH port, so they need an adapter cable.

## Schematic

All six sheets as one PDF: [`screenshots/V1_schematic.pdf`](screenshots/V1_schematic.pdf).

**Sheet 1: Pico, CAN, debug port J1, banana jacks, USB limit, 3.3 V buck**
![Sheet 1](screenshots/V1_sheet1_DebugBoard.png)

**Sheet 2: bench inputs, AUX supply and reference, 5 V RF and 12 V switches**
![Sheet 2](screenshots/V1_sheet2_DebugBoardMuxes.png)

**Sheet 3: rail enable and rail monitors**
![Sheet 3](screenshots/V1_sheet3_DebugBoardPowerControl.png)

**Sheet 4: 3.3 V power mux**
![Sheet 4](screenshots/V1_sheet4_DebugBoard3V3Mux.png)

**Sheet 5: 5 V power mux**
![Sheet 5](screenshots/V1_sheet5_DebugBoard5VMux.png)

**Sheet 6: bench-rail current limiters**
![Sheet 6](screenshots/V1_sheet6_DebugBoardLimiters.png)

## Debug port J1

JST-GH 12-pin, `BM12B-GHS-TBT`, 1 A per contact. The cable is wired pin N to pin N. The pin order is **v1.0-draft**: it is what V1 is built with, and it is not yet the SquidSat standard. Do not copy it onto a new board before v1.1 is agreed (open points: 12 V between two 5 V pins, two ground pins for four rails, no UART or BOOT pin).

| Pin | Signal | Pin | Signal |
|---|---|---|---|
| 1 | +3.3 V | 7 | CAN_H |
| 2 | +5 V | 8 | CAN_L |
| 3 | +12 V | 9 | SWO |
| 4 | +5 V RF | 10 | SWCLK |
| 5 | GND | 11 | SWDIO |
| 6 | GND | 12 | MCU_RESET |

## Stackup

| Layer | Use |
|---|---|
| Top | Signals, power, most parts |
| L2 | GND plane |
| L3 | GND plane |
| Bottom | Signals, eFuses, artwork |

Four layers, 1.6 mm, JLCPCB JLC04161H-7628.

## 2D layout

![PCB 2D, routed](screenshots/routing_v1_2d.jpg)

| Top copper | Bottom copper (seen from the bottom) |
|---|---|
| ![Top copper](screenshots/routing_v1_top_copper.png) | ![Bottom copper](screenshots/routing_v1_bottom_copper.png) |

## 3D model

![PCB top, 3D, routed](screenshots/routing_v1_3d_top.jpg)

| Front | Back |
|---|---|
| ![PCB top](screenshots/V1_pcb_top.jpg) | ![PCB bottom](screenshots/V1_pcb_bottom.jpg) |

The front and back pictures were taken before routing.

## Dimensions

| | |
|---|---|
| Board | 61 x 110 mm |
| Mounting holes | 4x M3 (3.2 mm) on a 51 x 100 mm rectangle |
| Thickness | 1.6 mm |

## Changes from V0

- **Power:** every J1 power rail (3.3 V, 5 V, 5 V RF, 12 V) has a source through its own TPS2121 mux (bench supply priority, USB backup on 3.3 V and 5 V).
- **Auxiliary supply added:** a small always-on 3.3 V regulator, fed from whichever source is connected, powers the mux reference and the rail on/off logic, so the board behaves the same on bench power, USB or both.
- **Protection added:** each bench rail has a 0.9 A eFuse with an overvoltage clamp and a TVS (transient voltage suppression) diode.
- **Rail control added:** every rail is off until the Pico turns it on, and the Pico's firmware measures the 3.3 V, 5 V and 12 V outputs.
- **DIP (dual in-line package) switch added:** a 4-position switch turns each rail on by hand, for bench use with only the power supply connected and no laptop.
- **USB power fixed:** V0 used the active-low MIC2544-2 with its enable pin tied high, so USB power never reached the board; V1 uses the active-high MIC2544-1.
- **Back-powering fixed:** V0 ran the CAN chips from the target's 3.3 V on J1; V1 runs them from the Pico's own 3.3 V, and series resistors on the debug lines limit the current a live target can push into an unpowered Pico.
- **New board:** 161 components on a 61 x 110 mm four-layer board (SIG-GND-GND-SIG), fully routed.

### Why so many components?

Mostly it is the resistors and capacitors around the power chips that tune them to proper function (thresholds, limits, timing):

- **Four TPS2121 muxes, about 12 parts each.** Each needs two dividers for its overvoltage trip points, a divider plus a hysteresis resistor for the switchover threshold, a current-limit resistor, a soft-start capacitor, a status pull-up, and decoupling input and bulk output capacitors.
- **Four eFuses, about 6 parts each.** Each has a current-limit resistor, an enable divider, an overvoltage-select resistor and capacitors.
- **A shared 2.5 V reference.** The muxes compare against it, so it needs its own small regulator, a reference diode and the diodes that power it from whichever supply is present.
- **Off-by-default switching.** Each rail stays off until the Pico or the DIP switch turns it on. A pull-up resistor holds the mux disabled through a dual diode, and a transistor (or the switch) releases it by pulling that line to ground.
- **Voltage monitoring.** Three dividers bring the 3.3 V, 5 V and 12 V outputs down to the Pico's ADC range (measures voltage in firmware).
- **Protection and signal parts.** Four TVS diodes on the jacks and six series resistors on the debug lines.

## Documentation

1. [Overview](docs/01-overview.md): blocks, connectors, Pico pin map
2. [Power architecture](docs/02-power-architecture.md): sources, muxes, enable logic, protection, the numbers
3. [Schematic guide](docs/03-schematic-guide.md): sheet by sheet, part by part
4. [Firmware notes](docs/04-firmware-notes.md): what the Pico firmware must and must never do
5. [Open items](docs/06-open-items.md)
6. [Bench procedure](docs/07-bench-procedure.md): plug order, live-stack rules, CAN termination, bring-up tests
7. [Plain-language guide](docs/08-plain-language-guide.md): start here if you are new

## Files

| Path | Contents |
|---|---|
| [`hardware/`](hardware) | Altium project. Open `Debugging Board V1.PrjPcb` |
| [`design/`](design) | Design record: plan and math, change log, layout, routing record, review, BOM |
| [`docs/`](docs) | How the board works and how to use it |
| [`reference/`](reference) | Team notes, SquidSat paper, datasheet links |
| [`screenshots/`](screenshots) | Schematic and PCB pictures, V0 and OBC references |

## Team

Bjorn Bengtsson and Alex Jaber (V0 author). Sun Devil Satellite Laboratory, Arizona State University.
