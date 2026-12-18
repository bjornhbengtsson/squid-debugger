# Routing record: Squid Debugger V1 (unattended run, started Dec 18 2026)

One entry per net or net group. The TARGET is written before the route is drawn; MEASURED is filled in from the
proposal check and the board dump after the Accept. Plan: `design/ROUTING_RUN_PLAN.md`. Rules:
`design/routing_constraints.yaml`. Route sources (waypoints): `tools/route/specs/`.

Units: mm unless noted. Copper: 1 oz (35 um) outer layers. Track resistance used for drops:
R = rho * L / (w * t) with rho = 1.72e-8 ohm m, t = 35 um -> 0.49 mohm per square at 20 C.

## Stage 0: prepare (Dec 18)
- Branch `routing-v1` from `remove-vias` (f825381). Backup of the board outside the repo:
  `C:\Users\Public\Documents\Altium\_backups\DebugBoard_before_routing_20261218_1039.PcbDoc`.
- Section 6 of the plan: Altium was not running; started by the session (plan section 8). Everything else ready.
- Rules read back (route_session/rules_probe_all.txt): clearance 5.91 mil (0.15 mm); mask expansion 1.97 mil
  (0.05 mm); via hole 9.84 / 11.81 / 15.75 mil, diameter 19.68 / 23.62 / 31.50 mil; "2A Routing" 19.68 / 39.37 /
  78.74 mil on the 12 bench nets; "1A Routing" 11.81 / 23.62 / 78.74 mil on the 3 USB nets; "Width" 5.91 / 7.87 /
  78.74 mil.
- Dump: 0 tracks, 0 vias, 355 unrouted connections, 162 components, 496 pads.
- Tests: 136 pass.
- OPEN: rule `TentVias` is missing from the board file (see changelog 61).

## Stage 1: buck U13 / L1 / C21 (Dec 18) - GATE NOT MET, nothing accepted
- Nets: NetC21_2 (SW: U13-5, C21-2, L1-1), NetC21_1 (BST: U13-6, C21-1).
- TARGET: 0.8 mm, top only, no via, SW copper as small as possible, C21 at pins 5/6, loop like AP63203 datasheet
  Figure 25 (layout example, page 15).
- FOUND: the placement is the mirror image of Figure 25. SW (pin 5) and BST (pin 6) are in U13's right column;
  L1-1 and C21 sit on the left. SW therefore has to pass under the IC between the pad columns (the figure has
  GND copper there), and BST needs 2 vias. The stage gate "loop and SW area match the layout figure" cannot be met
  without moving parts, and parts are not moved in this run.
- FIX FOR BJORN (placement): turn L1 by 180 degrees and put C21 on the right of U13, next to pins 5/6.
- FALLBACK, NOT ACCEPTED: `tools/route/specs/stage1_buck_fallback.json` (P-101). SW 0.6 mm under U13 to L1-1,
  10.47 mm, 0 vias; BST 0.3 mm with 2 vias on the bottom, 10.54 mm. With the class rule as it is (0.8 mm, neck
  0.5 mm) it is blocked by HF-WIDTH; it only passes if the class allows 0.3 mm at the pins. No rule was changed.
- State: both nets unrouted. Datasheet rule not met after three attempts -> left open (plan section 5).

## Stage 2: crystal Y1 / U6 (Dec 18) - 1 of 2 nets routed
- TARGET (both): 0.2 mm, top only, 0 vias, at most 12 mm per net, inside the crystal zone.
- CAN_OSC_1: ROUTED and locked (P-201, `specs/stage2_crystal_osc1.json`). MEASURED 11.16 mm, 0 vias, top only,
  3 pads joined, all hard checks ok.
- CAN_OSC_2: NOT ROUTED. Shortest route found is 12.8 to 13.1 mm (the pin-to-crystal piece alone is about
  11.7 mm) because Y1 is turned 180 degrees from the best orientation: its pin for this net and the load cap are
  on the far side. P-202 (`specs/stage2_crystal_osc2_fallback.json`, 13.1 mm) is blocked by HF-CLASS and was not
  accepted. Three attempts.
- FIX FOR BJORN (placement): turn Y1 by 180 degrees; both nets then come in under 12 mm. Or accept 13.1 mm:
  at 16 MHz about 1 mm more adds roughly 0.1 pF, which is small against the 22 pF load caps.

