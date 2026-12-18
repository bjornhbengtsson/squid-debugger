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

## Stage 3: bench power, 12 nets (Dec 18) - ROUTED and locked (P-301)
Source: `tools/route/specs/stage3_bench.py` (path finder `tools/route/pathfind.py`). 239 tracks, 40 vias,
one Accept and lock, one undo step.
- TARGET: 1.0 mm, neck 0.5 mm only at pins, two power vias (0.8 / 0.4 mm) per layer change, TPS2121 in-pad vias
  back (0.52 / 0.25 mm at the old vendor positions), drop per rail well under 100 mV at 0.9 A.
- MEASURED (proposal check + dump after the Accept): HF-WIDTH ok (127 pieces necked to 0.5 mm), HF-ZONE ok,
  HF-CLEAR ok (0.15 mm), HF-CLASS ok, no bend other than 45 degrees, every net one island.
  Board: 75 of 369 connections routed, 294 unrouted, 16 nets locked.

| Net | Copper length incl. taps (mm) | Vias |
|---|---|---|
| +3V3_PSU | 102.6 | 1 |
| +3V3_LIM | 46.3 | 3 |
| +3V3_TGT | 139.8 | 5 |
| +5V_PSU | 55.9 | 1 |
| +5V_LIM | 28.7 | 3 |
| +5V_TGT | 137.3 | 5 |
| +5V_RF_PSU | 45.6 | 1 |
| +5V_RF_LIM | 27.7 | 3 |
| +5V_RF_TGT | 43.9 | 2 |
| +12V_PSU | 82.7 | 3 |
| +12V_LIM | 29.5 | 3 |
| +12V_TGT | 135.2 | 6 |

Via counts include the in-pad vias under the TPS2121 pins. 16 in-pad vias are back in total; they also sit on
+3V3_USB, +VBUS_PROT and GND pins of the muxes (those nets get their tracks in stage 4 and 7).

Main current paths (1.0 mm unless noted), R = 0.49 mohm/sq * L / w, drop at 0.9 A:

| Rail | eFuse -> mux (mm) | mux cap -> P3 (mm) | R of the two pieces | Drop at 0.9 A |
|---|---|---|---|---|
| 3V3 | 41.3 | 60.0 | 50 mohm | 45 mV |
| 5V | 23.4 | 63.2 | 42 mohm | 38 mV |
| 5V RF | 22.3 | 21.6 (all top) | 22 mohm | 19 mV |
| 12V | 24.6 | 33.2 | 28 mohm | 25 mV |

Temperature rise (IPC-2221, outer layer): 1.0 mm at 1.8 A about 5 C; 0.5 mm at 0.9 A about 3.4 C.

DEVIATIONS
- J1 fan-out (P3 -> J1 pins 1..4) is 0.5 mm, 10.5 to 13.9 mm long, not 1.0 mm: the JST-GH pitch is 1.25 mm, so
  1.0 mm tracks do not fit between the pins. Adds about 12 mohm per rail (about 11 mV at 0.9 A). Hand-written
  on four levels (y = 312 / 341 / 370 / 399 mil); the path finder is kept out from under the J1 body.
- Mux pin 1 to pin 8 (the two OUT pins) is joined at 0.5 mm, pads are 0.4 mm wide.
- Taps to bypass caps, the PR1/OV and ADC dividers, D8/D9 and R14/R20/R23/R29/R32/R35 are 0.5 mm (class minimum)
  and some are long. They carry microamps to milliamps.
- Bottom copper UNDER THE ARTWORK: the +3V3_TGT, +5V_TGT and +12V_TGT trunks and some taps run on the bottom
  layer across the mantis area. Copper under silk does not cut the artwork (silk is printed over mask), but the
  mask surface is slightly raised along the tracks. Recorded as the plan asks; no artwork was changed.

ALTIUM DRC after the stage (Dec 18 11:17): 331 = 294 unrouted + 20 SMD neck-down + 10 mask slivers + 1 silk to
mask + 6 antennae. Clearance 0, short circuit 0, width 0, via style 0.
- SMD neck-down (rule 120 %, Altium default): 8 at the eFuse pins 4/5 (1.0 mm track on a 0.6 mm pad, 167 %),
  12 at the mux pins 1/7/8 (0.5 mm on 0.4 mm, 125 %). Left as is and the rule not touched: wide copper at a power
  pin is what the TI layouts show. BJORN TO DECIDE: raise the rule to 170 %, or neck the last 0.5 mm.
- Mask slivers (10): between the two vias of a pair (3.1 to 4.6 mil). They go away when vias are tented
  (TentVias rule is missing, see stage 0).
- Silk to mask (1): U1-GP15 against a bottom artwork piece. Not from this run.
- Antennae (6): in-pad vias whose nets have no track yet (stage 4 and 7).
- Via style rule: first run flagged all 40 vias. Cause: proposals carry mils with 2 decimals (9.84 / 15.75 /
  31.50 mil), 0.002 mil outside limits typed in mm. Limits set in the Rules dialog to hole 9.84 to 15.75 mil,
  diameter 19.685 to 31.5 mil. No via changed.
