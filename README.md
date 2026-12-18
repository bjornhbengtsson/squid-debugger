# Squid Debugger

<p align="center"><img src="docs/img/pcb_3d.gif" width="760" alt="Squid Debugger V1 PCB in Altium 3D: bottom artwork, then the top side"></p>

Bench and flight debugger for **SquidSat**, SDSL's modular 3U CubeSat (ASU Sun Devil Satellite Laboratory).
It plugs into any SquidSat board through the **Squid 'Standard' Debug Port** (J1, a 12-pin JST-GH) and gives a PC:

- **SWD**: flash and debug the board's MCU (SWCLK / SWDIO / SWO / reset).
- **CAN**: talk to, or sniff, the satellite's CAN bus (MCP2515 controller + TCAN330 transceiver).
- **UART**: a serial console (on header P2).
- **Bench power**: feed the board's four EPS rails (3.3 V, 5 V, 5 V RF, 12 V) from a lab supply or from USB.
  Every rail is switched, current-limited, over-voltage-protected and **OFF by default**.

A Raspberry Pi Pico (RP2040) is the brain: USB to the PC on one side, debug interfaces and power control on the other.

**Status: V1 schematic captured and verified** (6 sheets, 161 parts). **V1 PCB: placed and fully routed** (369 / 369 connections, routed Dec 18 2026, not yet reviewed by a second person; see [`design/V1_LAYOUT.md`](design/V1_LAYOUT.md) and [`design/ROUTING_RECORD.md`](design/ROUTING_RECORD.md));
routing has not started.

## Repository layout

| Path | What's in it |
|---|---|
| [`hardware/`](hardware) | The Altium Designer project. Open `Debugging Board V1.PrjPcb`. Sheets 1–6, PCB (V1 placement), BOM doc, OutJobs, libraries. |
| [`docs/`](docs) | **Start here.** How the board works and why it's designed this way. |
| [`design/`](design) | Design record: `V1_PLAN.md` (all math + datasheet review), `V1_CHANGELOG.md` (every change with reasons and alternatives), `V1_PARTS_LINKS.md`, `V1_LAYOUT.md` (PCB layout choice, stack-up, placement, DRC), block diagrams. |
| [`tools/`](tools) | Python tools that read, check and generate the Altium files (no Altium needed to run them). |
| [`reference/`](reference) | Team notes, the SquidSat SSC26 paper, the BOM spreadsheet, and links to all datasheets. |
| [`screenshots/`](screenshots) | V1 PCB views (top, bottom, placement plan), V1 schematic images and PDF, V0 board and schematic captures, OBC Rev2 references. |

## Schematic (V1)

All six sheets as one PDF: [`screenshots/V1_schematic.pdf`](screenshots/V1_schematic.pdf) (Altium Smart PDF, Nov 27 2026).

| Sheet | Contents |
|---|---|
| [1 DebugBoard](screenshots/V1_sheet1_DebugBoard.png) | Pico, CAN controller + transceiver, debug port J1, banana jacks, VBUS limit, buck, UART, headers |
| [2 DebugBoardMuxes](screenshots/V1_sheet2_DebugBoardMuxes.png) | Bench inputs (TVS), AUX supply + 2.5 V reference, 5V RF and 12V switches |
| [3 DebugBoardPowerControl](screenshots/V1_sheet3_DebugBoardPowerControl.png) | Rail Enable (Pico GPIO + DIP force-on) and Rail Monitors (ADC dividers) |
| [4 DebugBoard3V3Mux](screenshots/V1_sheet4_DebugBoard3V3Mux.png) | 3V3 Power Mux (PSU vs USB) |
| [5 DebugBoard5VMux](screenshots/V1_sheet5_DebugBoard5VMux.png) | 5V Power Mux (PSU vs VBUS) |
| [6 DebugBoardLimiters](screenshots/V1_sheet6_DebugBoardLimiters.png) | PSU Current Limit: one 0.9 A eFuse (TPS259621) per bench rail |

**Sheet 1: main board**
![Sheet 1](screenshots/V1_sheet1_DebugBoard.png)