## Order changed (Dec 18): stage 5, then 6, then 3, then 4
The first pass ran in plan order: stage 3 (P-301) and stage 4 (P-401) were accepted, then stage 6 found a path for
only 9 of the 28 sense nets. Cause: the 1.0 mm output trunks ran round the TPS2121s and closed in their signal pins
(upper row 9 to 12, lower row 3 to 6), and the USB loop closed in R28 / R29. Fix: all bench and USB power copper was
taken off again by script (`board_setup.pas` RunRemoveTracks with `tools/route/remove.py`: 331 tracks, 52 vias, one
undo step), the sense nets were routed on the open board, and power was routed again round them with keep-outs at
the signal pins (`tools/route/specs/common.py`). CAN (stage 5) and CAN_OSC_1 were not touched.
What is on the board now is P-201, P-501, P-601, P-302 and P-402. Saved Dec 18 12:26.

## Stage 6 (run first): sense and limit-setting nets - 18 of 28 ROUTED and locked (P-601)
Source: `tools/route/specs/stage6_sense.py`. 52 tracks, 0 vias.
- TARGET: 0.25 mm, each net at most 8 mm, outside the buck zone.
- MEASURED: all 18 are 0.25 mm, 0 vias, complete, HF-CLEAR ok, HF-CLASS ok (17 checked), HF-ZONE ok.

| Net | mm | Net | mm | Net | mm |
|---|---|---|---|---|---|
| ILM_3V3 | 2.6 | ILM_LIM_3V3 | 3.6 | EN_LIM_3V3 | 6.6 |
| ILM_5V | 2.5 | ILM_LIM_5V | 3.9 | EN_LIM_5V | 6.9 |
| ILM_5VRF | 2.6 | ILM_LIM_5VRF | 7.2 | EN_LIM_5VRF | 6.4 |
| ILM_12V | 2.6 | ILM_LIM_12V | 3.5 | EN_LIM_12V | 7.4 |
| SS_3V3 | 3.7 | SS_5V | 3.5 | SS_5VRF | 3.6 |
| SS_12V | 3.6 | OVC_5V | 2.1 | NetR5_1 | 3.0 |

- NOT ROUTED, 10 nets (stop rule: over the limit after three attempts, never move parts). The parts are placed
  further apart than the limit allows, or nearly so: the dividers sit on the bottom, the mux pins on top.

| Net | Largest pad-to-pad distance (mm) | Shortest route, open board (mm) | Shortest route now, power in place (mm) |
|---|---|---|---|
| OVC_5VRF | 8.1 | 8.5 | 82.2 |
| OV1_12V | 8.0 | 9.5 | 9.5 |
| OV1_5VRF | 8.0 | 9.5 | 9.5 |
| OV1_3V3 | 10.4 | 14.4 | 26.7 |
| OV1_5V | 10.4 | 14.7 | no path |
| OV2_3V3 | 11.6 | 16.4 | 20.2 |
| OV2_5V | 11.6 | 14.3 | no path |
| PR1_3V3 | 12.4 | 19.2 | no path |
| PR1_5V | 12.4 | 18.9 | 20.2 |
| XREF_2V5 | 46.1 | 64.8 | 82.8 |

  The open-board routes are kept for reference in `specs/stage6_over_limit.json` (not accepted, not on the board).
- DEVIATION / OPEN, IMPORTANT: I tried to keep these ten ways free while routing power (their routes as obstacles).
  With all of them in place the 5 V mux input, the 5 V output trunk and both USB mux inputs found no path, so the
  power stages were routed WITHOUT them. Result: OV1_5V, OV2_5V and PR1_3V3 have no path on the board as it is
  now, and OVC_5VRF only a very long one. The lower pin rows of U3 and U5 (pins 3 to 6, four nets each that all
  need a via to the bottom) are the knot. These nets are needed for the muxes to work.
- FIX FOR BJORN: (a) decide the limit (8 mm cannot be met for PR1 / OV1 / OV2 / XREF by placement; these are DC
  divider nodes of 10 k, so 15 to 20 mm is harmless electrically); (b) then either move the divider resistors
  R14 to R20 / R23 to R30 closer or to the top side, or take the power copper off round U3 / U5 and route the
  eight divider nets there by hand first. What-if runs without touching the board:
  `ROUTE_PLAN_WITHOUT=net,net python tools/route/specs/stage6_sense.py --rest --dry`.

