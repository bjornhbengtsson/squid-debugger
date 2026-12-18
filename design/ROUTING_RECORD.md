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
