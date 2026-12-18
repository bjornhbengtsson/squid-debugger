# Unattended routing run: Fable routes the whole board (plan, Dec 18 2026)

Bjorn's request: he leaves the PC; Claude (Fable, local Claude Code session on this PC, driving Altium 26.11.1) routes the
whole Squid Debugger V1 board alone, researching each trace for power and signal integrity against the datasheets and
EE practice. The older pipeline notes are in `design/ROUTING_PLAN.md`; what works in Altium is in `design/ROUTING_HITL.md`.

**STATUS: plan saved, NOT started. Copper and saving the board are NOT yet authorised: Bjorn must say so in chat
(section 6, item 1) before stage 0.**

## 1. Output
- Routed board on a new branch `routing-v1`, saved and committed (files by name) after each stage. Main untouched, no
  merge, no force push, Save to Server never clicked.
- `design/ROUTING_RECORD.md`: one entry per net: current, width and why, layer, vias, length, datasheet section followed,
  check results. The target is written BEFORE the route is drawn and measured after.
- Final report: DRC, unrouted count, every deviation from a datasheet or rule, anything not done, where Bjorn should look first.
- Changelog entry per stage in `design/V1_CHANGELOG.md` (what / why / alternatives).

## 2. How a route is made (no human in the loop)
1. Fresh board dump (HUD Dump board or RunBridgeDump) -> pad positions from `route_session/board_dump.json`.
2. Route written as a proposal file (tracks + vias, 45 degree corners, straight segments only: arcs are unproven).
3. Copilot hard checks: HF-CLEAR 0.15 mm, class width, zones, HF-CLASS (max vias, max length, pair coupling).
4. Show ghost -> zoomed screenshot -> compare with the datasheet layout figure.
5. Accept and lock (one undo step) -> dump -> Altium DRC for the stage.
6. Stage gate passed -> clear ghost -> save PcbDoc -> commit + push to `routing-v1`.

## 3. Research before copper, per net group
- Datasheet layout section: fetch the PDF, render the layout pages with PyMuPDF and read them as images (TPS2121,
  TPS259621, AP63203, MCP2515 + crystal, TCAN330, MIC2544, TLV704, LM4040). Fill the missing `layout_page` in
  `reference/parts.yaml` (verified pages only).
- Power integrity: worst-case current per trace (bench rails 1.8 A = 2 x the 0.9 A eFuse limit), IPC-2152 width for a
  10 C rise on 1 oz outer copper, voltage drop jack -> J1, vias per layer change from via current, thermal via arrays
  under eFuse (TI: 2.95 x 4.9 mm copper + 6 vias 0.33 on a 1.3 grid) and TPS2121 pads.
- Signal integrity: every trace over solid GND (L2/L3 stay solid), a GND via beside each layer change (within 1.3 mm),
  smallest buck hot loop and SW node, crystal on top with no vias and a guard, CAN as a coupled pair, sense nets short
  and out of the buck zone, SWCLK apart from SWDIO.
- Values and classes: `design/routing_constraints.yaml`; research: `design/ROUTING_RESEARCH.md`.

## 4. Stages and gates
| # | Stage | Gate before the next stage |
|---|---|---|
| 0 | Prepare (below) | Rules read back correctly, tests pass |
| 1 | Buck converter U13 / L1 / C21 (NetC21_2 SW, NetC21_1 BST), 0.8 mm | Loop and SW area match the AP63203 layout figure |
| 2 | Crystal Y1 - U6 (CAN_OSC_1/2), 0.2 mm | Top only, 0 vias, <= 12 mm |
| 3 | Bench power: jack, TVS, eFuse, TPS2121, J1 (12 nets), 1.0 mm, neck 0.5 mm, 2 power vias per layer change; TPS2121 vias back IN-PAD | Width, drop, via count per the record |
| 4 | USB power (+VBUS, +VBUS_PROT, +3V3_USB), 0.6 mm | Same |
| 5 | CAN pair, 0.25 mm / 0.20 mm gap | <= 3 mm uncoupled |
| 6 | Sense and limit-setting nets (28), 0.25 mm | <= 8 mm, outside the buck zone |
| 7 | Ground vias: `gndvias.py` re-planned around the new copper, batch accept | One via within 0.5 mm of every SMD GND pad |
| 8 | Remaining 48 signals: new Specctra export with accepted copper fixed, `ses.py run`, each route reviewed | No route accepted with a warning or STALE |
| 9 | Finish: stitching vias, teardrops, full DRC, `pcb_check.py`, tilted 3D look, pictures, docs | DRC 0, 0 unrouted |

A separate review agent audits the board dump against the record after stages 3, 6 and 9.

### Stage 0
- Branch `routing-v1` from the branch that holds the via-less board (`remove-vias`: 73bf098 script, 5ff1aa3 board,
  d9f62b2 Bjorn's Dec 4 board save, 16 TPS2121 vias removed) unless it is merged into main first.
- Dated backup copy of `hardware/DebugBoard.PcbDoc` outside the repo.
- Altium rules: default solder mask expansion 10 mil -> fab value (about 2 mil; TentVias stays), old V0 scopes in the
  width rules "1A Routing" / "2A Routing", clearance 0.15 mm, via rule to match 0.3/0.6 and 0.4/0.8 mm.
- Full dump + new Specctra export (the old ones still hold the 16 vias); move DebugBoard.cctpref to route_session/.
- New tool: waypoints (pad refs + points) -> proposal file, with tests. Today proposals only come from
  `proposal.py demo`, `ses.py` and `gndvias.py`.

## 5. Stop rules (stop, record, do not guess)
- A net fails a datasheet rule or hard check after three attempts: leave it unrouted, record why.
- A part would have to move: never move parts; record the conflict.
- Altium crashes or freezes twice in a row: stop at the last saved stage.
- Bottom artwork: route on top where possible; never cut the artwork; record any bottom copper under it.
- Never: Save to Server, merge, force push, `git add design`, ArtOff, PlaceV1 without the pin step.

## 6. Needed from Bjorn before he leaves
1. Say in chat: Claude may add copper, save `hardware/DebugBoard.PcbDoc` and push to `routing-v1` without asking
   (lifts "do not save" and "not routing yet" for this job only).
2. PC unlocked and awake (a lock screen blinds computer use): screen lock and sleep off.
3. Session permission mode set so tool calls do not wait for a click.
4. Merge `remove-vias`, or say to branch from it.
5. Altium open on `hardware/Debugging Board V1.PrjPcb` with RouterCopilot.PrjScr and SquidPcbTools.PrjScr loaded; other
   pop-up apps closed.

## 7. Limits
- Many hours; the record and per-stage commits allow a resume after an interruption.
- Geometry, rules and datasheet guidance can be checked; nothing is simulated or measured.
- Bjorn reviews the board before ordering.

## 8. Practical notes for the session that runs this
- Read CLAUDE.md first (Altium gotchas). Bring Altium forward with a PowerShell AppActivate script, never
  open_application. If Altium is closed: `Start-Process D:\altium\X2.EXE "<path to the .PrjPcb>"`, then Start-Process
  each .PrjScr.
- File > Run Script lists the scripts; close the HUD before any other script or Test Queries; close copilot_hud.pas in
  the editor before RunCopilotHud; take a screenshot before clicking the HUD (it moves on each run).
- First click on the board after using the HUD only focuses it. `python tools/route/copilot.py --watch` must be
  restarted after changing tools/route. Tests: `python -m pytest tools/route -q`.
- Keep CRLF on .pas/.dfm. Leave untracked `tools/silk_art.py` and `tools/altium/silk_dots.txt` alone.