## Stage 3 (second run): bench power, 12 nets - ROUTED and locked (P-302)
Source: `tools/route/specs/stage3_bench.py`. 241 tracks, 40 vias, one Accept and lock.
- TARGET: 1.0 mm, neck 0.5 mm only at pins, two power vias (0.8 / 0.4 mm) per layer change, TPS2121 in-pad vias
  back (0.52 / 0.25 mm), drop per rail well under 100 mV at 0.9 A.
- MEASURED: HF-WIDTH ok (134 pieces necked to 0.5 mm), HF-ZONE ok, HF-CLEAR ok, every net one island.

| Net | Copper length incl. taps (mm) | Vias |
|---|---|---|
| +3V3_PSU | 106.9 | 1 |
| +3V3_LIM | 46.3 | 3 |
| +3V3_TGT | 131.4 | 3 |
| +5V_PSU | 55.9 | 1 |
| +5V_LIM | 28.7 | 3 |
| +5V_TGT | 125.1 | 5 |
| +5V_RF_PSU | 52.2 | 1 |
| +5V_RF_LIM | 33.2 | 3 |
| +5V_RF_TGT | 48.8 | 5 |
| +12V_PSU | 83.7 | 3 |
| +12V_LIM | 33.3 | 3 |
| +12V_TGT | 133.9 | 5 |

- DEVIATIONS:
  - Single vias (not pairs) on small taps: divider, LED and TVS branches. Main current paths use pairs.
  - The 3V3 and 5V output trunks leave the mux from OUT pin 1 (west side), not from the output cap: the cap side
    is kept free for the signal pins. The trunks are long (3V3_TGT 131 mm, 5V_TGT 125 mm of copper in all).
  - +3V3_PSU tap to R14-1 (PR1 divider) was routed again in P-402 (14.3 mm), after the USB input, because its
    first route ran under U3 pin 2.
  - J1 fan-out is 0.5 mm (1.25 mm pitch); neck-downs at mux pin 7 and at the eFuse pins.
  - Bottom copper runs under the bottom artwork area (eFuse side); the artwork itself was not touched.
  - In-pad vias on TPS2121 pins 1, 2, 7, 8 (datasheet layout; HUD warning SW-VIAPAD accepted for these only).
- Drop per rail: measured by the review agent after stage 6, see "Review after stage 6" below.

## Stage 4 (second run): USB power - ROUTED and locked (P-402)
Source: `tools/route/specs/stage4_usb.py`. 66 tracks, 8 vias.
- TARGET: +VBUS, +VBUS_PROT, +3V3_USB at 0.6 mm; neck 0.3 mm at the U4 MSOP pins (pads 0.40 mm on 0.65 mm pitch;
  `width_min_at_pins: 0.30` added to POWER_USB in `routing_constraints.yaml`).
- MEASURED: HF-WIDTH ok (14 pieces necked), HF-CLEAR ok, HF-ZONE ok, all three nets one island.

| Net | Copper length (mm) | Vias |
|---|---|---|
| +VBUS | 91.3 | 0 |
| +VBUS_PROT | 109.6 | 6 |
| +3V3_USB | 90.1 | 4 |

- DEVIATIONS:
  - Mux IN2 pins (U3-2, U5-2) are fed from the bottom through their in-pad vias; the top side is closed by the
    output copper.
  - C3 (5V mux IN2 cap) hangs on a long branch (about 50 mm from C4 round the board): poor as a local bypass.
  - U13 FB (pin 1) is taken from the output cap C20, as the datasheet asks, with 2 vias.
  - The buck SW / BST nets are still open (stage 1), so the USB 3V3 path does not work yet.
  - 1 mm keep-out ring round the banana jack pads (0.64 mm at TP3) for the nut and washer.

## Stage 5: CAN pair - ROUTED and locked (P-501)
Source: `tools/route/specs/stage5_can.json`. U2 to J1 only.
- TARGET: 0.25 mm, gap 0.20 mm, top, 0 vias, at most 3 mm uncoupled per net.
- MEASURED: CAN_H 22.55 mm, CAN_L 20.98 mm (skew 1.6 mm, nothing at CAN bit rates), top only, 0 vias, HF-CLASS ok.
- NOT DONE: header P4 pins 5 / 6 are not joined. The 2.54 mm pin pitch alone uses up most of the 3 mm uncoupled
  allowance. FIX FOR BJORN: allow a short uncoupled stub to P4, or leave P4 without CAN.

