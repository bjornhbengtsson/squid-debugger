# Routing plan: scripted Altium ↔ Freerouting pipeline (handoff)

Status: plan only, nothing built. Research and sources: `design/ROUTING_RESEARCH.md`.
Engineer-in-the-loop HUD and authority model: `design/ROUTING_HITL.md`.
Rules for the scripts: `design/routing_constraints.yaml` (net classes, zones, fab limits, Freerouting sweep, scoring). Board: Squid Debugger V1, `hardware/DebugBoard.PcbDoc`,
61 × 110 mm, 4 layers (L1 SIG / L2 GND / L3 GND / L4 SIG), 161 parts placed, **not routed**.
Placement is not signed off yet. Placement quality matters more than the router: finish it first.

## Goal
Route better than Altium's autorouter by doing what experts do: set constraints, hand-route the critical nets
and lock them, autoroute the bulk, then score and verify. Don't write a new maze router for this board.

## Verified facts (Nov 2026)
- Freerouting (github.com/freerouting/freerouting): reads Specctra `.dsn`, writes `.ses`. CLI `-de <in.dsn>
  -do <out.ses>`, headless mode documented, Docker images, beta API. Java JRE 25 recommended. Altium is
  **not** in its list of supported tools.
- Altium: exports Specctra DSN (File » Export). The Specctra interface imports **DSN and RTE, not SES**.
  So the missing piece is **SES → Altium**.
- Altium rules are a superset of Specctra's (Specctra has a fixed scope order). Check the exported rules
  in the DSN and patch them.
- Claude can't edit .PcbDoc directly. Write changes as DelphiScript, same pattern as `tools/altium/place_v1.pas`.
  `pcb_dump` gives real pad and text geometry.

## Pipeline
```
Altium  1 rules script (net classes, widths, clearances)
        2 hand-route critical nets, mark them fixed
        3 File » Export » Specctra DSN
Python  4 tools/route/dsn_check.py  verify/patch rules, lock fixed nets
        5 tools/route/run_fr.py     Freerouting headless, N runs / settings
        6 tools/route/score.py      rank the results
        7 tools/route/ses2pas.py    best .ses → DelphiScript (tracks + vias)
Altium  8 run the generated script
        9 DRC, teardrops, cleanup, review
```

## Hand-route and lock (never autoroute)
| Area | Rule |
|---|---|
| AP63203 buck U13 + L1 | tight input-cap hot loop, short and wide SW node, FB away from SW and L1 |
| eFuse U14–U17 → TPS2121 → J1 | ≥ 0.5 mm or polygons (IPC-2221: ~0.3 mm for 1 A at 10 °C rise, 1 oz outer); up to 0.9 A |
| eFuse and TPS2121 thermal pads | via field to L2/L3 GND (12 V short ≈ 11 W bursts) |
| eFuse ILM (R60/63/67/71) | resistor at the pin, shortest trace, away from SW (< 50 pF is a TPS2597 figure; good target) |
| Y1 ↔ MCP2515 | very short, ground guard, nothing routed underneath |
| CAN_H / CAN_L | tight differential pair (impedance not critical at ≤ 1 Mbit/s) |

## Global rules
- L2/L3 solid GND, no splits. Stitching vias, plus a GND via beside every signal via that changes layers.
- Net classes: POWER 0.5 mm, SIGNAL 0.2 mm, ANALOG (ADC dividers R50–R55 + C42–C44), kept away from U13/L1.
- Clearance and via size from the fab (e.g. 0.3 mm drill / 0.6 mm pad).
- Bottom side holds the halftone artwork. Prefer top-layer routing; keep pads/designators clear of the art.

## Scoring (score.py)
| Metric | Weight |
|---|---|
| 100 % complete, 0 DRC errors | required |
| POWER nets at their class width | required |
| via count | high |
| signal length near U13/L1 (keep-out zone) | high penalty |
| total length vs. Manhattan ideal | medium |
| bottom-layer copper | low penalty |
Run Freerouting 5–20× with different settings / net orders and keep the best score.

## Build order
1. Rules generator (DelphiScript from a table).
2. Manual round-trip test: export DSN → route in the Freerouting GUI → confirm the SES parses. Proves the pipeline.
3. `ses2pas.py`: SES parser → DelphiScript placing tracks/vias (units: SES resolution → mm; layer names;
   net mapping). **Start here in Claude Code.**
4. `run_fr.py` + `score.py`.
5. Hand-route the critical nets, lock them, run the full pipeline.

## Open questions to check first
- Exact Altium menu and DSN options in the installed version; does it export rules and fixed (protected) tracks?
- Can Altium import RTE well enough to skip ses2pas (SES → RTE conversion)? Test once; DelphiScript is the fallback.
- Freerouting version and its CLI flags for passes / optimizer (`docs/scoring.md` in its repo).
- Fab choice: final clearance, via and trace minimums.

## Later (portfolio project, not for this board)
Your own router: grid A* + rip-up-and-reroute (PathFinder negotiated congestion), in Python.