**Sheet 2: bench inputs, AUX supply, 5V RF and 12V switches**
![Sheet 2](screenshots/V1_sheet2_DebugBoardMuxes.png)

**Sheet 3: rail enable and rail monitors**
![Sheet 3](screenshots/V1_sheet3_DebugBoardPowerControl.png)

**Sheet 4: 3V3 power mux**
![Sheet 4](screenshots/V1_sheet4_DebugBoard3V3Mux.png)

**Sheet 5: 5V power mux**
![Sheet 5](screenshots/V1_sheet5_DebugBoard5VMux.png)

**Sheet 6: PSU current limit**
![Sheet 6](screenshots/V1_sheet6_DebugBoardLimiters.png)

## PCB (V1, placed and routed)

61 × 110 mm, 4 layers. Details in [`design/V1_LAYOUT.md`](design/V1_LAYOUT.md); plan view with pads and designators:
[`screenshots/V1_pcb_placement_plan.png`](screenshots/V1_pcb_placement_plan.png).

| Front (top side) | Back (bottom side, flipped view) |
|---|---|
| ![PCB top](screenshots/V1_pcb_top.jpg) | ![PCB bottom](screenshots/V1_pcb_bottom.jpg) |

| Front, 3D | Back, 3D |
|---|---|
| ![PCB top, 3D](screenshots/V1_pcb_top_3d.jpg) | ![PCB bottom, 3D](screenshots/V1_pcb_bottom_3d.jpg) |

**2D layer view, routed** (Dec 18 2026; red = top copper, blue = bottom copper; 369 of 369 connections):

![PCB 2D, routed](screenshots/routing_v1_2d.jpg)

![PCB top, 3D, routed](screenshots/routing_v1_3d_top.jpg)

| Top copper | Bottom copper (seen from the bottom) |
|---|---|
| ![Top copper](screenshots/routing_v1_top_copper.png) | ![Bottom copper](screenshots/routing_v1_bottom_copper.png) |

The front / back and tilted 3D pictures above were taken before routing. After routing the board got GND
stitching vias, teardrops and tented vias (DRC: 0 unrouted, 0 clearance, 0 short). Routing record:
[`design/ROUTING_RECORD.md`](design/ROUTING_RECORD.md).

`python tools/pcb_shots.py` can retake these from the open Altium window; the sheet images come from
`python tools/sch_images.py`.

## Documentation

1. [Overview](docs/01-overview.md): what the board does, its blocks, connectors and Pico pin map.
2. [Power architecture](docs/02-power-architecture.md): where power comes from, how the TPS2121 muxes work,
   enable logic, protection and the numbers behind them.
3. [Schematic guide](docs/03-schematic-guide.md): a sheet-by-sheet, part-by-part walkthrough.
4. [Firmware notes](docs/04-firmware-notes.md): what the Pico firmware must do (and must never do).
5. [Tools and workflow](docs/05-tools-workflow.md): how to check and regenerate the schematics, and the backups.
6. [Open items](docs/06-open-items.md): what is left before ordering boards.
7. [Bench procedure](docs/07-bench-procedure.md): plug order, live-stack rules, CAN termination, and the bring-up tests.
8. [Plain-language guide](docs/08-plain-language-guide.md): what each sheet does, with simple diagrams. Start here if you're new.
9. [Router copilot user guide](docs/09-router-copilot-quickstart.md): one page on using the routing HUD in Altium.

## Quick start

- **Altium:** open `hardware/Debugging Board V1.PrjPcb` in Altium Designer 26.x. Sheets 2–5 use the
  local library `hardware/Libraries/SquidDebugger_V1/Project Outputs/SquidDebugger_V1.IntLib` (linked in the project)
  plus SDSL Altium 365 workspace parts.
- **Check the schematic without Altium** (Python 3 only):
  ```
  python tools/schnet.py hardware/DebugBoard.SchDoc          # netlist of a sheet
  python tools/verify_gen.py                                 # sheets 2–6 vs. the design spec
  python tools/verify_sheet1.py                              # sheet 1 vs. its source
  ```

## Team

Bjorn Bengtsson, Alex Jaber (V0 author). Sun Devil Satellite Laboratory, Arizona State University.