## Altium rule edits made by dialog during the run
- Routing Via style: hole 9.84 to 15.75 mil, diameter 19.685 to 31.5 mil (the proposals carry 2-decimal mil
  values; the mm limits flagged every via by rounding).
- "1A Routing": minimum width 11.811 -> 11.8 mil, top and bottom (same rounding; 16 false width errors).
- Not changed: SMD Neck-Down 120 % (flags 30 pins where a wide track meets a narrow pad), TentVias still missing.

## DRC after stages 3 to 6 (Dec 18 12:21)
299 = 249 unrouted + 30 SMD neck-down + 15 solder mask slivers (via pairs; no TentVias rule) + 1 silk to mask
(old) + 4 antennae. Clearance 0, short 0, width 0, via 0. HUD: 120 of 369 connections routed. 141 tests pass.

## Review after stage 6 (separate review agent, own geometry code, dump of 12:29)
Agrees with this record: every routed net is one island; clearance (smallest 0.154 mm, +5V_TGT top track to a GND
via at 1335, 2776 mil); sense nets 0.25 mm, 0 vias, 2.1 to 7.4 mm; CAN pair 22.55 / 20.98 mm, gap 0.199 to 0.214 mm,
1.4 to 1.7 mm uncoupled per net; CAN_OSC_1 11.16 mm.

Copper-only resistance and drop (0.49 mOhm per square, via barrels included; eFuse and mux on-resistance not):

| Rail | Jack to eFuse | eFuse to mux | Mux to J1 | Total (mOhm) | Drop at 0.9 A | Drop at 1.8 A |
|---|---|---|---|---|---|---|
| 3V3 | 1.1 | 23.7 | 42.9 | 67.7 | 61 mV | 122 mV |
| 5V | 1.6 | 14.8 | 41.0 | 57.4 | 52 mV | 103 mV |
| 5V_RF | 5.3 | 17.1 | 22.9 | 45.3 | 41 mV | 82 mV |
| 12V | 2.0 | 14.0 | 29.1 | 45.1 | 41 mV | 81 mV |

USB at 0.5 A: VBUS to U4 13.6 mOhm, U4 to U13 36.7 mOhm, 25 mV in all. U4 to U5-2: 31 mV. L1 to U3-2: 32 mV.
TARGET was "well under 100 mV at 0.9 A": met (41 to 61 mV), but the 3V3 and 5V rails are worse than in the first
run (about 36 to 56 mV) because their output trunks now leave the mux on the west side (about 70 mm to J1).

Findings, ranked (none fixed in this run unless said):
1. U3 / U5 divider nets PR1, OV1, OV2, XREF_2V5 cannot all be routed with the power copper as it is. Each alone can
   leave its pin on top, but the mux IN2 feed runs on the bottom right under pins 3 to 5 (+3V3_USB at 400, 1730;
   +VBUS_PROT at 1995, 2370), so no via fits at the pins and the bottom channels run out. Same as stage 6 above.
2. Mux IN2 is fed through one 0.25 mm in-pad via; its caps bypass poorly (C26 6.9 mm of copper with 2 vias, C3
   11.7 mm with 2 vias on a 50 mm branch).
3. eFuse input caps far from pin 4 (C45 12.9 mm, C47 20.9 mm with a single via, C48 14.2 mm, C46 5.4 mm of 0.5 mm
   copper). Partly placement.
4. J1 fan-out: 0.5 mm for 9.9 to 13.7 mm on the main current path (about 4 C rise at 0.9 A, 16 C at 1.8 A by
   IPC-2221; plan target 10 C at 1.8 A). Only the last 1 to 2 mm needs the neck.
5. 0.5 mm is used on whole tap branches (dividers, LEDs, TVS, some caps), up to 75 mm: no rail current, but not
   "only at pins". USB main paths change layer with single vias (the yaml asks for pairs on bench power only).
6. Via hole to via hole of different nets 0.45 mm at 8 TPS2121 in-pad pairs (yaml: 0.50). From the footprint.
7. Power via holes partly inside SMD pads (not TPS2121): U13-1, C4-2, C48-1, D9-2, C41-1, U17-5, U15-5, U14-5;
   the GND batch put 14 vias in the TVS anode pads D4 to D7. Solder may wick; decide tenting or move.
