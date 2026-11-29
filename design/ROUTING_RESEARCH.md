# Routing research: Squid Debugger V1 (compiled 2026-11-29)

Companion to `design/ROUTING_PLAN.md` (the pipeline) and `design/routing_constraints.yaml` (the same rules
in machine-readable form). Every rule here is tied to a source in §9. Where a source didn't give a number,
this doc says so rather than inventing one.

## 0. What the research changed in the plan

1. **Return path into Altium.** Altium's Specctra interface imports DSN and **RTE**, not SES. A documented
   Altium + external-router workflow (Electra) ends with *File » Import Specctra Route* on an `.rte` file.
   Freerouting writes `.ses` (or `.dsn` / `.scr`), not `.rte`. Two options, test both:
   a. `ses2pas.py`: SES → DelphiScript that places tracks/vias (fits the repo's existing `place_v1.pas` pattern).
   b. `ses2rte.py`: SES → RTE, then Altium's own importer. Only worth it if the RTE grammar turns out close to SES.
2. **Power trace sizing rule from TI:** the TPS2596 datasheet says to size high-current paths for **≥ 2× full-load
   current**. With a 0.9 A limit, the bench rails get sized for **1.8 A**, not 1 A.
3. **ILM correction:** the "< 50 pF on ILM" figure in earlier notes comes from the **TPS2597** datasheet, not the
   TPS2596. The TPS2596 only says to keep R_ILM close to its pin with the shortest trace (no number). Treat
   < 50 pF as a good target, not a TPS2596 requirement.
4. **AP63203 runs at 1.1 MHz** (±6 % spread spectrum). That sets how noisy the SW node is, and why the analog
   nets get a keep-out zone.
5. **Freerouting has a published scoring model and CLI knobs** (passes, via cost, optimizer threshold, layer
   directions, ignored net classes, DRC report output). The batch runner can sweep them directly.

## 1. Expert workflow (consensus across Altium, Cadence, Autodesk docs)

- Placement first. Altium: if the autorouter completes > 80 % of nets, the layer count is enough to finish by hand.
- Order: **power nets / fanout first → critical signals (oscillators, differential pairs) → quiet nets.**
- Pre-route critical nets and **lock** them (Situs: "Lock All Pre-routes"). Differential pairs must be
  hand-routed and locked before autorouting, or the router will change them.
- Width and Clearance are the most important rules. With min/preferred/max values, Situs uses *preferred*.
- Cadence: autorouters only work when **targeted** at specific nets, layers and strategies. Route
  constrained nets first, then autoroute the rest in **small net groups**; hand-route whatever fails.
- Autodesk: the autorouter uses rip-up/retry; hand-route critical signals first and leave the rest.

## 2. Tooling facts

### 2.1 Freerouting
| Item | Detail |
|---|---|
| I/O | reads `.dsn`; `-de in.dsn` (optionally `+ses` / `+rules`), `-do out.ses` (also `.dsn` / `.scr`) |
| Headless | `--gui.enabled=false` |
| Passes | `--router.autorouter.max_passes=N` |
| Optimizer | `--router.optimizer.enabled`, `--router.optimizer.improvement_threshold=PCT` (default 2.5; lower = more via reduction, slower) |
| Via cost | `--router.via_costs=N` (example value 150) |
| Skip classes | `-inc CLASS1,CLASS2` (for hand-routed classes; class names must exist in the DSN) |
| Layers | `--router.layers.routable=true,false,...`, `--router.layers.preferred_direction_horizontal=...` (top→bottom) |
| DRC out | `-drc report.json` (KiCad JSON format) |
| Threads | autorouter is single-threaded today; optimizer can use threads |
| Runtime | Java JRE 25 recommended; Docker images available |

**Freerouting scoring** (useful as one input to our own score):
- *Router score*: 0–1000. Penalises open connections (the last half of open connections weighted 2×) and
  clearance violations (count weight 25, depth weight 300, normalised by pins × layers).
- *Optimizer score*: 0–1000. Penalises excess length vs. the Manhattan MST (weight 1000), excess vias
  (weight 2000) and excess bends (weight 500). Incomplete nets / new violations veto a candidate.

### 2.2 Altium Specctra export
- *File » Export » Specctra Design*, options in the *Setup Specctra Router* dialog; also available as an
  OutJob output.
- Exports "specifically formatted" **width and clearance** rules only. Write rule scopes in the Specctra
  hierarchy: `InNet(...)`, `InNetClass(...)`, `OnLayer(...)`; combine with `OR`.
- Not exported: Class-vs-Class, in-Region scopes, Group Sets, Padstack scopes. Altium binary rules may not
  reduce to one value per primitive. **So keep-out zones and analog-vs-switcher spacing must be enforced by our
  own scripts, not by the DSN.**
- Field tips from an Altium + Electra workflow: one via drill size per export, through-hole vias only, copy
  the board outline to the Keepout layer, re-export routes every time, then *Design » Netlist » Clean All
  Nets*, DRC, and *Retrace* to tidy.

### 2.3 Altium scripting (for `ses2pas.py` output)
- Create objects with `PCBServer.PCBObjectFactory(eTrackObject | eViaObject | eArcObject, eNoDimension,
  eCreate_Default)`, set properties, then `Board.AddPCBObject(obj)`.
- Vias: `Via.X/Y`, `Size`, `HoleSize`, `LowLayer := eTopLayer`, `HighLayer := eBottomLayer`.
- Wrap changes in `PCBServer.PreProcess` / `PostProcess` so Undo stays in sync. `place_v1.pas` already does this.
- Units: `MMsToCoord` / `MilsToCoord`. `pcb_dump.txt` coordinates are mils.
- Net assignment: look up the `IPCB_Net` by name with a board iterator over `eNetObject`, then set `Obj.Net`.
  Verify on one track first.

### 2.4 SES/DSN grammar
- No official public SES spec. Best reference implementation: KiCad's `specctra.h` / `specctra_import.cpp`.
  It parses `(session … (routes (resolution …) (network_out (net … (wire (path layer width x y …)) (via …)))))`,
  scales by the session `resolution`, and maps wire types `fix / protect / route / normal` (`fix` → locked).
  Port that logic to Python.

## 3. Algorithms (background, and for the later own-router project)

- Almost all routing is heuristic: "good enough", not optimal. The standard detailed-routing loop is maze
  routing with **rip-up and reroute**.
- **PathFinder (McMurchie & Ebeling, 1995):** negotiated congestion. Nets may share resources at first; the
  cost of overused cells rises with present and historical congestion, and nets are rerouted until no overuse
  remains. It fixes rip-up-and-retry's sensitivity to net order. It has also been applied to PCB escape routing.
- Other families: grid maze (Lee / A*), line-probe, gridless / shape-based with push-aside (Specctra has been
  gridless since v10), topological (TopoR, Situs, EAGLE TopRouter).
- Own-router plan: A* on a 0.05 mm grid × 2 layers, PathFinder cost update, net ordering by criticality, then a
  smoothing pass. The 61 × 110 mm board is ~2.7 M cells per layer: fine in Python + NumPy.

## 4. Per-part layout requirements

### 4.1 AP63203 buck (U13, L1, C21) — hand route, lock
- Datasheet: VIN caps as close to the device as possible; feedback parts close to FB; ground-side vias on
  input/output caps; large GND under the device. The datasheet says 2 oz copper for 2 A; this board draws
  ≤ 0.4 A from USB, so 1 oz is fine.
- 100 nF BST cap (C21) from BST to SW. Switching at 1.1 MHz.
- General buck practice (TI): the critical loop is input cap ↔ VIN ↔ GND. Keep the SW node short and wide but
  **small in area**. Keep FB / VOUT sense away from SW. A solid ground plane on a middle layer shields and spreads heat.
- Board nets: SW = `NetC21_2` (U13-5, C21, L1); BST = `NetC21_1` (U13-6, C21); VIN = `+VBUS_PROT` (pins 2-3);
  VOUT = `+3V3_USB`.

### 4.2 TPS2596 eFuses (U14–U17) — hand route, lock
- Ceramic bypass ≥ 0.01 µF on IN, tight to the IN/GND pins, with minimum loop area (C45–C48 are 100 nF).
- High-current paths short, sized for ≥ 2× full-load current → **1.8 A**.
- GND pin to the plane right at the IC; exposed pad to the GND plane for thermal performance.
- R_ILM, EN/UVLO divider and OVCSEL resistor close to their pins, other end to the device GND by the shortest
  trace, away from switching signals.
- I_LIM = 903 / R_ILM + 0.0112 → 1.02 kΩ gives 0.896 A. TI's own example uses 909 Ω for 1 A.

### 4.3 TPS2121 muxes (U3, U5, U7, U8)
- Short, wide traces for IN1 / IN2 / OUT. For high current, vias under the input/output pins to avoid current
  and thermal bottlenecks; see TI's thermal-via example.
- Bypass caps as close to the device as possible. The datasheet gives no PR1/OV routing rule, so treat those
  divider nets as ANALOG_SENSE: short and away from the switcher.

### 4.4 Crystal Y1 ↔ MCP2515 (U6) — hand route, lock
- Outer layer, shortest traces, continuous ground plane on the adjacent layer under the whole crystal circuit.
- GND guard ring stitched with vias (no unterminated stubs). No other signals under the crystal, on any layer.
- Load caps next to the crystal, same side; their GND short and away from noisy return currents.
- Within ~12 mm of the oscillator pins. Here Y1 is ~10 mm from U6.

### 4.5 CAN (TCAN330 U2, CAN_H/CAN_L to J1)
- TI CAN layout practice: protection and filtering next to the bus connector; bypass caps tight to VCC; at
  least two vias on supply/ground connections of bypass caps and protection parts.
- Route CAN_H/CAN_L as a coupled pair. Impedance isn't critical at ≤ 1 Mbit/s.
- The TCAN330 datasheet's own §7.5.1 text could not be fetched. Read it directly before routing.

## 5. Board-wide rules

### 5.1 Current capacity
- IPC-2152 is the standard. IPC-2221/2152 charts tend to be conservative.
- Example from an IPC-2152 nomograph: 1 A at a 30 °C rise needs ~20 mil (0.5 mm) on 1 oz.
- For 1.8 A at a 10–20 °C rise, outer 1 oz: start at **1.0 mm**, confirm with an IPC-2152 calculator
  (Sierra Circuits / DigiKey). Inner layers need about 2× the width, but here they're planes.

### 5.2 Return paths and stitching
- L2/L3 solid GND, no splits; signals reference the adjacent plane.
- Every signal via that changes layers changes reference plane, so it needs a GND stitching via next to it.
  Cadence: within 1–2 mm. JLCPCB: two vias within 50 mil.
- For slow signals (GPIO, UART, SPI) a nearby via in a general stitching array is enough. Fast signals need
  purpose-placed vias.

### 5.3 Planes and pours
- Altium: only pour polygons before autorouting when needed for unusual pre-routes.
- Pour GND on L1/L4 after routing and stitch it to L2/L3.

### 5.4 Fab limits (JLCPCB, 4-layer, 1 oz)
| Item | Capability | Design to |
|---|---|---|
| Trace / space | 3.5 / 3.5 mil (0.09 mm) | ≥ 0.15 mm (fabs suggest ≥ 6 mil for cost/yield; a user was rejected under 0.1 mm) |
| Via hole / diameter | 0.20 / 0.45 mm | 0.30 / 0.60 mm signal, 0.40 / 0.80 mm power |
| Hole-to-hole (different nets) | 0.5 mm | 0.5 mm |
| Pad to track | 0.2 mm | 0.2 mm |
| Copper to edge (inner) | 0.40 mm | 0.40 mm |
| Annular ring (PTH, 1 oz) | 0.13 mm | ≥ 0.15 mm |

## 6. Scoring our results
Hard fails: any unrouted connection, DRC error, POWER width violation, or copper inside a keep-out zone.
Then rank by: Freerouting optimizer score; via count; bottom-layer length (artwork side); length over the
Manhattan MST; signal vias without a nearby GND via; parallel run near the switcher. Weights are in
`routing_constraints.yaml`.

## 7. Net classification for this board
Built from `tools/altium/pcb_dump.txt` (105 nets, GND has 138 pads). See `routing_constraints.yaml →
net_classes` for the full lists. Hand-route and lock: SWITCHER, CLOCK, POWER_BENCH, POWER_USB, CAN_DIFF,
ANALOG_SENSE. Autoroute: POWER_LOGIC, MONITOR, DEBUG, SIGNAL. GND goes to the planes.

## 8. Open checks before routing
- Read TCAN330 §7.5.1 (layout) directly.
- Confirm the AP63203 pin order against the footprint (pinout assumed: 1 FB, 2 EN, 3 VIN, 4 GND, 5 SW, 6 BST;
  the dump shows pins 2 and 3 both on `+VBUS_PROT`, so EN is tied to VIN).
- Confirm Altium's DSN exports the net classes named above (required for Freerouting's `-inc`).
- Test whether *File » Import Specctra Route* exists in the installed Altium and what `.rte` grammar it expects.
- eFuse footprint: done upstream (commit 7f31ad3, checked against TI DDA0008B). Thermal pad is on GND.

