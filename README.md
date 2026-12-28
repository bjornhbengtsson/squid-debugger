# Squid Debugger

<p align="center">
  <a href="https://youtu.be/y_n0sRXVQQA"><img src="media/design_review_loop.webp" alt="Design review clip: title, SquidSat boards, eFuse, source selection, firmware being typed, the four copper layers, the finished board"></a><br>
  <a href="https://youtu.be/y_n0sRXVQQA"><em>full design film on YouTube</em></a>
</p>

Squid Debugger is a bench and flight debugger for SquidSat, the modular 3U CubeSat of the Sun Devil Satellite Laboratory at Arizona State University. The Debugger plugs into any SquidSat board through the 12-pin Squid Standard Debug Port and gives a PC SWD, CAN, UART and switched bench power.

## Features

- **Debug:** a Raspberry Pi Pico (RP2040) as the probe for SWD and UART, and a CAN interface (MCP2515 controller, TCAN330G transceiver).
- **Power:** every J1 power rail (3.3 V, 5 V, 5 V RF, 12 V) has a source through its own TPS2121 mux (bench supply priority, USB backup on 3.3 V and 5 V).
- **Auxiliary supply:** a small always-on 3.3 V regulator, fed from whichever source is connected, powers the shared 2.5 V reference the muxes compare against and the rail on/off logic, so the board behaves the same on bench power, USB or both.
- **Protection:** each bench rail has a 0.9 A eFuse with an overvoltage clamp and a TVS (transient voltage suppression) diode. Each mux adds its own overvoltage cut-off and soft start.
- **Rail control:** every rail is off until the Pico or the DIP switch turns it on, and the Pico can measure the 3.3 V, 5 V and 12 V outputs.
- **DIP switch:** a 4-position switch turns each rail on by hand, for bench use with only the power supply connected and no laptop.
- **Back-powering protection:** the CAN chips run from the Pico's own 3.3 V, and six series resistors on the debug lines limit the current a live target can push into an unpowered Pico.
- **Board:** 161 components on a 61 x 110 mm four-layer board (SIG-GND-GND-SIG), fully routed. 110 of them are resistors and capacitors, mostly setting the thresholds, limits and timing of the power chips.

## Debugging process

Follow the [bench procedure](docs/07-bench-procedure.md): connecting a board on the bench or in a powered stack, the CAN terminator, first power-up, cable and adapter wiring, and troubleshooting.

In short: start with everything off, connect ground, then the J1 cable, then USB, and turn rails on last. **If the board is in a stack, the debugger rails stay off.**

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

## 2D layout

<p align="center"><img src="screenshots/pcb_2d_layout.jpg" alt="PCB 2D, routed"></p>

| Top copper | Bottom copper (seen from the bottom) |
|---|---|
| ![Top copper](screenshots/routing_v1_top_copper.png) | ![Bottom copper](screenshots/routing_v1_bottom_copper.png) |

## 3D model

<p align="center">
  <img src="screenshots/V1_pcb_top.jpg" width="501" alt="PCB front, 3D"><br>
  <em>Front</em>
</p>

<p align="center">
  <img src="screenshots/V1_pcb_back_sideways.jpg" width="880" alt="PCB back, 3D, turned sideways so the mantis artwork is upright"><br>
  <em>Back</em>
</p>

## Debug port J1

JST-GH 12-pin, `BM12B-GHS-TBT`, 1 A per contact. The cable is wired pin N to pin N. The pin order is **v1.0-draft**: it is what V1 is built with, and it is not yet the SquidSat standard. Do not copy it onto a new board before v1.1 is agreed (open points: 12 V between two 5 V pins, two ground pins for four rails, no UART or BOOT pin).

<p align="center"><img src="docs/img/readme_j1.jpg" alt="J1 pin order, right to left: 1 +3.3 V, 2 +5 V, 3 +12 V, 4 +5 V RF, 5 GND, 6 GND, 7 CAN_H, 8 CAN_L, 9 SWO, 10 SWCLK, 11 SWDIO, 12 MCU_RESET"></p>

Same pin order as a table: [overview](docs/01-overview.md#the-squid-standard-debug-port-j1).

## Stackup

<p align="center"><img src="docs/img/readme_stackup.jpg" alt="Four layers: L1 signals, power and most parts; L2 ground plane; L3 ground plane; L4 signals, eFuses and artwork. 1.6 mm, JLCPCB JLC04161H-7628"></p>

## Dimensions

<p align="center"><img src="docs/img/readme_dimensions.jpg" alt="Board 61 x 110 mm, 1.6 mm thick, four M3 holes (3.2 mm) on a 51 x 100 mm rectangle, seen from the back"></p>

## BOM and ordering

- [`design/V1_ORDERING.md`](design/V1_ORDERING.md): what to buy and where, with the JLCPCB order settings
- Order lists, parts for 2 boards plus spares: [`DigiKey`](design/V1_ORDER_DIGIKEY.csv), [`Mouser`](design/V1_ORDER_MOUSER.csv), [`LCSC`](design/V1_ORDER_LCSC.csv)
- [`fab/`](fab/): Gerber and drill files for the board order

## Documentation

1. [Overview](docs/01-overview.md): blocks, connectors, Pico pin map
2. [Power architecture](docs/02-power-architecture.md): sources, muxes, enable logic, protection, the numbers
3. [Schematic guide](docs/03-schematic-guide.md): sheet by sheet, part by part
4. [Firmware notes](docs/04-firmware-notes.md): what the Pico firmware must and must never do, and the demo code
5. [Open items](docs/06-open-items.md)
6. [Bench procedure](docs/07-bench-procedure.md): step-by-step connection, live-stack rules, CAN terminator, first power-up, adapter wiring, troubleshooting
7. [Plain-language guide](docs/08-plain-language-guide.md): start here if you are new

## Firmware

The SquidSat firmware will live at [ASU-SDSL on GitHub](https://github.com/ASU-SDSL). Until then this repo has [demo code](docs/04-firmware-notes.md#demo-code) for the Pico, tested in simulation only.

## Files

| Path | Contents |
|---|---|
| [`hardware/`](hardware) | Altium project. Open `Debugging Board V1.PrjPcb` |
| [`design/`](design) | Design record: plan and math, change log, layout, routing record, review, BOM |
| [`docs/`](docs) | How the board works and how to use it |
| [`reference/`](reference) | SquidSat paper, V1 BOM spreadsheet, datasheet links |
| [`screenshots/`](screenshots) | Schematic and PCB pictures, V0 and OBC references |

## Team

Bjorn Bengtsson and Alex Jaber (V0 author). Sun Devil Satellite Laboratory, Arizona State University.

## License

Copyright 2026 Bjorn Bengtsson and Alex Jaber. The hardware design and its documentation are open source hardware under the [CERN Open Hardware Licence Version 2 - Permissive](LICENSE) (CERN-OHL-P-2.0). They come without any warranty: V1 has not been built or tested yet.

Not covered by this licence: manufacturer symbols, footprints and 3D models in `hardware/Libraries/`, the team documents in `reference/`, the SDSL logo, and third-party files that carry their own licence, such as [`film/tools/`](film/tools).