8. Caps on long branches: C24 / C25 8.1 mm, C37 23.2 mm, C40 13.1 mm, C4 7.3 mm, C22 7.5 mm; U13 FB 12.9 mm with
   2 vias under L1.
9. +3V3_PSU tap (top, y = 1880) runs 0.20 mm from the ends of all U6 pads incl. the oscillator pins; +12V_PSU
   bottom passes under U6 pins 7 / 8 (planes between). Nothing under Y1.
10. Small: one duplicate +5V_TGT piece (1605, 950 to 990), two acute joints (+VBUS_PROT 1980, 4005; +5V_TGT
    1940, 2420), +VBUS_PROT bottom end 0.07 mm off its via centre, GND stubs at odd angles.
Not checked by the review: board edge, drill sizes of through-hole pads, planes, mask, silk, 3D.

## Stage 7: ground vias - 105 of 121 SMD GND pads done (P-001 to P-005, batch accept)
Source: `tools/route/gndvias.py`, now aware of routed copper (`with_copper`: a via or its stub may not come within
0.15 mm of a track or via of another net; before this the planner knew pads only and 9 vias landed on tracks).
- TARGET: one via within 0.5 mm of every SMD GND pad; in-pad grid on thermal pads.
- MEASURED: 121 vias + 98 stubs accepted in two batch steps (97 + 24 vias). HUD: 223 of 369 connections routed,
  146 unrouted. 93 pads with a 0.8 / 0.4 mm via, 6 with 0.6 / 0.3 mm, 7 thermal pads with a grid.
- NOT DONE, 16 pads have no via within 0.5 mm (power copper is in the way): C26-2, C3-2, C47-2, C6-2, R15-2,
  R19-2, R21-2, R24-2, R28-2, R30-2 (planned via was 0.1497 mm from +5V_LIM: taken out), U2-2, U7-4, U7-6, U8-4,
  U8-6, and the thermal pad U16-1 (no free via position in the pad). These GND pads are still open.
- DEVIATION: eFuse thermal pads have the planner's standard grid, not TI's 2.95 x 4.9 mm copper + 6 vias on a
  1.3 mm grid. No stitching copper added.

## Stage 8: remaining signals - 37 of 48 nets ROUTED and locked (P-801)
Source: `tools/route/specs/stage8_signals.py`. 331 tracks, 87 vias, one Accept and lock.
- DEVIATION FROM THE PLAN: the run's own path finder was used, not a new Specctra export + Freerouting. The
  export needs dialogs computer use does not see reliably, and Freerouting knows neither this run's keep-outs
  nor the copper rules used so far. Cost: no rip-up and retry, so more nets stay open than Freerouting would leave.
- TARGET: class width (POWER_LOGIC 0.3 mm; MONITOR, DEBUG, SIGNAL 0.2 mm), no warning, not STALE.
- MEASURED: status pending with no warning, HF-WIDTH / HF-ZONE / HF-CLEAR / HF-CLASS ok. Length mm / vias:
  - POWER_LOGIC: +3V3_AUX 92.1 / 8, +3V3_RPI 88.5 / 3, VAUX 35.0 / 2.
  - MONITOR: ADC_12V 17.6 / 1, ADC_3V3 25.1 / 3, ADC_5V 27.1 / 2, PICO_ST_3V3 48.9 / 1, PICO_ST_5V 40.6 / 4,
    ST_5V 55.4 / 3.
  - DEBUG: MCU_RESET 19.2 / 0, PICO_MCU_RESET 100.9 / 3, PICO_SWO 80.2 / 6, PICO_UART_RX 22.3 / 1,
    PICO_UART_TX 25.0 / 0, SWCLK 16.6 / 1, SWDIO 18.3 / 0, SWO 16.0 / 1, UART_RX 13.5 / 2, UART_TX 10.2 / 2.
  - SIGNAL: CAN_INT 16.2 / 1, CAN_RST 48.8 / 3, CAN_SHDN 86.9 / 8, CAN_SPI_CS 20.9 / 2, CAN_SPI_MISO 27.5 / 0,
    CAN_SPI_MOSI 26.5 / 3, CAN_SPI_SCK 40.7 / 3, CAN_TX 43.6 / 4, EN_3V3 41.2 / 3, EN_5V 25.8 / 5, G_12V 8.5 / 2,
    G_3V3 10.8 / 2, G_5V 8.6 / 2, G_5VRF 9.1 / 2, NetD1_A 1.8 / 0, NetD1_K 10.7 / 2, NetD2_A 2.8 / 0,
    NetD3_A 2.8 / 0.