## 9. Sources
- Freerouting README, CLI args, scoring: github.com/freerouting/freerouting (`docs/command_line_arguments.md`, `docs/scoring.md`)
- Altium, Specctra interface: altium.com/documentation/altium-designer/design-tools-interfacing/specctra-router
- Altium, interfacing table (DSN & RTE): altium.com/documentation/altium-designer/design-tools-interfacing
- Altium + Electra workflow tips: altiumpcbdesigner.blogspot.com/2022/
- Altium, Situs essentials / preparing for routing: altium.com/documentation/altium-designer/pcb/routing/situs-topological-autorouter, …/preparing-pcb-routing
- Altium scripting (via example, PreProcess/PostProcess): altium.com/documentation/altium-designer/scripting/vbscript/support; …/altium-dxp-developer/pcb-api-system-interfaces-reference; blog.mbedded.ninja (PCB API)
- KiCad Specctra import: docs.kicad.org/doxygen/specctra__import_8cpp_source.html
- Cadence, autorouting workflow: resources.pcb.cadence.com/home/does-autorouting-fit-in-a-standard-pcb-design-workflow
- TI TPS2596 datasheet (SLVSET8A): ti.com/lit/gpn/TPS2596 · TI TPS2597 (ILM < 50 pF): ti.com/lit/gpn/tps2597
- TI TPS2121 datasheet (SLVSEA3F): ti.com/lit/gpn/TPS2120
- Diodes AP63203 datasheet (DS41326): mouser.com/datasheet/2/115/AP63200_AP63201_AP63203_AP63205-1525010.pdf
- TI buck layout practice (LMR66420, LMQ61460 datasheets)
- Crystal layout: TI AM67 datasheet; Microchip oscillator layout guidance pages
- CAN layout: TI TCAN1046A / TCAN33x datasheets
- Return paths / stitching: Cadence PCB blog & eBook; JLCPCB blog; Altium "stitching vias"
- IPC-2152: Altium resources (trace width vs. current); Sierra Circuits calculator
- JLCPCB capabilities: jlcpcb.com/capabilities/Capabilities; labbook.skippy.org.uk (JLC table); embdev.net thread
- PathFinder: McMurchie & Ebeling, FPGA '95 (doi 10.1145/201310.201328)
