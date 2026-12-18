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