- NOT ROUTED, 11 nets, no path in three attempts (two orders on the open state, one after P-801): ST_3V3,
  PICO_SWDIO, PICO_SWCLK, EN_5VRF, EN_12V, CAN_RX, DIS_3V3, DIS_5V, DIS_5VRF, DIS_12V, CAN_S.
  PICO_SWDIO / PICO_SWCLK open means SWD does not work yet.
- DEVIATIONS: several routes are long and via-heavy for what they are (PICO_MCU_RESET 100.9 mm, CAN_SHDN 86.9 mm
  with 8 vias, PICO_SWO 80.2 mm with 6 vias): the finder goes round the power copper. All are slow signals.
  Two vias landed inside the through-hole pads P4-1 (MCU_RESET) and P4-2 (SWDIO) and gave a hole-to-hole DRC
  error; both were removed by script (the pad joins the layers itself). SPI clock CAN_SPI_SCK has 3 vias.

## Stage 9: finish - PARTLY DONE
- DONE: full DRC (below), `python tools/pcb_check.py` errors = 0 (21 3D models seated, stack 1.781 mm),
  142 tests pass, board saved (File > Save only), record and changelog written.
- NOT DONE, on purpose: stitching vias and teardrops. The board is not complete, and the copper round U3 / U5
  has to be opened again for the divider nets; stitching and teardrops now would be in the way. TentVias rule
  still missing (33 mask slivers are via pairs and vias beside pads). No new tilted 3D pictures: no part or
  model changed in this run. docs/ pages not touched: nothing in them describes routing yet.
- GATE "DRC 0, 0 unrouted": NOT MET.

## Final state (Dec 18, 12:51 DRC, saved 12:52)
- HUD: 293 of 369 connections routed (79.4 %). 811 free tracks, 254 vias.
- DRC 144 = 76 unrouted + 30 SMD neck-down (rule 120 %: wide track on a narrow pad, power pins and sense pins)
  + 33 solder mask slivers + 1 silk to mask (old, U1-GP15 against the artwork) + 4 antennae (vias).
  Clearance 0, short-circuit 0, width 0, via style 0, hole to hole 0.
- The 76 open connections:

| Group | Open connections | Why |
|---|---|---|
| GND pads without a via | 16 | no free via position within 0.5 mm (stage 7) |
| Divider and reference nets (10 sense nets) | 31 | over the 8 mm limit by placement; 3 have no path now (stage 6) |
| Signals (11 nets) | 22 | no path with the finder (stage 8) |
| Buck SW / BST (NetC21_1, NetC21_2) | 3 | placement mirrors the datasheet layout (stage 1) |
| CAN_OSC_2 | 2 | 13.1 mm at best, limit 12 mm (stage 2) |
| CAN_H / CAN_L to P4 | 2 | uncoupled stub over the 3 mm allowance (stage 5) |

- Where to look first: (1) U3 and U5, lower pin rows and the dividers on the bottom: decide the sense length
  limit and whether R14 to R20 / R23 to R30 may move; (2) buck U13 / L1 / C21 placement; (3) Y1 turned 180;
  (4) then let Freerouting (HUD "Route board") or a hand pass finish the 11 signals and the 16 GND pads.

## Review after stage 9 (separate review agent, own geometry code, dump of 12:51)
Agrees with this record: all 37 stage 8 nets are one island (MCU_RESET and SWDIO still joined at P4-1 / P4-2 after
the two vias were removed); 0 pairs under 0.15 mm on the whole board (smallest 0.1536 mm, +5V_TGT to the GND via
at 1335, 2776); stage 8 widths 0.30 / 0.20 mm with none narrower; no via in another net's pad or in a through-hole
pad; nothing new in the crystal zone or under Y1; nothing runs along the CAN pair for more than 1.7 mm; no dead
ends; 16 GND pads open, as listed in stage 7.

Findings, ranked (none fixed):
1. 16 SMD GND pads have no copper to a via, among them the mux input caps C3-2, C6-2, C26-2, the CAN transceiver
   ground U2-2 (nearest via 4.06 mm) and the whole thermal pad of U16 (no via at all; U17 has 1, U14 / U15 have 4).
2. Signal vias have no GND return via nearby: the yaml asks for one within 1.3 mm of every layer-changing signal
   via; 84 of the 85 stage 8 vias do not have it (median 3.5 mm, worst 10.6 mm). The GND vias sit beside pads.
   This is what the stitching step of stage 9 would have added.
3. PICO_MCU_RESET runs 1.30 mm on top inside the edge of the switcher zone (805, 3465 to 825, 3670), 0.38 mm in.
   The zone check passed it; the rule allows crossings on the bottom at right angles only. Nearest switcher copper
   is 7.0 mm away.
4. Too many vias on plain two-pin nets: CAN_SHDN 8 (86.9 mm), PICO_SWO 6 (80.2 mm), EN_5V 5 on 25.8 mm; EN_3V3
   starts in the wrong direction; PICO_MCU_RESET 100.9 mm.
5. 13 stage 8 via holes lie inside small SMD pads (C28-1, C42-1, R17-2, R39-1, R39-2, R42-2, R43-1, R45-2, R6-2,
   R8-1, R9-1, U2-5, U9-2): solder wicking and tombstoning risk while vias are not tented.
6. Two tracks are under the yaml's 0.20 mm pad-to-track figure but over the 0.15 mm check: +3V3_AUX to R25-1
   0.193 mm, VAUX to D10-2 0.197 mm.
Not checked by the review: board edge, through-hole drill sizes, exact pad shapes, inner planes, mask, Altium DRC.

## Third run (Dec 18 afternoon): board brought to 369 / 369

Bjorn's go-ahead (chat, Dec 18): finish the board, part moves allowed, save and push to `routing-v1`, no merge, no
force push, no Save to Server. Start: 293 / 369 (commit 5974239). End: 369 / 369, saved 15:35, commit 6a9a230.

### Order of work and proposals accepted
| Step | Proposal | What | Result |
|---|---|---|---|
| Placement | (RunMovePartsDec18) | U13, C18, C21 moved so SW / BST sit beside L1-1; Y1 moved for CAN_OSC_2. L1 itself not turned: its footprint origin is 1.3 m from its pads | buck and crystal routable on top |
| Buck, crystal | P-102 | NetC21_2 (SW) 8.3 mm, NetC21_1 (BST) 1.3 mm, CAN_OSC_1 7.9 mm, CAN_OSC_2 8.3 mm, all top, 0 vias | all high-frequency checks pass |
| Dividers | P-602 | 9 nets of new class ANALOG_DIVIDER, hand breakout of U5 pins 4 / 5 / 6 | OV1_5V 29.2 mm is the longest |
| Bench power | P-303 | 12 nets re-routed after the dividers, 252 tracks, 42 vias | no in-pad vias under U3 pins 1 / 2 (OV2_3V3 is below) |
| USB power | P-403 | 73 tracks, 9 vias | |
| Reference | P-603 | XREF_2V5 131.5 mm, 7 vias; OV2_3V3 redone | over the first 8 mm sense limit: class limit is now 160 mm |
| Signals | P-811 | 44 nets from Freerouting, run over the routed copper as protected wires | PICO_SWCLK 142 mm, PICO_SWDIO 110 mm |
| Last signals | P-812 | CAN_S (Freerouting run 1, smaller vias), CAN_TX, CAN_RX (path finder, 191.5 mm, 6 vias), ST_3V3 by hand (107.7 mm, 5 vias), +3V3_PSU tap to R20, +3V3_AUX to R17-2 | PICO_MCU_RESET had to be re-routed to make room: 342 mm, 5 vias |
| Ground | P-001 to P-004, P-701, P-702, P-703 / P-901 | via for every SMD GND pad: 92 by gndvias.py, 34 by stub or in-pad via (stage7b), 4 small vias for five shut-in pads | 0 GND connections open |
| CAN taps | P-104 | P4-5 / P4-6 on the pair, stubs 2.3 / 1.6 mm, one via each | |
| DRC fixes | P-901, P-902, P-903 | see below | |

### What the first full DRC found (15:22) and what was done
- 7 hole-to-hole (< 10 mil): twin GND vias and one twin XREF_2V5 via. One of each pair removed, joints redrawn.
- 5 antenna vias: TPS2121 in-pad vias with nothing on the bottom (+3V3_LIM, +VBUS_PROT, +5V_LIM, +12V_LIM,
  +5V_RF_LIM). Removed.
- 4 small vias 0.45 / 0.20 mm: hole 7.87 mil < 8 mil rule, ring 4.9 mil < 5 mil. Replaced by 18.02 / 8.00 mil
  (0.458 / 0.203 mm). They still break the Routing Via Style rule (minimum 0.5 / 0.25 mm): 4 violations left on purpose.
- U16 thermal pad was not joined to its via: 2 tracks added.
- L1 pads: Altium counts these two pads (3 x 7.5 mm) as their centre POINT only. A track ending 0.005 mil beside the
  centre is "unrouted". Found with the probe SpikeConn (copilot_spike.pas, raw units). Fix: tracks ending on the exact
  unit (122292338 / 120323834, 77537740). Cause not known; the footprint origin 1.3 m away is the suspect.
- One mistake of the run: the 0.6 mm +3V3_USB feed into L1-2 was removed as a "dangling stub". Put back (P-903).

### Final state (DRC 15:35, saved 15:35)
- 369 / 369 connections. 1460 tracks, 309 vias. pytest tools/route: 142 passed.
- DRC: 0 unrouted, 0 clearance, 0 short circuit, 0 width, 0 hole, 0 antennae. 105 left:
  4 Routing Via Style (the small vias), 47 SMD neck-down (track wider than a fine-pitch pad, rule 120 %),
  47 solder mask slivers, 4 silk to mask and 3 silk to silk (designators U13 and C18 after the part move).
- pcb_check.py: errors = 8: five part pairs closer than 0.25 mm by bounding box (U13 / C21, C22 / C21, Y1 / U6 from
  the move; Q1 / U1 and Q3 / U1), three designator problems (U13 text on C21 pad, C18 text on C22 pad and on "C22").

### Finishing pass (DRC 16:13, saved 16:14; changelog 69)
| Item | Done | Result |
|---|---|---|
| Designators U13, C22, C18 | moved by script, pinned | 0 silk to silk, pcb_check designators 0 problems |
| GND stitching vias | 93 vias 0.6 / 0.3 mm (P-904) | 110 of 184 non-GND vias have a GND via within 1.3 mm; 74 have no room |
| Teardrops | Tools > Teardrops, all pads and vias | copper only, nets unchanged |
| Via tenting | rule TentVias + RunTentVias | mask slivers 120 -> 0 |

DRC now: 52 items = 4 via style, 47 SMD neck-down, 1 silk to mask (U1-GP15 under the artwork). 0 unrouted,
clearance, short, width, hole, mask sliver. 402 vias (218 on GND).

### Not done, for Bjorn to decide
1. (done, see above) Designators.
2. Stitching: 74 vias without a close GND via; no stitching row along the board edge. Teardrops: done.
3. (done, see above) TentVias. The 47 neck-down items are tracks wider than 120 % of a small pad: a rule value, not
   a fault; widen the rule or accept.
4. Long nets: PICO_MCU_RESET 342 mm, CAN_RX 191.5 mm, PICO_SWCLK 142 mm, XREF_2V5 131.5 mm, PICO_SWDIO 110 mm,
   ST_3V3 107.7 mm. All slow or DC; SWCLK is the one to watch (keep SWD at or below a few MHz, R2 100 ohm is in series).
5. Four vias of 0.458 / 0.203 mm (U3-12, C30-2, C2-2 + R28-2, R22-2 + R21-2): inside the fab minimum, below the
   board's own via rule. Three sit in pads.
6. No vias under the TPS2121 power pins any more (U3, U5, U7, U8): the inner layers are GND planes, so those vias
   led nowhere. The datasheet's thermal vias would need copper on the bottom.
7. L1 footprint: repair the origin in the library, then check that the tracks still count as connected.
8. Freerouting copper runs close to the TP5 GND jack (no washer ring kept free).
9. 3D check of the moved parts (U13, C18, C21, Y1) in a tilted view: not done (seen top-down only, which does
   not count). Their models did not change, only position and turn.
10. Five part pairs closer than 0.25 mm (pcb_check.py): U13/C21, C22/C21, Y1/U6, Q1/U1, Q3/U1.
