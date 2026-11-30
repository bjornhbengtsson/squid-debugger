# Router copilot: engineer-in-the-loop design (handoff)

Extends `ROUTING_PLAN.md`. Goal: the engineer stays the authority over every copper change, can pause,
ask questions, add requirements mid-run, and release parts of the board to autoroute.

## 1. Authority model (the core rule set)
Every net, and optionally every region, has an owner state:

| State | Who may change copper | How it gets there |
|---|---|---|
| `LOCKED` | engineer only | engineer locks it, **or edits it by hand** (touched = owned) |
| `PROPOSED` | nobody until a decision | router produced a candidate; shown as ghost tracks |
| `RELEASED` | router, within the constraints | engineer releases a net, class or region |
| `UNASSIGNED` | nobody | default for every net at session start |

Rules:
1. The router never modifies `LOCKED` copper. If a released net can only complete by ripping up locked
   copper, the router **asks** (shows the conflict) and doesn't act.
2. Nothing reaches real copper without an *Accept*, except in Auto mode, and then only for `RELEASED` items.
3. A hand edit detected by the bridge dump automatically sets those nets to `LOCKED`.
4. Hard-fail checks (`routing_constraints.yaml → scoring.hard_fail`) block every Accept, even in Auto.
5. Every accepted change is logged with the rule/requirement IDs it was checked against (traceability).

## 2. Modes
- **Manual**: the router only runs when asked ("propose CAN_INT").
- **Assist** (default): the router works through the released batches one at a time, proposes, and waits.
- **Auto**: the router accepts its own proposals for released items that pass every hard check, and stops on
  any warning, conflict or question.
- **Pause**: available in every mode; finishes the current Freerouting call and discards its result.

## 3. Components
| Piece | Runs | Job |
|---|---|---|
| HUD panel | Altium, DelphiScript modeless form + timer (≈1 s) | mode, progress, pending proposals, checks, ask/rule box, buttons |
| Preview layer | Altium, one mechanical layer (e.g. Mech 15 "ROUTE_PROPOSAL") | ghost tracks for proposals, with no electrical effect |
| Bridge script | Altium, DelphiScript (extends `place_v1.pas` DumpV1) | dump board → JSON; apply accepted proposals as real tracks/vias with nets; clear the preview |
| Orchestrator | Python | owner state, batching, DSN export trigger, Freerouting runs, scoring, constraint checks |
| Freerouting | Java, headless | routes the released nets; everything else exported as fixed/protected |
| Claude | Claude Code session (terminal beside Altium) | answers questions from session state; drafts YAML rule changes for approval |

Altium scripts are single-threaded, so the HUD never waits on the router. It only reads and writes files on
its timer.

## 4. Session folder protocol (`route_session/`)
- `state.json` (orchestrator → HUD, rewritten atomically: write `.tmp`, then rename):
  mode, batch, progress, `owners{net: state}`, `proposals[]`, `checks[]`, `messages[]`, `constraints_version`.
- `commands.jsonl` (HUD → orchestrator, append-only; each line gets an id and timestamp):
  `{"cmd":"mode","value":"assist"}` · `{"cmd":"release","class":"DEBUG"}` · `{"cmd":"release","region":[x1,y1,x2,y2]}`
  · `{"cmd":"lock","net":"CAN_H"}` · `{"cmd":"accept","id":"P-014","lock":true}` · `{"cmd":"reject","id":"P-014","why":"..."}`
  · `{"cmd":"retry","id":"P-014","hint":"keep on top layer"}` · `{"cmd":"pause"}` · `{"cmd":"ask","text":"..."}`
  · `{"cmd":"require","text":"keep ADC traces 3 mm from L1"}`
- `proposals/P-014.json` (geometry, nets, score, checks) + `P-014_preview.pas` / `P-014_apply.pas` (generated scripts).
- `board_dump.json`: written by the bridge after any accept or on request; the orchestrator diffs it to find hand edits.
- `log.jsonl`: every decision, with who made it and the requirement IDs checked.

## 5. One loop iteration (Assist mode)
1. The engineer releases a class or region in the HUD.
2. The orchestrator picks the next batch (power-first order), asks the bridge for a fresh DSN, marks
   non-released nets fixed, and runs Freerouting (sweep from the YAML). It scores the results and checks zones and widths.
3. It writes the best candidate as a proposal. The HUD shows it, and the bridge draws ghost tracks on Mech 15.
4. The engineer clicks Accept / Accept and lock / Retry (with a hint) / Reject.
5. On Accept, the bridge applies real tracks and vias, clears the ghost, and dumps the board. The orchestrator updates owners and logs it.
6. Repeat until the batches are done, then run a full Altium DRC.

## 6. Questions and live requirements
- **Ask** (DROPPED Nov 30, section 24): the question goes to Claude with `state.json`, `routing_constraints.yaml`, the proposal JSON and recent log
  lines. The answer goes back into `messages[]`. Typical questions: "why this layer?", "what blocks CAN_INT?",
  "what if R50 moves 2 mm left?"
- **Add rule**: Claude turns the sentence into a YAML diff with a new requirement ID (e.g. `REQ-RT-013`) and shows it.
  The engineer approves it, the constraints version bumps, and open proposals are re-checked. Any that fail are withdrawn.
- Requirements live in git (`routing_constraints.yaml`), so every change is reviewable, the way a requirements
  baseline works in aerospace programs.

## 7. HUD contents (see the mockup in chat)
Mode pills + Pause · progress (routed / total, from ratsnest count) · current batch and who released it ·
pending proposal card (nets, layer, length, vias, score delta, Accept / Reject / Retry / Accept and lock) ·
hard-check list (✓ / ⚠ / ✗) · owner counts (locked / free / pending) · ask / add-rule text box.

## 7a. Part datasheets in the loop
Source of truth: `reference/parts.yaml` (designator → part, datasheet URL, revision, layout page, extracted notes).
If a component in Altium has a `Datasheet` / `ComponentLink1URL` parameter, the bridge dump reports it, and a
mismatch with `parts.yaml` is shown as a ⚠ (don't silently pick one).

**HUD: "Parts in play" strip.** Shown for the current proposal's nets, or for the component(s) selected in
Altium (the bridge reports the selection on its timer). For each part:
`U14 · TPS259621 · [Datasheet] [Layout p.—] [Notes]`
- *Datasheet* opens the PDF; *Layout* opens it at `#page=N` when `layout_page` is verified, else page 1 plus a
  "search: Layout" hint; *Notes* expands the extracted rules (from ROUTING_RESEARCH §4).
- Opening a URL from DelphiScript: use whatever shell-open call the installed Altium scripting API supports (verify
  first). Fallback: copy the URL to the clipboard and show it.

**For the AI.** When the orchestrator sends Claude a question or a proposal review, it attaches the `parts.yaml`
entries for every part touching those nets: URL, layout section, notes. Claude Code can read the
cached PDF text (`reference/_cache/*.txt`, made with `pdftotext` by `tools/route/fetch_datasheets.py`) or fetch
the URL, and must cite the section it used in its answer. Cache is gitignored: datasheets stay out of the repo.

**Upkeep.** `missing:` in `parts.yaml` lists board parts without a datasheet (Y1, L1, headers, banana jacks).
The HUD shows "no datasheet" for those until they're filled in. Fill in a `layout_page` only after checking
it in the PDF.

## 8. Build order
1. Read-only HUD: progress + `state.json` display (prototype from the AltiumProgressHUD idea; write our own code, since that repo has no license).
2. Bridge dump → `board_dump.json`, plus hand-edit detection.
3. Preview layer drawing from a proposal JSON.
4. Orchestrator with Manual mode only: one batch, one proposal, Accept applies it.
5. Commands for release / lock / reject / retry; then Assist; Auto last.
6. Claude Q&A and add-rule via the Claude Code session.
7. Parts strip + datasheet links (can come early: it only needs `parts.yaml` and the selection report).

## 9. Risks to check early
- ~~DelphiScript modeless forms + timers~~: confirmed Nov 29, see section 10.
- Applying scripted tracks must connect to pads exactly (endpoint snapping) or Altium flags opens. Test on one net.
- Freerouting must respect fixed wires from the DSN; confirm with a locked net.

## 10. What works in the installed Altium (Step 0 spike, Nov 29 2026)
Run by a Claude Code session on the PC, which reported the version as 26.11.1. Spike files: `tools/altium/copilot_spike.pas`
/ `.dfm` (kept as the place to try a new API call; not part of `RouterCopilot.PrjScr`).

| Question | Result |
|---|---|
| Modeless form (`Form.Show`, `FormStyle = fsStayOnTop`, hand-written `.dfm`) | Works. Altium stays usable; parts can be clicked with the form open |
| `TTimer` in the `.dfm`, 1 s | Works: 32 ticks in 32 s |
| `.PrjScr` listing only the `.pas` | Works: Altium pairs the `.dfm` by file name |
| Reading a file every tick (`TStringList.LoadFromFile`) while Python renames a new one over it | Works: 0 rename retries in 376 writes |
| Selection, 2D: `Board.SelectecObject[i]` with `ObjectId = eComponentObject` | Works (HUD run, Nov 29): top-side U6 and bottom-side R71 both show up |
| Selection, 3D view | A click selects the **component body**, not the component: map `eComponentBodyObject` → `O.Component.Name.Text` |
| Open URL: `CreateOleObject(...)`, `ShellExecute` | **Fail: "Undeclared identifier"** in this Altium |
| Open URL: `RunApplication('explorer.exe "<url>"')` | Works: the default browser comes to the front. `#page=N` survives: the Layout button lands on page 33 (checked by Bjorn in the browser, Nov 29) |
| Clipboard: `TEdit.SelectAll` + `TEdit.CopyToClipboard` | Works |

HUD run in Altium 26.11.1 (Nov 29, `RunCopilotHud`, orchestrator running):

| Item | Result |
|---|---|
| Form loads, no DFM or compile error | Pass |
| Heartbeat counts in the status line; ASSIST pill marked (and green: `TPanel.Color` works) | Pass |
| "0 / 369 connections routed", bar, 7 check lines | Pass |
| U3 → TPS2121 with Datasheet / "Layout p.33" / Notes | Pass |
| R71 → "No datasheet", no buttons | Pass |
| L1 → "Würth" and "µH" (UTF-8 file with byte-order mark, read by `TStringList.LoadFromFile`) | Pass. "µH" was outside the visible part of the row; it now shows in Notes |
| Selection in the 2D view | Pass |
| 6 selected → first 4 rows and "+ 2 more selected" | Pass |
| Datasheet / Layout buttons bring the browser forward | Pass. The Layout button for U3 lands on page 33 (checked by Bjorn in the browser) |
| Notes; Copy URL → clipboard | Pass |
| Pause, mode pill, Ask with `"` → `commands.jsonl`, "logged:" in the terminal, `log.jsonl` | Pass (the quote arrives escaped and parses) |
| Orchestrator stopped → "state not updating for N s" after 5 s | Pass |
| Close, run `RunCopilotHud` again | Pass. The form opens about 39 px further right and down each time (Windows default placement) |
| Collapse / Expand button (sets the form's `ClientHeight` from script: 546 ↔ 78) | Pass; a rerun starts expanded |

Three defects found in that run and fixed:
- HUD-local messages ("URL copied", "sent: …") were replaced by the orchestrator's message within one tick. They now
  stay for 4 ticks (`LocalMsg`, `GMsgHold`).
- A long "use" text (L1) is cut off by the row's buttons. Notes now starts with the full part and use line.
- After a restart, `copilot.py` logged every old command in `commands.jsonl` again. Harmless while commands are only
  logged, but it would replay Pause / Accept later. `log_commands` now skips a command already in `log.jsonl` (test added).

Rules that follow from it:
1. **An undeclared global identifier is not caught by `Try/Except`.** The script stays paused in the debugger and every
   other script is refused ("Another script executing now") until Run » Stop. So a call ships only after it has run
   once in this Altium. `copilot_hud.pas` lists the global calls it relies on in its header; try anything new in the
   spike first. (Calls on an object, such as a property of a control, fail as normal exceptions and can be caught.)
2. DelphiScript has no JSON or YAML parser. `state.json` stays the source of truth, and the orchestrator also writes
   two flat views beside it for the HUD: `state.hud` (`key=value` lines, pre-rendered progress text and bar) and
   `parts.hud` (`designator|part|use|datasheet|layout_url|layout_label|notes`). Both start with a `#` comment line,
   which also absorbs the UTF-8 byte-order mark if Altium does not understand it.
3. The HUD writes `commands.jsonl` by load / add / save (`TStringList`), in the Windows code page. The orchestrator
   reads UTF-8 first and falls back to cp1252, and counts lines to find new commands.
4. `RunApplication` + `explorer.exe` is the URL opener; the HUD always puts the URL in a box with a Copy button as
   the fallback. `#page=N` is kept (confirmed Nov 29), so no other opener is needed.

## 11. Read-only HUD (build steps 1 and 7): what exists
- `tools/route/copilot.py` (`--watch` for a 1 s heartbeat): reads `pcb_dump.txt`, `routing_constraints.yaml`,
  `parts.yaml`; writes `state.json`, `state.hud`, `parts.hud`; logs HUD commands to `log.jsonl` without acting on them.
  Tests: `python -m pytest tools/route -q`.
- Progress total = Σ over nets of (groups of pads not already touching − 1) = **369**, the same number as Altium's
  DRC "unrouted" count. `DumpV1` writes no copper, so *routed* stays 0 until the bridge dump (build step 2) exists.
- `tools/altium/copilot_hud.pas` / `.dfm`, entry `RunCopilotHud`: mode pills (show the mode from the state; a click
  only sends a `mode` request), Pause, progress text and bar, owner counts, checks, "Parts in play" for up to four
  selected components (Datasheet / Layout / Notes, "No datasheet" when there is none), Copy URL, Ask box.
- The four `scoring.hard_fail` checks appear in the list; three are "not evaluated" until copper is dumped.

## 12. Bridge dump and hand-edit detection (build step 2; run in Altium 26.11.1 on Nov 29)
**Altium side** (`copilot_hud.pas`, read-only): `BridgeDump` writes `route_session/board_dump.json` with components,
pads, copper (tracks, arcs, vias; fills, regions and polygon pours by bounding box) and Altium's ratsnest lines.
Three ways to run it: the **Dump board** button, **Auto: on** (every 10 s on the HUD timer; off by default until the
dump time is measured on the real board), or `RunBridgeDump` without the HUD. Format: header of `tools/route/bridge.py`.
Copper inside a footprint is marked `"c":1` and never counts for ownership.

**Python side** (`tools/route/bridge.py`, used by `copilot.py`):
- **Progress:** unrouted = number of ratsnest lines Altium reports; routed = 369 − unrouted.
- **Hand edits (rule 3 of section 1):** the free copper of every net is compared with `copper_snapshot.json` from the
  previous dump. A net whose copper changed becomes `LOCKED` in `owners.json` and the event goes to `log.jsonl`.
  No proposal can be accepted yet, so every change is a hand edit. On the first dump of a session, nets that
  already have copper are locked too. A net stays locked when its copper is deleted again; releasing is step 5.
  Positions are compared at 0.1 mil, and the pieces of a polygon pour are ignored (the polygon itself counts).
- **Checks that now run:** power track width (`POWER_*` and `SWITCHER` classes: fail below `width_min_at_pins`, or
  below `width` when the class has no pin minimum; necked-down tracks are counted), copper in zones (a class with
  `avoid_zones`; only CLOCK and GND in `crystal_zone`), tracks on the plane layers. `drc_violations` still needs
  Altium's own DRC.
- **Not evaluated yet:** "other signals cross the switcher zone only on Bottom, at right angles"; whether a
  necked-down power track really is at a pin.

**Run in Altium 26.11.1 (Nov 29, orchestrator running, board not saved):**

| Item | Result |
|---|---|
| Dump board: counts and ms in the message, `board_dump.json` valid JSON, `errors` empty | Pass: "0 tracks, 0 arcs, 0 vias, 0 areas, 369 unrouted, 1495 ms"; 69 kB; 162 components, 496 pads |
| Unrouted in the dump = 369 = Altium's count; HUD shows 0 / 369 | Pass |
| Power-width and zone checks show [ok] instead of "not evaluated" | Pass ("0 in 0 power tracks", "0 in 2 zones") |
| Dump time | 1495, 1335, 1345, 1404, 1400 ms. With Auto on, three dumps ran in 30 s and a click in between registered. Each dump blocks Altium for about 1.4 s; whether that is smooth enough while routing is for Bjorn to judge by hand |
| Hand edit: Bjorn drew one 10 mil track on `NetD2_A` (D2 to R6, Top Layer) | Pass: HUD "1 / 369", "locked 1, unassigned 97"; `owners.json` `NetD2_A` = LOCKED, reason "hand edit"; `log.jsonl` `hand_edit_lock` (was UNASSIGNED, added 1) |
| After Bjorn's undo | Pass: back to 0 / 369, `NetD2_A` still LOCKED; a second log entry (removed 1), `since` unchanged |
| `RunBridgeDump` without the HUD | Pass: summary box with the same counts, 1345 ms |

Calls now proven here: `eConnectionObject` as an iterator filter, a `MkSet` of four layers as the layer filter,
`Layer2String`, track ends `x1` / `y1` / `x2` / `y2` and `Width`. **Still unproven: the arc properties** (`XCenter`,
`YCenter`, `Radius`, `StartAngle`, `EndAngle`, `LineWidth`): the board has had no free arc yet, so the first routed
corner with an arc is the test. Fills, regions and polygon pours outside footprints have not been seen either.

Observations:
- The 16 vias in the dump all belong to footprints (`"c":1`); the message counts free vias only, hence "0 vias".
- Automatic dumps do not update the HUD message line: it kept showing "dump 1 … 1495 ms" while the file was at dump 4.
- The dump number restarts at 1 whenever the HUD is restarted. The Python side does not rely on it.
- The connections part of the dump runs last, and `route_session/bridge_log.txt` gets a line before and after it on
  the first dump, so a freeze there would show (rule 1 in section 10).

### 12a. Faster timer dumps and a visible last dump (Nov 29; run in Altium 26.11.1 the same day)
- A full dump took about 1.4 s. Components and pads only change when placement changes, so the timer now writes a
  **copper-only** dump (`"kind":"copper"`, empty `components` and `pads`). The Dump board button, the first dump of
  a HUD run and every 30th dump are **full**. `copilot.py` saves the pads of each full dump in
  `route_session/pads_cache.json` and uses them for the copper-only dumps.
- Each dump records `ms_pads` (time spent on components and pads) next to `ms`, so the next run shows whether the
  pads really were the slow part. Measured (below): they were, about 1.0 s of the 1.4 s.
- The status line ends with the last dump: `- dump 4 9:35:10 AM (1400 ms)`. This replaces the earlier note that
  automatic dumps were silent.
- Limit: a part moved while Auto is on is seen at the next full dump (press Dump board, or wait at most 30 dumps).

Run in Altium 26.11.1 (Nov 29, board in the 2D view, no copper on it, board not saved):

| Item | Result |
|---|---|
| Dump board (full) | `kind` "full", `ms` 1412, `ms_pads` 1005; 162 components, 496 pads, 369 connections, `errors` empty |
| Auto on for 40 s | Five dumps (2 to 6), 10 s apart, all `kind` "copper" with empty `components` and `pads`: `ms` 389, 406, 386, 389, 389; `ms_pads` 2 to 3 |
| HUD during copper-only dumps | Stays at "0 / 369 connections routed"; `pads_cache.json` exists (63 kB) |
| Status line | Pass: "… - dump 3 9:46:15 AM (406 ms)", then dump 4, 5, 6 as Auto ran |
| Dump 30 is full again | **Not tested** (would take five minutes of Auto) |

So a timer dump blocks Altium for about 0.4 s instead of 1.4 s. What remains is the copper and ratsnest read plus
writing the file; with tracks on the board this part will grow. Whether 0.4 s every 10 s is smooth enough while
routing is still for Bjorn to judge by hand.

## 13. Proposals and the ghost preview (build step 3; run in Altium 26.11.1 on Nov 29)
**This is the first step that writes to the board file.** It adds no copper: the only objects the HUD creates or
deletes are its own tracks on **Mechanical 15**, without a net, and only when a button is pressed.

- **Proposal file:** `route_session/proposals/P-001.json`, same keys and units as `board_dump.json` (format in the
  header of `tools/route/proposal.py`). Nothing produces real proposals yet; `python tools/route/proposal.py demo
  [NET]` writes a test one (a straight dogleg between two pads that **ignores obstacles**: for testing the
  preview only), and `... clear` deletes them.
- **Review (Python):** a proposal is `pending`, or `blocked` when it touches a `LOCKED` net (authority rule 1), names
  an unknown net, leaves Top/Bottom, is empty, or fails the width or zone check (rule 4). A pending proposal's nets
  show as `PROPOSED` ("pending" in the HUD's owner counts); this is display only and is not written to `owners.json`.
- **Ghost geometry (Python → `preview.hud`):** Top tracks are one solid line at their real width, Bottom tracks are
  dashed (40 mil on / 40 off), a via is an octagon at its pad diameter. Coordinates are written as whole numbers in
  Altium's internal units, so the HUD needs no decimal parsing.
- **HUD:** a proposal card, **Show ghost** and **Clear ghost**. Every track drawn is listed (by exact coordinates) in
  `route_session/preview_drawn.txt`; Clear ghost removes exactly the listed tracks, so anything else on Mechanical 15
  is left alone. Show ghost first clears the previous ghost. Each draw or clear is one undo step. `RunGhostClear`
  clears without the HUD.
- **Consequences to know:** the board tab shows as modified after a draw; **clear the ghost before saving the board**
  (a saved ghost is harmless electrically but would sit in the file). The bridge dump reads copper layers only, so a
  ghost never counts as copper and never locks a net. Mechanical 15 must be visible in the View Configuration to see it.
- **Proven in this Altium (Nov 29):** creating a track on the board on a layer given as a number, `ParseInt`
  (digits via `Pos`, no `StrToInt`), removing tracks collected through a board iterator with a one-layer filter.
  **Did not work:** the layer search `Layer2String(1..120) = 'Mechanical 15'` (see below).
- **Not built yet:** Accept / Reject / Retry (steps 4 and 5), ghosts for arcs.

**Run in Altium 26.11.1 (Nov 29, orchestrator running, board not saved):**

| Item | Result |
|---|---|
| HUD taller, card "P-001 CAN_INT Top 18.4 mm 0 vias (demo)", owners "pending 1" | Pass |
| Show ghost | **Failed as written:** `layer "Mechanical 15" not found: nothing drawn` (nothing drawn, no freeze). After the fix below: "ghost of P-001: 2 lines on Mechanical 15 ("Top Courtyard")". Bjorn confirmed on the board: from U6 pin 12 up and diagonally to GP20 / CAN_INT |
| `preview_drawn.txt` lists 2 keys; Dump board has 0 tracks; no net LOCKED | Pass (full dump, 369 unrouted, 1392 ms; no `owners.json` written) |
| Show ghost again | Pass: "(replaced 2 old ones)", still 2 keys |
| Clear ghost | Pass: "2 lines removed"; the footprint courtyard outlines on the same layer stayed. Free tracks on the layer were not counted |
| Ctrl+Z after a draw (pressed by Bjorn) | Pass: the ghost goes in one step. `preview_drawn.txt` then still lists it; harmless, the next clear finds nothing to remove |
| `demo +5V_TGT`, Show ghost | Pass: one track U5 pin 8 to pin 1, 1.4 mm long, 39.37 mil (1.0 mm) wide; seen as a wide band across the pads |
| `RunGhostClear` without the HUD; `proposal.py clear` | Pass: "Ghost cleared: 1 lines removed from Mechanical 15."; card "none", "pending 0" |

- **Fix made during the run (`FindGhostLayer`):** on this board the mechanical layers carry their own names, so
  `Layer2String` never returns "Mechanical 15". The layer is now taken by number with calls `place_v1.pas` already
  runs here: `LayerUtils.MechanicalLayer(15)`, `Board.LayerStack_V7.LayerObject_V7[]`, `.MechanicalLayerEnabled`,
  `.Name`. The HUD never enables a layer: if Mechanical 15 is off, nothing is drawn and the message says why. The
  message now shows the layer's name.
- **To decide (Bjorn): Mechanical 15 is this board's "Top Courtyard" layer.** The ghost sits among the footprint
  courtyards. They are safe (Clear ghost removes only its own listed tracks, never anything inside a footprint), but
  the ghost has the courtyard colour and would end up in any output that includes that layer if it were saved.
  A mechanical layer with nothing on it would be cleaner.
- The long draw message is cut off at the right edge of the HUD ("- clear it befor…").
- Not tested: a Bottom-layer (dashed) ghost, a via octagon, and a blocked proposal shown in the HUD.

### 13a. Decision: the ghost gets its own layer, found by name (Nov 29; run in Altium 26.11.1 the same day)
Mechanical 15 turned out to be this board's "Top Courtyard". Bjorn chose a dedicated layer instead. This replaces
"Mechanical 15" everywhere in section 13.
- **Setup, once, by hand:** in View Configuration add an unused mechanical layer, name it `ROUTE_PROPOSAL`, enable
  it and give it a bright colour. Do not pair it with another layer.
- **HUD:** `FindGhostLayer` looks through mechanical layers 1 to 32 for the one named `ROUTE_PROPOSAL` (upper/lower
  case ignored) and draws only there. Without such a layer, or when it is not enabled, nothing is drawn and the
  message says which of the two it is. The HUD never creates, renames or enables a layer.
- The draw message is shorter (`P-001: 2 ghost lines on ROUTE_PROPOSAL, mechanical N`): the old one was cut off.
- **To confirm in Altium:** the lookup by name, a draw and a clear on the new layer, the two refusal messages, and
  that the courtyard layer is no longer touched. Still untested from section 13: a Bottom (dashed) ghost, a via
  octagon, a blocked proposal in the HUD.

**Run in Altium 26.11.1 (Nov 29, board not saved).** Bjorn added the layer by hand: `ROUTE_PROPOSAL` = mechanical 21, cyan.

| Item | Result |
|---|---|
| HUD starts | **Failed as pushed:** Altium error "Error in declaration block". Four lines of the old `FindGhostLayer` body were left after the new function's `End;`. Removed; loads |
| Show ghost before the layer exists | Pass: "nothing drawn: no mechanical layer is named ROUTE_PROPOSAL (View Configuration)"; nothing registered |
| Show ghost with the layer | Pass: "P-001: 2 ghost lines on ROUTE_PROPOSAL, mechanical 21"; fits the HUD; cyan line from U6 pin 12 |
| Top Courtyard (mechanical 15) gained no free tracks | Pass. A probe with the ghost on the board listed every free track: 4 on Top Overlay, 2 on "Mechanical Layer 21", none on layer 71 |
| Show ghost twice, Clear ghost | **Failed as pushed:** the second Show did not replace the first and Clear removed 0. Pass after the fix below: "…, replaced 2", then "ghost cleared: 2 lines removed" |
| Bottom-layer proposal (hand-written) | Pass: card "P-001 CAN_INT Bottom 18.4 mm 0 vias (hand test)", 10 ghost lines, visibly dashed |
| Proposal with a via (hand-written) | Pass by count: "Bottom+Top … 1 vias", 14 lines (1 solid + 5 dashes + 8 for the octagon). The 23.6 mil octagon was too small to judge by eye at the zoom used |
| Blocked proposal (0.2 mm track on `+12V_TGT`) | Pass: card "… BLOCKED: power_class_width_violations: 1 of 1 power tracks too narrow (+12V_TGT 0.20 < 0.50 mm)" on two lines; owners "pending 0" |
| End state | Clear ghost removed 14; `proposal.py clear`; card "none" |

- **Fix: the iterator's layer filter cannot see mechanical layers above 16.** Their layer numbers are large
  (mechanical 15 = 71, 16 = 72, 17 = 67108881, 21 = 67108885) and do not fit a classic layer set. With
  `AddFilter_LayerSet(MkSet(layer))` and also with `AddFilter_LayerSet(AllLayers)` the board iterator returned no
  track on mechanical 21. With **no layer filter** it returns every track (1745 here) and `O.Layer` gives the real
  number, so `GhostClear` now compares `O.Layer = GGhostLayer` itself. `Layer2String` of that number gives
  "Mechanical Layer 21", not the layer's own name.
- **The same limit applies to anything else that iterates with `AllLayers`:** it silently skips mechanical layers
  17 and up. The bridge dump only reads copper layers, so it is not affected.
- A blocked proposal can still be drawn with Show ghost (`preview.hud` keeps its segments). Left as it is.
- **The layer lives in the board file, and it is saved there** (commit `a44962a`, Nov 29): `ROUTE_PROPOSAL` =
  mechanical 21, cyan, enabled, not paired. Before that save the ghost was cleared and a full dump showed 0 tracks,
  0 arcs, 0 free vias and 369 unrouted, so the save added the layer and nothing else. A fresh clone has the layer;
  no manual setup is needed. The Altium 365 server copy does not have it until Bjorn does Save to Server.
- The session could not add the layer itself: the right-click menu of the View Configuration panel does not appear in
  its screen captures.
- **Decision (Bjorn, Nov 29): a blocked proposal may still be drawn with Show ghost.** Drawing is not accepting, and
  seeing where a blocked route runs is how its block is judged. The card shows BLOCKED and the reason. Accept
  (step 4) must refuse a blocked proposal.

## 14. Accept: a proposal becomes real copper (build step 4; code written Nov 29, NOT yet run in Altium)
**This is the step that puts copper on the board.** Bjorn's earlier "do not route yet" was lifted for it on Nov 29.

- **HUD buttons:** **Accept**, **Accept and lock**, **Reject** under the proposal card.
- **What Accept does (Altium):** reads `route_session/apply.hud`, creates exactly the tracks and vias listed there
  with their nets, clears the ghost, appends `{"cmd":"accept","proposal":"P-001","lock":false}` and triggers a dump.
  It moves and deletes nothing that was on the board before. It is all or nothing: on any error the objects
  created so far are removed again. One Ctrl+Z takes the accepted copper off.
- **Who decides whether Accept is possible (Python):** `apply.hud` carries copper lines only for a `pending`
  proposal. For a blocked one it carries `status=blocked` and no copper, so the HUD has nothing it could apply
  (authority rules 1 and 4). The ghost of a blocked proposal can still be drawn.
- **New hard check, clearance (`HF-CLEAR`):** proposed tracks and vias must keep `fab.clearance_preferred` (0.15 mm)
  from every pad and all existing copper of another net on the same layer; pads without a net count too. Pads are
  taken by their bounding box (slightly strict for rotated or round pads). Not checked: component bodies, the
  board edge, pours, other proposals. Altium's own DRC stays the final word.
- **Accepted copper is not a hand edit:** the accept command stores the proposal's copper in `accepted.json`. When
  the next dump shows exactly that copper as new, the net is logged `accepted_copper` and keeps its owner state
  (or becomes `LOCKED` with "Accept and lock"). Extra or moved copper on the net is still a hand edit and locks it.
  Taking exactly the accepted copper off again (undo) is logged `accepted_copper_removed` and does not lock.
- **Reject:** clears the ghost and files the proposal under `proposals/rejected/`; accepted ones go to `accepted/`.
- **Manual mode for now:** proposals come only from `python tools/route/proposal.py demo NET`, a straight dogleg.
  With the clearance check a demo line that runs over a pad is blocked; 30 nets have a demo line that passes.
  A real proposal source (Freerouting, `ROUTING_PLAN.md`) is the next piece.
- **To confirm in Altium (new calls):** assigning `Tr.Net`, creating a via (`eViaObject` factory, `LowLayer`,
  `HighLayer`), `Board.AnalyzeNet`; whether the ratsnest (and so the routed count) follows the new copper; whether
  the track ends connect to the pads without an open; Altium's DRC on the accepted net.

### 14a. First run in Altium 26.11.1 (Nov 29, commit 5c3bb8d; board not saved) and the fixes that followed
| Check | Result |
|---|---|
| HUD with Accept / Accept and lock / Reject | Pass |
| Accept the NetD1_A demo | Pass: "ACCEPTED P-001: 2 tracks, 0 vias are copper now"; Top, 7.87 mil, R3-1 to D1-A; `Board.AnalyzeNet` exists |
| Ratsnest follows | Pass: dump 368 connections, HUD 1 / 369 |
| Ownership and log | Pass: not locked; `accept` then `accepted_copper`; file moved to `proposals/accepted/` |
| Altium DRC on the accepted net | 0 clearance, 0 short, net no longer un-routed. 2 × Width Constraint: 7.87 mil against the board rule Min = Max = 10 mil (see below) |
| Undo | **Needed two Ctrl+Z** (first brought the ghost back, second removed the copper); then 0 tracks, 369, `accepted_copper_removed`, not locked |
| Accept and lock, Reject, blocked proposal, via | **Not tested yet** |

Proven by this run: assigning `Tr.Net` to a scripted track, `Board.AnalyzeNet`, scripted track ends connect to pads.

Fixes made after it (run in Altium the same day, table below):
- **One Ctrl+Z for an Accept:** the ghost is now cleared *before* the copper is created, as its own undo step, so
  the copper is the last step and one Ctrl+Z removes exactly it.
- **Clear ghost empties the layer:** after the undo the ghost lines were back and Clear ghost removed 0 of them, even
  with their keys listed again; the cause was not found. `ROUTE_PROPOSAL` is the copilot's own layer, so Clear now
  removes every free track on it and no longer depends on `preview_drawn.txt` (kept as a record only). If Clear
  still reports 0 while lines are visible, the board iterator is not returning undo-restored tracks: probe that.

**Width rule (to do by hand in Altium before real routing):** the board's routing width rule is Min = Max = 10 mil
for all nets, a leftover default. It flags every 0.2 mm signal track and would flag every 1.0 mm power track too,
so it has to change whatever signal width is chosen. Set Design » Rules » Routing » Width to Min 0.15 mm,
Preferred 0.2 mm, Max 2.0 mm; per-class rules (POWER_BENCH 1.0 mm and so on) come with the rules step of
`ROUTING_PLAN.md`. `routing_constraints.yaml` stays the source of the widths.

**Second run in Altium 26.11.1 (Nov 29, commit 36eceb9; board not saved):**

| Check | Result |
|---|---|
| Leftover ghost from the first run | Already gone (undone by hand) before the run: Clear ghost "0 lines removed", dump 0 tracks / 369. Covered by the next-but-one row instead |
| Accept NetD1_A, then **one** Ctrl+Z (Bjorn) | Pass: copper gone, no ghost back. Dump 0 tracks, 369, `accepted_copper_removed`, not locked. The dump after an Accept is copper-only: 408 ms |
| Show ghost, Clear ghost, undo (ghost returns), Clear ghost | Pass: "ghost cleared: 2 lines removed from ROUTE_PROPOSAL" on the undo-restored lines |
| Accept and lock (NetD2_A demo, 1 track) | Pass: `owners.json` LOCKED, reason "accepted and locked"; log `accept_lock` then `accepted_copper` (locked true) |
| Undo of that locked accept | Copper gone, 0 / 369. The net **stays LOCKED and the reason changes to "hand edit"** (log `hand_edit_lock`, removed 1), not `accepted_copper_removed`. Probably right for a locked net, but note the difference |
| Reject (CAN_INT demo) | Pass: "rejected P-001", ghost cleared, file in `proposals/rejected/`, no copper, owners unchanged |
| Blocked (CAN_INT track across U6-13 and U6-14) | Pass: card "BLOCKED: clearance < 0.15 mm in 2 places (CAN_INT to U6-13 (CAN_SPI_SCK) 0.00 mm; CAN_INT to U6-14 (CAN_SPI_MOSI) 0.00 mm)"; Accept: "NOT accepted: the proposal is BLOCKED (see the card)"; dump 0 tracks |
| Via (NetD3_A, D3-A to R7-1, via in the gap) | Pass: 2 tracks + 1 via, net NetD3_A, 23.62 / 11.81 mil; Altium labels the via "1:4" (Top to Bottom); 1 / 369. One undo removes all three; `accepted_copper_removed` |
| End state | Full dump: 0 tracks, 0 free vias, 369 unrouted; ghost and proposals cleared |

Proven by this run: the `eViaObject` factory with `LowLayer` / `HighLayer` and `Vi.Net`; undo-restored tracks are
returned by the board iterator.

- **Fix made during the run:** HUD-local messages ("ghost cleared…", "NOT accepted…") vanished within a second.
  `state.hud` now carries several `message=` lines and the hold was counted down once per line. It is counted once
  per tick now, and the last message line is shown.
- **L2 / L3 (see 14b):** the Layer Stack Manager lists 4 copper layers: Top Layer, **Layer 1**, **Layer 2**, Bottom
  Layer, each 1 oz copper foil. Layer 1 and Layer 2 are **signal layers, not internal planes** (View Configuration
  lists all four under "Signal And Plane Layers" as Signal). So the GND intent exists only in
  `routing_constraints.yaml`; a DSN export would offer both as routable.
- The undo of the Accept-and-lock and of the via Accept was done by the session with Edit » Undo (its own accepts);
  the single Ctrl+Z on the NetD1_A accept was pressed by Bjorn.
- `owners.json` still holds NetD2_A as LOCKED from this test: delete it before real routing.

### 14b. Reference: DeepPCB on Altium's OnTrack podcast (two posts by its head, Alain-Sam Cohen, seen Nov 29)
Useful as a cross-check of this design, not as a dependency.
- Their router is reinforcement-learning based, with a natural-language layer ("Cooper") on top that reads the board
  and gets the design intent into the file before anything is routed. That is the same split as here: rules and
  intent first (`routing_constraints.yaml`, later the Ask / Add-rule box), router second.
- Their stated cause of "autorouters don't work": **ground and power layers typed as signal layers**, so the router
  puts traces where a pour was meant. Questions users kept asking: where is my differential pair, why is this layer
  not a power layer, where are my decoupling rules, why is this track this width. A router does not invent intent
  that was never written down.
- **Check for this board before any autorouting:** the layer tabs show L2 and L3 as "Layer 1" and "Layer 2", which
  reads like signal layers, not internal planes. `routing_constraints.yaml` marks them non-routable and the plane
  check fails on any track there, but the DSN export must say the same (or the layers get GND pours / become
  planes) before Freerouting sees the board.
- **Undo of an "Accept and lock" (answer to the question from the second run):** the net stays `LOCKED`; that is
  intended, because locking was the engineer's explicit choice and a locked net only changes by a release (step 5).
  The log used to call it a `hand_edit_lock` with reason "hand edit"; it is now `accepted_copper_removed` and the
  owner record keeps its reason "accepted and locked".


## 15. Board made ready for routing: width rules and ground planes (Nov 29, done in Altium, board saved)
Both changes are in `hardware/DebugBoard.PcbDoc`. No copper, part or text was touched.

**Width rules** (`tools/altium/board_setup.pas`: `RunRulesProbe` read-only, `RunWidthRule`; in `RouterCopilot.PrjScr`):

| Rule | Scope | Before | After |
|---|---|---|---|
| Width | All | 10 / 10 / 10 mil (min / preferred / max) | 0.15 / 0.20 / 2.00 mm (5.91 / 7.87 / 78.74 mil) |
| 1A Routing | `+3.3V RPI`, `+VBUS`, `+VBUS_O` (only `+VBUS` exists on V1) | 10 / 10 / 10 mil | same range as above |
| 2A Routing | six V0 net names, none on V1 | 21 / 25 / 25 mil | unchanged: it applies to nothing |

Read back from the board after the change. Altium's rules now only bound the width; the width **per net class** stays
in `routing_constraints.yaml` and is checked by the copilot (power width check). Per-class Altium rules are still to do.

**Ground planes:** in the Layer Stack Manager the Type of **Layer 1** and **Layer 2** was changed from Signal to
**Plane** (stack symmetry changed both together; pullback 20 mil), saved to the PCB, and each plane was given the
net **GND** (double-click on the plane, "Connect to Net"). View Configuration lists them as Plane. Thickness and
dielectric values were kept (1 oz foil on all four layers, 2.8 mil prepreg, 59 mil core).
- Effect: Altium's unrouted count went from **369 to 353**; 119 of the remaining connections are GND. The 16 that
  closed are GND pads with a hole (headers, jacks, the Pico). Every SMD GND pad still needs a via to the plane.
- The HUD first showed "15 / 368" instead of 16 / 369. **Cause found and fixed the same day:** the dump took each
  pad's `BoundingRectangle`, and for a through-hole pad on a plane net Altium adds the plane relief to it (about
  10 mil per side). Header pins P3-5 and P3-6 then overlapped and were counted as already joined. The dump now builds
  the pad box from the pad's own copper (`x`, `y`, `TopXSize`, `TopYSize`, `Rotation`). Rerun: total 369, routed 16,
  unrouted 353.
- **Side finding: pad boxes were 10 mil too big per side all along.** Compared with the new copper-size boxes, 343 of
  467 pads in the old data were larger by up to 10 mil on each side (for example eFuse pin 1: 43.6 mil wide in the
  old box, 23.6 mil of real copper). So the clearance check (`HF-CLEAR`) has been stricter than intended by about
  0.25 mm, which is why so few demo lines passed. With live dumps it now measures to the real copper. The file
  `tools/altium/pcb_dump.txt` (from `DumpV1`, used when there is no live dump and by the tests) still has the large boxes.
- A router can no longer place tracks on the inner layers, which is what `routing_constraints.yaml` already said.

Learned on the way:
- Proven calls: `eRule_MaxMinWidth`, `O.Name`, `O.Scope1Expression`, `MinWidth` / `MaxWidth` / `FavoredWidth[layer]`,
  `O.BeginModify` / `EndModify` on a rule.
- **No other script can run while the HUD is open** ("Another script executing now"): close the HUD first.
- Altium reloads the script project when a file is added to the `.PrjScr`, which closes the HUD.
- The Type column of the Layer Stack Manager is an ordinary drop-down and works through computer use; the
  right-click menu of the View Configuration panel does not.

## 16. A real proposal source: Freerouting (first round trip, Nov 29)
The demo dogleg is no longer the only source of proposals. Chain, all run on this PC:

1. **Altium:** File » Export » Specctra Design → `route_session/DebugBoard.dsn` (Setup Specctra Router: defaults plus
   "Protect Pre-Routes"). The export also writes `DebugBoard.cctpref` beside the board; move it to `route_session/`.
2. **Freerouting 2.6.0 command-line build** (`freerouting-cli-2.6.0-windows-x64.zip` from the project's GitHub
   releases, SHA-256 checked against its checksum file; self-contained, **no Java needed**). It is not in the
   repository: unpacked to `../route_tools/freerouting-cli-2.6.0/` beside the repo. `python tools/route/ses.py run`.
3. **`tools/route/ses.py`** reads the `.ses` result: `list` shows every routed net, `take NET …` writes one proposal
   per net into `route_session/proposals/`. From there everything is as before: the copilot reviews it, the HUD
   shows the ghost, Accept makes copper.

| Check | Result |
|---|---|
| DSN export after the plane change | Layers: TopLayer signal, **InternalPlane1 / InternalPlane2 type power on GND**, BottomLayer signal. Rule: width 7.874 mil, clearance 5 mil. 114 nets. The footprint vias are exported as `protect` |
| Freerouting, 3 passes, class GND ignored | 72 s: fanout 4 s, routing 16 s, optimiser 56 s. **0 unrouted, 0 violations**, 208 vias, 3.88 m of track. 98 nets in the result |
| Coordinates | The `.ses` is in absolute Altium units (10000 per mil); minus the board origin they land on the pads: the CAN_INT proposal starts at U1-GP20 |
| Copilot review of Freerouting's nets | CAN_INT, UART_TX, CAN_SPI_SCK: **pending**. NetD1_K: BLOCKED, 0.13 mm to U4-1 (the DSN allows 5 mil = 0.127 mm, the copilot wants 0.15). +5V_TGT: BLOCKED, 34 of 34 tracks 0.20 mm instead of ≥ 0.50, and copper in a zone. GND: BLOCKED (clearance) |
| Ghost in Altium | CAN_INT: "P-001: 23 ghost lines on ROUTE_PROPOSAL, mechanical 21" (2 Top pieces, dashed Bottom pieces, 2 via octagons) |

What this shows: the round trip works, and the copilot's checks catch exactly what the exported rules lack.
**Not done, in the order it matters:**
- The DSN carries one width and one clearance for everything. Before Freerouting's power routes are usable, the net
  classes of `routing_constraints.yaml` must reach it (class widths, 0.15 mm clearance, the fab via 0.6 / 0.3 mm):
  patch the `.dsn` in Python (`dsn_check.py` in `ROUTING_PLAN.md`) or set Altium net classes and rules and re-export.
- Freerouting routed **every** net, including the ones the plan says to hand-route (switcher, crystal, CAN pair) and
  GND on the signal layers (it fanned out 381 SMD pins with 230 vias). Releasing only chosen nets or classes
  (`release` command, build step 5) and passing the rest as fixed is not built.
- Altium reports "Duplicate Pins": U14 to U17 each have two pads named 1 (pin 1 and the thermal pad). Freerouting
  accepted the file; Specctra proper would not. Renaming the thermal pad (for example to 9) fixes it at the source.
- Via hole: the `.ses` gives only the via pad (20.48 mil); proposals use the hole of the board's via style (9.84 mil).
- No Accept of a Freerouting proposal has been run yet.

## 17. Researched widths everywhere: into the router, onto the card, into the copper (Nov 29)
The widths per kind of net come from `ROUTING_RESEARCH.md` and live in `routing_constraints.yaml → net_classes`.
They now take effect at three places, so no route can reach the board at a width nobody chose.

| Class | Nets | Width | Routed by |
|---|---|---|---|
| GND | 1 | planes, no tracks | nobody (vias to L2 / L3) |
| SWITCHER | 2 | 0.80 mm | hand |
| CLOCK | 2 | 0.20 mm | hand |
| POWER_BENCH | 12 | 1.00 mm (0.50 mm allowed at fine pins) | hand |
| POWER_USB | 3 | 0.60 mm | hand |
| ANALOG_SENSE | 28 | 0.25 mm | hand |
| CAN_DIFF | 2 | 0.25 mm, gap 0.20 mm | hand |
| POWER_LOGIC | 3 | 0.30 mm | Freerouting |
| MONITOR | 7 | 0.20 mm | Freerouting |
| DEBUG | 12 | 0.20 mm | Freerouting |
| SIGNAL | 26 | 0.20 mm | Freerouting |

1. **Into the router (`ses.patch_dsn`, used by `ses.py run`):** the exported `.dsn` gets one Specctra `(class …)` per
   net class with its width, the board clearance goes from 5 mil to 0.15 mm (5.9055 mil), and the classes in
   `freerouting.ignore_net_classes` are passed to Freerouting as "leave alone". The original export is not changed;
   the patched copy is `route_session/fr/in.dsn`.
2. **Onto every proposal (`proposal.apply_class_widths`, called by the orchestrator before any check):** a track
   narrower than its class allows is widened to the class width; a neck-down between `width_min_at_pins` and the full
   width is kept; a wider track is kept. The clearance check then runs on the widened copper, so a widening that no
   longer fits shows as BLOCKED instead of slipping through. `apply.hud` (what Accept creates) and `accepted.json`
   carry the same widths.
3. **Onto the card:** the HUD shows class and width of the proposal's nets, for example
   `P-001 CAN_INT Top 25.0 mm 0 vias (freerouting) [SIGNAL 0.20 mm]`, and `[POWER_BENCH 1.00 mm, widened from 0.20]`
   when the source drew it too narrow.

**Run Nov 29** (`python tools/route/ses.py run 20`, 36 s):
- All 48 nets of the four routed classes are complete; the seven hand-routed classes were left alone (the result only
  echoes their existing footprint vias). Drawn widths: POWER_LOGIC 0.30 mm, the rest 0.20 mm.
- Copilot review of those 48: **41 pending, 7 blocked.** Clearance: CAN_RX and DIS_5V cross the GND jack TP5,
  CAN_S crosses the thermal pad of U17, DIS_12V touches U6-17, MCU_RESET touches P4-2 (the `.dsn` pad shapes of these
  parts are evidently smaller than the real copper; to check). Zones: DIS_5VRF runs through the crystal zone and
  ST_3V3 through the switcher zone, which Freerouting was not told about.
- In Altium: card "P-001 CAN_INT Top 25.0 mm 0 vias (freerouting) [SIGNAL 0.20 mm]", ghost drawn from the new result.

**Not done:** keep-out zones and the fab via (0.6 / 0.3 mm) into the `.dsn`; Altium design rules per net class (the
Altium rules still only bound the width, section 15); neck-down is accepted anywhere, not only at pins; no Accept of
a Freerouting route yet.

## 18. Smarter proposals, suggestions for hand-routed nets, and routing guidance in the HUD (Nov 29)

**Keep-out zones reach the router.** `freerouting.keepout_zones` in `routing_constraints.yaml` (switcher zone,
crystal zone) is written into the patched `.dsn` as Specctra keepouts on Top and Bottom. Rerun: no auto route crosses
either zone any more (before: DIS_5VRF through the crystal zone, ST_3V3 through the switcher zone).

**Round pads are measured as round.** The dump now carries each pad's shape (`"sh"`, the number of `Pd.TopShape`;
1 = Round, 2 = Rectangular, 9 = Rounded Rectangle on this board: 38 / 227 / 231 pads). The clearance check treats a
round pad as a circle, or as an oval when its two sizes differ; other shapes stay boxes. The earlier refusals against
the GND jack TP5 and the header pins were corners of boxes around round pads, not real conflicts.
Result for the 48 auto-routed nets: **47 pending, 1 blocked** (DIS_5V, 0.05 mm from a footprint via of +5V_TGT; real).

**Suggestions for the hand-routed classes (the option Bjorn asked for).** `python tools/route/ses.py suggest`
runs Freerouting a second time with only GND left alone and without the keepouts, into `fr/suggest.ses` (3 min 15 s).
`ses.py take NET` finds a hand-routed net there. Such a proposal can be shown and accepted like any other, but the
card says what it is:
`P-001 CAN_H Bottom+Top 23.5 mm 1 vias (freerouting) [CAN_DIFF 0.25 mm, HAND-ROUTE class: suggestion only]`.
First look at the suggestions: CAN_H, CAN_OSC_1, NetC21_2 (switch node), ILM_LIM_3V3 and +VBUS come out pending;
+5V_TGT is BLOCKED (drawn 0.40 mm, widened to 1.00 mm, then too close in 10 places and through the crystal zone).
**Pending does not mean good here:** the copilot checks width, spacing and zones only. It does not check that the
crystal nets have no vias (the suggestion has two), that the CAN pair runs coupled, or the length limits. Use these
as a starting point for the hand route, not as the route.

**Routing guidance per part (`tools/route/guide.py`).** Selecting one part shows at once, without a click:
- its schematic sheet, with a button **Schematic: Sheet N** that opens the sheet's picture
  (`screenshots/V1_sheetN_*.png`; the sheet comes from the `.SchDoc` files, 161 of 161 parts found),
- each of its nets by kind, in capitals, with width, hand- or auto-routed, the recommendation and its source section
  in `ROUTING_RESEARCH.md`. Example for U6: `CRYSTAL CAN_OSC_2, CAN_OSC_1: 0.20 mm, hand-routed. hand-route on the
  outer layer, no vias, under 12 mm, GND guard, nothing routed under Y1 (RES 4.4)`,
- special roles: **DECOUPLING CAPACITOR** (a capacitor between a supply net and GND), **DIFFERENTIAL PAIR**,
  **CRYSTAL**, **SWITCH NODE / BOOT**, **SENSE / THRESHOLD**, **BENCH POWER**, **GROUND**,
- then the datasheet notes as before.
The form is 110 px taller for this. Run in Altium: U6 shows the button and the six guidance lines; the button
opened the sheet picture in the default viewer.

**Not done:** checks for "no vias", coupled length of the pair and maximum length; a decoupling capacitor is found by
its nets (supply and GND), not matched to the pin it serves; the Schematic button opens the whole sheet, not the
part's position on it; the sheet pictures are as old as the last Smart PDF export; pad shape 9 (rounded rectangle)
is still measured as a box.

## 19. Class rules as a hard check, and where the copilot stands (Nov 29)

**New hard check `HF-CLASS`** (`bridge.class_rule_check`, part of every proposal review), from keys of the net class:

| Key | Meaning | Set for |
|---|---|---|
| `max_vias` | at most this many vias on the net | CLOCK: 0 (new key) |
| `max_length_mm` | total track length of the net | CLOCK 12, ANALOG_SENSE 8 |
| `diff_pair` + `gap` + `max_uncoupled_mm` | both nets in ONE proposal; each may run without its partner within width + 1.5 × gap on the same layer for at most this length | CAN_DIFF: gap 0.20, 3 mm |

`ses.py take CAN_H` now brings CAN_L into the same proposal. Result on Freerouting's suggestions:
- CAN_H + CAN_L: **BLOCKED**, 11.5 mm and 12.9 mm not beside each other (limit 3 mm). Freerouting routes them as
  two separate nets.
- CAN_OSC_1 / CAN_OSC_2: **BLOCKED**, 2 vias each (0 allowed) and 12.2 / 14.2 mm (limit 12).
- ILM_LIM_3V3 (6.0 mm), ILM_LIM_12V (5.1 mm): pending. The 48 auto nets: still 47 pending, 1 blocked.
So the suggestions for the crystal and the CAN pair are not acceptable as they come, which is what the research
said: those are hand routes.

**Where the copilot stands against the build order (section 8):**

| Step | State |
|---|---|
| 1 Read-only HUD | Done, run in Altium |
| 2 Bridge dump, hand-edit lock | Done, run in Altium |
| 3 Ghost preview | Done, run in Altium |
| 4 Accept one proposal as copper | Done with demo proposals; **no Freerouting route accepted yet** |
| 5 Release / lock / retry commands; Assist; Auto | Done Nov 29-30 (sections 21, 23); retry with a hint not built |
| 6 Ask / add-rule through Claude | **Dropped** Nov 30 (Bjorn): Ask box removed from the HUD, see section 24 |
| 7 Parts strip, datasheets, guidance | Done; layout page verified for 1 of 19 part types |
| Proposal source | Freerouting round trip works for the 48 auto nets; nets are routed one result at a time and **not re-routed around copper accepted since**, so later accepts can collide (the clearance check catches it, the fix is a rerun with the accepted copper exported as fixed) |

**Where the board stands:** 0 of 369 connections routed by track; 16 made by the planes. Left: 119 GND connections
(a via per SMD ground pad; no tool for it yet), the hand routes (bench power, switcher, crystal, CAN pair, sense:
about 49 nets), 48 auto nets ready as proposals, then Altium DRC, teardrops and the open pre-order items.

## 20. Ground vias for surface-mount GND pads (`tools/route/gndvias.py`, Nov 29)
With L2 / L3 as GND planes every SMD ground pad needs its own via. The tool plans them from the last board dump and
writes them as ordinary proposals in batches of 25 pads, so they pass the same review, ghost and Accept as a route.

Rule applied (class GND; `ROUTING_RESEARCH` 5.2, 5.3): one via within 0.5 mm of the pad.
- **Ordinary pad:** one via beside the pad, joined by a 0.30 mm track on the pad's layer. Positions are tried pointing
  away from the part first, then round in 22.5 degree steps, at 0.05 / 0.25 / 0.50 mm from the pad edge. The power via
  (0.8 / 0.4 mm) is tried first, then the default via (0.6 / 0.3 mm).
- **Thermal pad** (both sides at least 2 mm): vias inside the pad on a 1.3 mm grid, 0.60 / 0.33 mm.
- **A pad that already carries a GND via of its footprint** is left alone.
- A position is used only if via and track keep 0.15 mm to every other net's pad, footprint via and copper on **both
  sides** (a via goes through the board), 0.10 mm to other GND pads, 0.20 mm to vias already planned, and 0.40 mm to
  the board edge. A pad with no free position is reported, never forced.

**Plan for this board** (3 s): 119 pads get **141 vias** in 5 proposals: 107 with the 0.8 mm via, 4 with the 0.6 mm
via, 8 thermal-size pads. Skipped: U7-2 and U8-2
(footprint via already there). No pad was left without a position. All five proposals review as **pending**.
In Altium: "P-001: 225 ghost lines on ROUTE_PROPOSAL" for the first batch (25 vias as octagons and 25 short tracks).
**Nothing accepted yet.**

**Not checked by the planner:** component bodies on the other side (a via may end up under a part on the far side:
electrically fine, look before accepting), silkscreen and the bottom artwork (a via punches a hole in it), the
rounded board corners, "two vias for power capacitors" (one is planned), and TI's six-via pattern on the larger
copper area under the eFuse (four fit in the pad itself). Positions are not optimised for the return path of a
particular signal: they are the nearest free spot.

## 21. Batch accept (part of build step 5; built and run in Altium 26.11.1 on Nov 29)
One click (plus a confirming click) accepts every proposal that is safe to accept together, as **one undo step**.

**What is in a batch (`proposal.select_batch`):** every proposal that is `pending` and whose nets are all in an
auto-routed class (`POWER_LOGIC`, `MONITOR`, `DEBUG`, `SIGNAL`) or `GND` (the ground-via proposals). Never: a blocked
or unreadable proposal, a `LOCKED` net (blocked already), a hand-routed class (the "suggestion only" proposals).

**Checked as a whole:** until now each proposal was only checked against the board. For a batch each proposal is
also checked against the copper of the ones already taken, in id order: `fab.clearance_preferred` (0.15 mm) between
different nets on a shared layer, and 0.20 mm copper to copper between two vias of the same net (same-net tracks
may touch). A proposal that conflicts is left out and named: `left out: P-006 conflicts with P-001 (0.00 mm)`.

**Files:** `state.hud` gets `batch_text` and `batch_count`; `route_session/apply_batch.hud` has `ids=`, `count=`, then
per proposal a `prop=P-xxx` line followed by its `trk=` / `via=` lines (format of `apply.hud`). Empty batch: no copper lines.

**HUD:** button **Accept batch (N)** and a batch line. First click arms it for 5 s ("Confirm N? (4 s)"), a second
click within that time applies; no dialog call is used. `BatchApply` clears the ghost first (its own undo step),
then creates everything inside one `PreProcess` / `PostProcess`; on any error it removes what it created.
It then appends one command `{"cmd":"accept_batch","proposals":[...],"lock":false,"ms":..,"tracks":..,"vias":..}` and dumps.
Deviation from the plan: nets are looked up once per run of equal net names (`FindNet`), not through a name
cache; proposals group their lines by net, so the 141 ground vias need one lookup. Each net found is analysed once.

**Python on `accept_batch`:** each proposal is recorded as accepted copper (`accepted.json`), filed under
`proposals/accepted/`, and logged (one `accept` line per proposal with the batch id, then the `accept_batch` line).

**Run in Altium (ground-via batch: 5 proposals, 141 vias, 111 tracks):**

| Item | Result |
|---|---|
| Batch line after `gndvias.py` | Pass: "batch: 5 proposals, 141 vias, 111 tracks", button "Accept batch (5)" |
| Accept batch | Pass: 111 tracks and 141 vias created in **1230 ms**; unrouted **353 -> 234** (119 fewer: every SMD ground pad reaches the planes); follow-up dump 413 ms (copper-only) / 1282 ms (full) |
| Altium DRC with the batch on the board | Clearance 0, short circuit 0, hole-to-hole 0, width 0, annular ring 0, routing via 0. Un-routed 234. **Minimum solder mask sliver 36** (16 were there before: U6 pads; 20 new: 16 via-to-pad, 4 via-to-via). Net antennae 14 (16 before). Silk-to-mask 1 (old) |
| One Ctrl+Z (Bjorn), and Edit » Undo on a second run | Pass: dump 0 tracks, 0 free vias, 353 unrouted; `accepted_copper_removed`; nothing locked |
| One click, wait 6 s | Pass: "Confirm 5? (4 s)", then back to "Accept batch (5)"; no command, nothing created |
| Forced conflict (hand-written GND via 5 mil from one of P-001) | Pass: "1 left out: P-006 conflicts with P-001 (0.00 mm)", batch stays at 5 |

- **Defect found and fixed:** after the first batch the GND net was locked as a hand edit. Altium had added one track
  0.01 mil long where it joined a new track end to a pad centre. `bridge.free_copper` now ignores a track whose two
  ends are the same at 0.1 mil. Second run: `accepted_copper`, locked 0.
- **DECIDED Nov 30 (Bjorn): tent all vias** (board rule, section 25). Was: **To decide before the vias are used for real: solder mask.** The 20 new sliver violations come from the vias'
  mask openings next to pads. The usual answer is to tent the vias (no mask opening), which the fab does by
  default for small vias; the copilot does not set the tenting property yet. Alternative: plan the vias further
  from the pads (the 0.05 mm step is the tight one).
- The board ended with no copper and was not saved.

## 22. Propose for the selection, and Route board (Nov 29; run in Altium 26.11.1 the same day)
Select part(s) in Altium, click **Propose for selection**: the routes for their nets appear on the card. No terminal.

**HUD:** button **Propose for selection** in the Parts in play row sends `{"cmd":"propose","parts":["R6","U6"]}` with the
current selection (at most four parts, like the rows); with nothing selected it says "select a part first" and sends
nothing. Button **Route board** beside the batch line sends `{"cmd":"route"}`.

**Python (`tools/route/propose.py`, called from `copilot.act_on`):**
- Nets of the parts come from the live pads (dump or `pads_cache.json`). GND is skipped (planes; ground vias come from
  `gndvias.py`), and so is a net with fewer than two pads. A differential-pair partner is pulled in and proposed
  together with its pair.
- Auto-routed classes are taken from `fr/out.ses`, hand-routed classes from `fr/suggest.ses` (marked
  "HAND-ROUTE class: suggestion only" on the card as before).
- A net with no result, or no result file, is named: `UART_TX: no Freerouting result - run ses.py run`. Nothing is
  invented, and when nothing at all can be proposed the pending proposals are left as they were.
- A result file older than the last copper change (`copper_snapshot.json` or `accepted.json`) is still proposed, with
  `STALE: routed before the last copper change` in its source, so it shows on the card.
- Pending proposals are replaced, as `ses.py take` does. One message line says what was proposed and what was skipped.
- **Route board** starts `ses.py run` as a separate process (`subprocess.Popen`); the orchestrator's 1 s loop goes on and
  reports `Freerouting done in N s, M nets routed` when the process ends. One run at a time ("already routing").

**Run in Altium (fresh Specctra export first):**

| Item | Result |
|---|---|
| Nothing selected, Propose | Pass: "select a part first", no command |
| Route board | Pass: **48 s**, "Freerouting done in 48 s, 48 nets routed"; the HUD kept ticking during the run (tick 14 -> 34 in 20 s) |
| R6, Propose | Pass: "proposed 2 for R6: UART_TX, NetD2_A"; card `P-001 UART_TX Top 12.4 mm 0 vias (freerouting) [DEBUG 0.20 mm] (+1 more)`; Show ghost drew 7 lines |
| U2 (CAN transceiver), Propose | Pass: 'proposed 6 for U2: CAN_L, CAN_H, CAN_RX, CAN_TX, +3V3_RPI, CAN_S (+1 more)'; P-001 = CAN_H + CAN_L as ONE proposal (21 tracks, 3 vias) from the suggestion run, card '[CAN_DIFF 0.25 mm, HAND-ROUTE class: suggestion only] BLOCKED: class rules: CAN_H: 11.5 mm not beside CAN_L, at most 3 mm uncoupled'. GND skipped |
| Nets missing from the result (result file set aside) | Pass: "propose R6: nothing to propose; UART_TX: no Freerouting result - run ses.py run; NetD2_A: ..."; nothing written |
| Stale | Pass: after one test Accept of UART_TX (7 tracks, 351 unrouted), Propose gave both routes "STALE: routed before the last copper change". Edit » Undo: 0 tracks, 353, `accepted_copper_removed`, nothing locked |

Observations:
- While a Freerouting run is in progress its result file does not exist, so Propose then reports "no Freerouting
  result" for those nets.
- A net whose copper is already on the board is proposed again (pending) if it is in the result: the clearance check
  ignores the same net. A later improvement: skip or mark nets that already have accepted copper.
- **False STALE after an undo:** the stale test compares file times. Undoing a test Accept also rewrites
  `copper_snapshot.json`, so the auto routes for U2 were marked STALE although the board was back to the state they
  were routed on. A content check (is the copper now the same as when the result was made) would fix it.
- The message line is one line in the HUD and long skip lists are cut off; the full text is in `state.hud`.
- The board was not saved; it has no copper.

### 22a. The three follow-ups from the first run, fixed (Nov 30; RUN IN ALTIUM Nov 29 evening, all pass)
- **False STALE after an undo:** STALE is now decided by copper *content*. `ses.py run` / `suggest` record the free
  copper the result was routed around in `fr/out.copper.json` / `fr/suggest.copper.json`; Propose compares it with
  `copper_snapshot.json`. Accepting a route and undoing it leaves the copper as it was, so the result is not stale.
  A result without that file (made before this change) still falls back to file times.
- **Nets that already have copper are skipped**, accepted or drawn by hand: "UART_TX: already has copper on the
  board". Proposing them again would put a second route on top of the first.
- **Propose during a Route board run:** Freerouting now writes to `fr/out_new.ses`, which replaces `fr/out.ses` only
  when the run succeeded. The previous result stays usable during a run and after a failed one.
- 105 tests.
- **Bug found by Bjorn (Nov 30): Show ghost drew the old CAN proposal after Propose on R37.** Cause: `copilot.py
  --watch` was not running (status line: "state not updating for 195 s"), so the propose command was never read and
  the card, `preview.hud` and `apply.hud` still held the previous proposal. Fix in the HUD: Propose, Route board,
  Show ghost, Accept, Accept and lock and Accept batch now refuse while the orchestrator's heartbeat has stopped
  (5 s), with a message to start it; and Show ghost / Accept wait two orchestrator beats after a Propose, so they
  never act on the proposal from before. Not yet run in Altium.

**The real cause of the old card (found during this test):** the `copilot.py --watch` that was running had CRASHED on
`PermissionError: [Errno 13] Permission denied: ...route_session\proposals\P-006.json` in `proposal.load_proposals`
(Windows: the file was being replaced while it was read). Fix (73469d0): a proposal file that cannot be opened is
skipped for that tick, and the watch loop prints `tick failed, retrying: ...` and keeps going instead of ending. 107 tests.

**Run in Altium 26.11.1 (fresh Specctra export first):**

| Item | Result |
|---|---|
| a. Stopped guard | Pass: Show ghost, Accept, Accept batch, Route board each said "copilot.py is not running (no heartbeat for N s): start python tools/route/copilot.py --watch and try again. Card and ghost are OLD."; no line added to commands.jsonl. Propose with nothing selected says "select a part first" (checked before the guard; sends nothing either way) |
| b. Start copilot | Pass: console window "Router copilot (copilot.py --watch)" opened, heartbeat 2 within ~4 s, no Altium error. Second click: "copilot.py is already running (heartbeat 23)", still one watcher |
| c. Route board + Propose during the run | Pass: **46 s, 48 nets routed**. R6 Propose during the run: "proposed 2 for R6: UART_TX, NetD2_A" from the previous result (marked STALE by the file-time fallback: that old result had no out.copper.json) |
| d. Show ghost right after Propose | Pass: "the new proposal is still being made - try again in a second"; a second later Show ghost drew the R6 ghost (7 lines), no STALE (content check) |
| e. R37 | Pass: "proposed 1 for R37: ILM_12V", card "[ANALOG_SENSE 0.25 mm, HAND-ROUTE class: suggestion only]"; GND left out |
| f. Already has copper | Pass: test Accept of UART_TX (7 tracks), dump, Propose R6: "proposed 1 for R6: NetD2_A; skipped UART_TX: already has copper on the board"; NetD2_A STALE |
| g. STALE by content | Pass: Ctrl+Z, dump ("accepted copper taken off again"), Propose R6: both routes, NOT stale. With copper on the board (item f) NetD2_A was STALE |
| h. Console closed | Pass: ~5 s after the window closed the status line said "state not updating" and Show ghost refused again |

Notes:
- The Specctra export shows a "Duplicate Pins Report" (U14-U17 thermal pads) and a "Done" box: close both before
  clicking the HUD, or the click is lost. It also drops a second `DebugBoard.cctpref` in hardware/ a few seconds later.
- A command sent while copilot.py is down (before the guard existed) is run when it starts: the queued R37 Propose and
  an Ask were handled at start, once each.
- End state: dump 4 = 0 tracks, 0 arcs, 0 free vias, 353 unrouted; ghost cleared; proposals cleared; board not saved.
- **Commands sent while copilot.py was down (decision, Nov 30):** on start, copilot.py logs `accept`, `accept_batch`,
  `reject`, `propose` and `route` from that backlog as `expired` and does not carry them out ("ignored propose: sent
  while copilot.py was not running - click again"); the board or the proposals may have changed since the click.
  `ask`, `mode` and `pause` are kept. The HUD already refuses those buttons while the heartbeat is stopped, so this
  only matters for clicks in the first seconds before the guard notices. 108 tests.

### 22b. Bug: Accept ignored a ghost moved by hand (found by Bjorn, Nov 30; RUN IN ALTIUM Nov 29 evening, pass)
Bjorn moved ghost lines on `ROUTE_PROPOSAL` and pressed Accept: the copper went where the ORIGINAL ghost was, because
Accept places what `apply.hud` says, not what is drawn. The ghost is only a picture of the proposal.
- **Fix:** Accept, Accept and lock and Accept batch now compare the ghost on the layer with what Show ghost drew
  (`preview_drawn.txt`, exact end coordinates). If a line was moved, added or deleted they refuse: "NOT accepted: the
  ghost was changed by hand ... Accept would place the ORIGINAL route, not your edit." Not caught: a changed width only.
- **How to change a proposed route today:** Accept the original, then move or redraw the copper. That edit is a hand
  edit, so the net becomes `LOCKED` (yours), which is the authority model working as intended. Or Clear ghost +
  Show ghost to go back to the proposal.
- **Possible later feature (not built):** "Accept my edit": read the edited ghost back as the route (Top lines solid,
  Bottom dashed, vias as octagons would have to be turned back into tracks and vias), re-check it, then place it.

### 22c. No vias on SMD pads (Bjorn, Nov 30; RUN IN ALTIUM Nov 29 evening, pass after two fixes)
Bjorn saw a Freerouting via placed in SW1 pad 1 (DIS_3V3) and asked to prefer vias very close to pads, not on them.
- **Router:** `ses.patch_dsn` writes `(control (via_at_smd off))` into the `.dsn` structure (or switches an existing
  `on` to `off`). Freerouting reads that scope in `io/specctra/parser/Structure.java` (`readControlScope`,
  `viaAtSmdAllowed`). Set `freerouting.via_at_smd: true` in `routing_constraints.yaml` to allow it again.
- **Copilot:** a proposed via inside a surface-mount pad of its own net gives a WARNING on the card ("via in pad:
  SW1-1 (prefer a via beside the pad)"). It does not block: a via in a pad is legal if filled and capped. Thermal
  pads (both sides at least 2 mm) are not flagged; the ground-via planner puts vias in them on purpose, and already
  puts every other ground via beside its pad.
- **Seen on the same run, to check on the PC:** after Accept of the DIS_3V3 proposal the message was
  "LOCKED (hand edit): DIS_3V3". Accepted copper should log `accepted_copper`, not lock. Possible causes: Altium
  changing the via-in-pad geometry on placement, or the proposal changing between Accept and the dump. Compare
  `accepted.json` with the next `board_dump.json` for DIS_3V3.

**Run in Altium 26.11.1 (de6af7b + two fixes; owners.json and copper_snapshot.json deleted first, copilot.py started
from the HUD):**

| Item | Result |
|---|---|
| a. No via on SMD pads | FAIL first: `in.dsn` had `(control (via_at_smd off))` and `(attach off)` on both via padstacks (Via0_TB_RoutingVias, Via1_TB), yet SW1-3 still got a via in the pad centre. Freerouting's log: "The board's own vias decide: router.autorouter.via_in_pad = true." (the fixed vias in the TPS2121 pads). **Fix 1** (`ses.run_freerouting`): pass `--router.autorouter.via_in_pad=false --router.autorouter.via_touching_pad=false --router.fanout.strategy=direct_first` when via_at_smd is off. Tried with the optimizer off: via_in_pad=false alone 10 new vias in SMD pads, + via_touching_pad=false 1 (CAN_RST 3 mil inside the end of U6-17), + direct_first 0, and 42 vias instead of 68. Rerun from the HUD: **47 s, 48 nets, 39 vias, 0 new vias in SMD pads** (the 16 hits left are the board's own fixed TPS2121 vias). Cards: DIS_5VRF (SW1-3) 95.0 mm 2 vias, CAN_SPI_MISO 23.1 mm 1 via, CAN_SPI_MOSI 26.0 mm 1 via: no warning |
| b. Ghost edit | Pass: R6 Show ghost (8 lines), Accept = 8 tracks, Ctrl+Z ("accepted copper taken off again"). Show ghost, one 202.8 mil line dragged down (its neighbours followed): Accept and Accept batch (after its confirm click) both said "NOT accepted: the ghost was changed by hand (3 of 8 lines moved or added, 3 missing)..."; the next dump had no copper and no lock. Clear ghost (8 lines removed), Show ghost, Accept = 8 tracks, Ctrl+Z |
| c. Lock bug | FAIL first: SW1-1 (DIS_3V3) Accept, 16 tracks + 1 via, dump: "LOCKED (hand edit): DIS_3V3". Diff: Altium had JOINED two collinear accepted tracks (1024.25, 2360.8 -> 2380.55 and 2380.55 -> 2388.65, nothing else at the joint) into one track 2360.8 -> 2388.65, a key accepted.json did not have. (accepted.json also still held 17 DIS_3V3 keys from Bjorn's 17:48 accept; harmless for this check.) **Fix 2** (`bridge.merge_collinear`, used by `proposal.copper_keys`): the accepted keys now also include the copper with collinear pieces joined where exactly two track ends meet (same layer and width, no via). Rerun after restarting copilot.py: Accept -> "accepted copper on the board (accepted): DIS_3V3", owners {}; Ctrl+Z -> "accepted copper taken off again", owners {} |
| d. Hand-written via in a small pad | Pass: via in the centre of R6-2 (UART_TX, 0805): card "WARNING: via in pad: R6-2 (prefer a via beside the pad)", not BLOCKED, counted in the batch |

End state: dump 0 tracks, 0 free vias, 353 unrouted; owners {}; ghost and proposals cleared; board not saved. 115 tests.

### 22d. Propose for one pad, and stepping through proposals (Bjorn, Nov 30; RUN IN ALTIUM Nov 29 evening, all pass)
Bjorn: "select a pad and route just that one; with a component it seems to pick a pad at random". It was not random:
Propose for a part writes one proposal per net of that part, and the card always showed the first by id
("(+1 more)"), with no way to reach the others.
- **Pad selected:** Propose sends `{"cmd":"propose","nets":[...]}` with the nets of the selected pads only
  (`Board.SelectecObject`, `ePadObject`, `O.Net`). A GND pad gets "ground pads join the planes through a via -
  gndvias.py". A part (or its 3D body) selected: every net of the part, as before. The parts rows now also show the
  part of a selected pad.
- **< and > buttons** next to Show ghost step through the pending proposals (`{"cmd":"next"}` / `prev`). The
  orchestrator keeps the current one in `route_session/current.txt`; the card says `[2 of 3, < > to step]`, and the
  ghost, Accept and `apply.hud` follow the current proposal. Stepping clears the old ghost. A new Propose starts at
  the first again. 112 tests.
- New calls: selecting a pad and reading `O.Net` of a selected pad (`O.Net` is proven on board objects; pad selection
  is not). If Altium selects the whole component on a pad click, select the pad with Shift+click or from the PCB panel.

### 22e. Auto propose on selection (Bjorn, Nov 30; RUN IN ALTIUM Nov 29 evening, all pass)
"Selecting a part or pad should propose it; then I decide whether to show the ghost."
- The HUD timer watches the selection (parts and selected pad nets). When it changes to something non-empty, it
  proposes at once, exactly as the Propose button does (pads: their nets; parts: every net), and clears the
  previous ghost. Nothing is drawn until **Show ghost**. Deselecting does nothing.
- **Auto: on / off** button beside Propose (on by default). Off = the old behaviour: press Propose.
- Silent when copilot.py is not running (the button still says so when pressed).
- **Side effect to know:** a Propose replaces the pending proposals, as `ses.py take` always did. With Auto on,
  clicking a part therefore drops pending proposals such as the ground-via batches from `gndvias.py`. Turn Auto off
  before working through a batch.

**Run in Altium 26.11.1 (22d + 22e, 000cfaf; fresh Specctra export, Route board 45 s / 48 nets; copilot.py started
with the HUD's Start copilot):**

| Item | Result |
|---|---|
| a. Auto propose | Pass: clicking R6 sent `propose R6` and the card showed `[1 of 2, < > to step] P-001 UART_TX` about 2 s after the click; nothing drawn. Ghost drawn, then R37 clicked: card ILM_12V, `preview_drawn.txt` "none at the moment" (old ghost cleared). Deselect (X, A): no command. (A click on a dark spot of the board did not deselect R37 in Altium, so it sent nothing either.) |
| b. One pad | Pass with a **plain click**: Jump > Pad SW1-3, click -> `{"cmd":"propose","nets":["DIS_5VRF"]}`, card shows only DIS_5VRF; the Parts row shows SW1. GND pad (C48-2): "propose pad GND: nothing to propose; GND: ground pads join the planes through a via - python tools/route/gndvias.py" |
| c. Stepping | Pass: R6 card `[1 of 2, < > to step]`; Show ghost 7 lines (P-001); > -> `[2 of 2] P-002 NetD2_A`, ghost cleared, `current.txt` P-002; Show ghost drew P-002 (1 line); < -> back to 1 of 2, ghost cleared |
| d. Auto: off | Pass: with Auto off, selecting R37 sent no command; Propose then sent `propose R37` -> ILM_12V |

Notes:
- UART_TX was BLOCKED ("touches LOCKED net") during this run: Bjorn's hand edit earlier in the evening locked it and an
  undo does not release a lock (by design). Release comes with step 5.
- **22c finding:** the new DSN has `(control (via_at_smd off))`, yet Freerouting's DIS_5VRF route has a via on SW1-3
  (an SMD pad on Top); the card warned "via in pad: SW1-3 (prefer a via beside the pad)". The warning works; the
  Freerouting setting did not stop it here. Not yet looked into.
- Nothing accepted. End state: dump 0 tracks, 0 vias, 353 unrouted; ghost and proposals cleared; board not saved.
- **Follow-up (Nov 30): the control scope alone was not enough.** With `(control (via_at_smd off))` in `in.dsn`,
  Freerouting still placed the DIS_5VRF via on SMD pad SW1-3 (the card warning caught it). In Freerouting the
  permission is stored per via type (`viaInfo.attachSmdAllowed`, read from the via padstack's `(attach on|off)`);
  the control scope only sets a default. `ses.patch_dsn` now also writes `(attach off)` into every via padstack named
  in `(structure (via ...))`; pad padstacks are untouched. 113 tests. To confirm: rerun Route board, check SW1-3.

## 23. Build step 5: lock / release and the Manual / Assist / Auto modes (Nov 30; RUN IN ALTIUM Nov 29 evening)
Code: `tools/route/flow.py`, wired into `copilot.py`; HUD buttons **Lock sel** / **Release sel**; the mode pills and
**Pause** now act. Tests: `tools/route/test_flow.py` (120 in total).

**Owners (section 1, now complete):**
- **Release sel / Lock sel** act on the selected pads' nets, else on every net of the selected parts (GND left out).
  `python tools/route/flow.py release DEBUG SIGNAL MONITOR` releases whole classes (or nets) from a console; it
  appends a command, so copilot.py must be running. Released again = tried again by Assist.
- LOCKED = the engineer's; nothing proposes it (proposals touching it are blocked). RELEASED = the router may route it.
  A hand edit still locks automatically. Lock/release clicks sent while copilot.py was down expire, like Accept.

**Modes** (pills at the top; stored in `route_session/flow.json`; default **manual**):
| Mode | Proposes | Accepts |
|---|---|---|
| Manual | only when asked (Propose, or selecting with Auto propose on) | only your click |
| Assist | by itself, one at a time, when nothing is pending: the next RELEASED net, class priority first (power before signals), that has no copper yet and was not rejected in this flow | only your click |
| Auto | as Assist | the HUD accepts by itself when `auto_ok`: pending, no warning (e.g. via in pad), not STALE, every net RELEASED, no hand-routed class. Anything else waits for you |
- **Pause** (any mode) stops everything automatic; press again to resume. The status shows PAUSED.
- In Assist / Auto, **Reject** also means "skip this net in this flow"; choosing a mode again, or releasing the net
  again, clears that.
- A released net with no Freerouting result is named once ("Route board, then they are tried again") and skipped.
- Auto accepts at most one proposal per two orchestrator beats, never the same proposal twice, never while the
  ghost was edited by hand, and stops on any error. Each accept is its own undo step (Ctrl+Z per net).

**Not built yet:** Retry with a hint (needs a router that takes hints), release by board region, Ask through Claude
(step 6). Freerouting is not re-run between Auto accepts: later results may become STALE, and Auto then stops on them.

### 23a. Run in Altium 26.11.1 (4880f83 + one fix; Bjorn away, run without stops; nothing saved)
Fresh Specctra export, Route board 48 s / 48 nets (again 47 s before item d). owners.json was {} at the start.

| Item | Result |
|---|---|
| a. Release sel / Lock sel | Pass: R6 selected, Release sel -> "RELEASED: UART_TX, NetD2_A", owners.json RELEASED x2. The Owners line read "released 0 pending 2" while the two auto-proposed R6 proposals were pending (a net with a pending proposal shows as pending, by design); with the proposals cleared it read "released 2". Pad R6-1 + Lock sel -> "LOCKED: NetD2_A" (locked 1, released 1); Release sel -> "RELEASED: NetD2_A" |
| b. `flow.py release DEBUG` | Pass: "RELEASED: MCU_RESET, PICO_MCU_RESET, PICO_SWCLK, PICO_SWDIO, PICO_SWO (+7 more)" in state.hud **0.89 s** after the command, shown in the HUD; 13 nets released |
| c. ASSIST | Pass after one fix. Reject -> the next released net comes by itself ("assist: proposed 1 for pad MCU_RESET (11 released nets left)", then PICO_MCU_RESET, 10 left): DEBUG class first, then by name (no power net was released, so power-first was not seen). **Bug:** Accept of PICO_MCU_RESET (19 tracks, 1 via) -> assist proposed PICO_MCU_RESET AGAIN in the same second: the accept is read in the same tick as the assist step, before the dump that shows the new copper. **Fix:** `flow.mark_accepted` / `recently_accepted` (15 s) via `copilot._mark_accepted` on accept and accept_batch. Rerun: Accept -> "assist: proposed 1 for pad PICO_SWCLK (9 left)". Ctrl+Z each time ("accepted copper taken off again", nothing locked). Pause -> "PAUSED", Reject -> no new proposal; Pause again -> "resumed" + a new proposal |
| d. AUTO | Partly: DEBUG locked, only UART_TX + NetD2_A released, fresh Route board, AUTO: UART_TX accepted by itself ~1 s after the click (7 tracks, `accepted_copper`). NetD2_A then came STALE ("routed before the last copper change": the board copper changed with the UART_TX accept), `auto_ok=no`, Auto waited, as specified. So Auto accepts only ONE net per Route board on this design: no time between two accepts could be measured. Ctrl+Z (clean). The STALE text stays on the card after the undo (it is written when the proposal is made) |
| e. MANUAL | Pass: after Reject and releasing UART_TX + NetD2_A again, no proposal and no accept in 10 s |

End state: dump 0 tracks, 0 free vias, 353 unrouted; mode MANUAL; owners.json removed (back to {} as before the test);
no proposals, no ghost; board not saved. 123 tests.

**Decision (Bjorn, Nov 29): per-net STALE (option 2).** Was: STALE is whole-board (any copper change makes every result stale), so Auto stops after
its first accept. Options: (1) re-run Freerouting after each Auto accept (~48 s each); (2) per-net STALE: stale only
when the new copper comes within clearance + width of the proposed route; (3) keep it (Auto = one net per Route board).

### 23b. Per-net STALE (Bjorn's choice; RUN IN ALTIUM Nov 29, all pass)
`propose.stale_near`: a route is STALE only when copper was ADDED since the Route board run within
clearance_preferred + 0.25 mm + both half widths of THAT net's route (same layer; vias on every layer; arcs by their
circle, regions by their box). Copper that IS the same run's route for its net (an accepted neighbour: every end and
the middle within 0.5 mil of that net's routed tracks, width not compared because of class widening; vias by position)
does not count: Freerouting routed those nets together. Removed copper does not count (it only leaves room). The card
names the nets: "STALE: copper added near it since routing (CAN_INT)". A pair is stale when either half is. Results
without fr/out.copper.json keep the old whole-board / file-time rule. The live clearance check (HF-CLEAR) still runs on
every proposal, so a route that is not STALE but clashes is still blocked.
Not done: a pending proposal is judged when it is made; copper drawn while it is pending is caught by HF-CLEAR only.
Tests: per-net near/far, same-run neighbour (also widened), hand-moved neighbour, via in reach, and Auto end to end
(accept UART_TX, dump shows it, NetD2_A proposed again with auto_ok). 125 tests.

Run in Altium 26.11.1 (9dca0b7, nothing saved; Bjorn drew the test track):

| Item | Result |
|---|---|
| a. Setup | Pass: MANUAL, only UART_TX + NetD2_A released (owners {} before), fresh Specctra export, Route board 48 s / 48 nets |
| b. AUTO, two in a row | Pass: AUTO click 21:48:40, UART_TX accepted 21:48:42, NetD2_A 21:48:45: **3 s between the accepts** (HUD command times; log 4 s). Routed 16 -> 19 / 369 (unrouted 353 -> 350). MANUAL, Ctrl+Z x2: 0 tracks, 0 vias, "accepted copper removed again" for both, nothing locked |
| c. STALE still works | Pass. Route board again (47 s). A no-net Top track 20.2 mil (centre) from NetD2_A's route, 0.31 mm edge gap (x -655, y -775..-715, between R6-1 and D2-A; set in Properties): AUTO accepted UART_TX 2 s after the click, then NetD2_A came as "STALE: copper added near it since routing (no-net copper)", auto_ok=no, Auto waited. Also seen: the same track 71 mil (1.6 mm) away did NOT make it stale and Auto accepted both (22:08:00 / 22:08:04, 4 s apart): the far case. Cleanup: Reject, Ctrl+Z, track deleted |
| d. Pause during AUTO | Pass: UART_RX + UART_TX + NetD2_A released, AUTO: UART_RX accepted 22:13:50, pause sent in the same second (the HUD's own {"cmd":"pause"} line appended to commands.jsonl by a watcher script: 3-4 s between accepts is too short to click by hand), UART_TX stayed pending with auto_ok=no for 28 s+, HUD "PAUSED". MANUAL, un-pause, Reject, Ctrl+Z |

End: 0 tracks, 0 vias, 353 unrouted, mode MANUAL, not paused, owners.json {}, PcbDoc not saved (disk 2:58 PM).

Found on the way (not fixed):
- **HUD froze on EFOpenError** "Cannot open file ...route_session\state.hud. The process cannot access the file because it is
  being used by another process" (twice): the HUD read state.hud while copilot.py replaced it. LoadText already catches it, but
  the script debugger stopped on the exception (copilot_hud.pas was open in the editor), which disabled the HUD behind two hidden
  modal boxes; only Run > Stop (from the .pas tab) cleared it, then "Access violation at address 00000001CA0CCEDC in module
  'ScriptingSystem.DLL'. Read of address FFFFFFFFFFFFFFFF", and Altium crashed ~20 min later. Seen once in many hours of ticks.
  Options: close copilot_hud.pas before RunCopilotHud (no debugger break), or have the HUD skip a read while a lock file exists.
- A hand-drawn track snapped pad centre to pad centre (R6-1 -> D2-A) is identical to Freerouting's route and was logged as
  "accepted copper" (accepted.json keeps keys of undone accepts), so it did not lock NetD2_A. Harmless here; noted.
- Opening hardware/Debugging Board V1.PrjPcb after the restart asked "Location of project files has changed": Cancel keeps the
  A365 link unchanged and opens the local copy.

### 23c. Fixes after the 23b run (Nov 30; unit-tested, NOT yet run in Altium)
- **Altium froze, then crashed (23b):** the HUD read `state.hud` while copilot.py was replacing it, and Altium showed
  `EFOpenError ... being used by another process`. The read is inside Try/Except, but with `copilot_hud.pas` open in
  Altium's script editor the script debugger stops on the exception anyway, behind a hidden dialog; Run > Stop then
  gave an access violation in ScriptingSystem.DLL. Fixes: (1) `write_atomic` no longer rewrites a file whose content
  did not change (most `.hud` files change rarely; before, five were replaced every second); (2) while a `.hud` file
  is being replaced, copilot.py keeps `<name>.hudlock` beside it, and the HUD's `LoadText` skips its read when that
  file exists. **Also: close the `copilot_hud.pas` editor tab before RunCopilotHud** (quick start updated).
- **Undone accepts are forgotten:** `accepted.json` kept the copper of accepts that were undone, so a hand-drawn track
  identical to an undone route counted as accepted and did not lock the net. On `accepted_copper_removed`, with no
  copper left on the net, its entry is now removed. 127 tests.

## 24. Step 6 dropped: no chat in the HUD (Nov 30, Bjorn)
Step 6 (Ask / Add rule through Claude) was built and partly tested on branch `copilot-step6` (PR #13: Python side,
136 tests; on the PC only "no key" and "empty box" were run) and then dropped by Bjorn: the HUD has no chat. PR #13 was
closed unmerged; the branch stays on GitHub if it is ever wanted back (ask.py, key file `~/.squid/anthropic_key.txt`,
REQ-RT overlay `design/routing_requirements.yaml`). On main the old Ask text box and button (they only logged the
text) are removed too; the form is 30 px shorter (ClientHeight / FullHeight 726). copilot.py still accepts and logs an
`ask` line in an old commands.jsonl. Rules are still changed by hand in `routing_constraints.yaml`.

### 24a. Run in Altium 26.11.1 (dc1cdbd; Nov 30 morning; nothing saved)
127 tests pass. Altium was started fresh with the project; copilot_hud.pas was not open in the editor.
| Item | Result |
|---|---|
| Compile | Pass: RunCopilotHud compiled and opened |
| Layout | Pass: no Ask box or button; the layout-link box + Copy URL, the message line, the status line and Start copilot all show in full. Collapse shrinks to the pills + progress bar; Expand restores the full form |
| Card | Pass: Start copilot, heartbeat ticking; clicking D5 on the board filled the card (SMBJ5.0A/SMBJ13A, Schematic: Sheet 2, Datasheet / Layout / Notes, guidance text) and Auto: on proposed P-001 for +5V_PSU |
Note: the message line still showed last night's long "ask failed" text from the old state.hud until the first new message; it is cut at the form edge (one line), not wrapped. End: copilot.py stopped, HUD open, no copper added, PcbDoc not saved.
- Fix after 24a (Dec 1, NOT yet run): a fresh HUD showed last night's "ask failed" message from the old `state.hud`
  until the next message. The HUD now shows state messages only once the heartbeat has changed since it started
  (`GBeatSeen`), so nothing old appears before copilot.py is really running. HUD-local messages are unchanged.

## 25. Via tenting (decision Bjorn, Nov 30; rule NOT yet added in Altium)
All vias are tented top and bottom (solder mask covers them). This removes the 20 solder-mask slivers the GND vias
made in the batch test (section 21) and keeps solder from wicking into vias next to pads.

How: one board rule, not a per-via property, so it covers the copilot's vias, Freerouting's vias and the TPS2121 fixed
vias alike (the copilot does not set any tenting property on the vias it creates).
- Design » Rules » Manufacturing » **Solder Mask Expansion**, right-click » New Rule. Name `TentVias`.
- Where the object matches: Custom Query `IsVia`. Constraints: tick **Tented Top** and **Tented Bottom**.
- Priority: above the default SolderMaskExpansion rule (Priorities button, move TentVias to 1).
- Check: Tools » Design Rule Check: the Minimum Solder Mask Sliver count must not rise when GND vias are added.

Thermal-pad vias (eFuse 0.33 mm, TPS2121 0.25 mm): the pad's own mask opening still exposes the top side; the
bottom is tented by the rule. Tented-only vias in pads can let solder wick down at reflow; if paste voids show up,
the alternatives are plugged + capped vias (VIPPO, extra fab cost) or smaller paste windows on the thermal pad.
Fab notes: say "vias tented both sides" in the order notes and check the Gerber solder-mask layers have no via openings.

## 26. HUD restyle (Dec 1; NOT yet run in Altium)
Bjorn asked for a first version that looks like Altium and has blocks that make sense. Layout is now data:
`tools/altium/hud_dfm.py` writes `copilot_hud.dfm` (change it there and regenerate; colours mirrored as constants in
`copilot_hud.pas`).
- Dark theme (Altium dark grey, blue accent). Sections are TPanels with `Align = alTop`, top to bottom: mode + progress,
  PROPOSAL, SELECTION, PARTS IN PLAY (a tab: click its header, closed by default, the header shows what is selected),
  BOARD AND CHECKS, footer (message + heartbeat). Only heights change at run time: `FitHeight` sets the form height,
  Collapse keeps the top section.
- Buttons are flat TPanels (OnClick + `FlatDown` / `FlatUp` for the pressed colour; Tag = 1 = blue primary: Accept,
  Start copilot, the active mode pill). The mode pills are coloured, no [ ] markers (they come back if colours fail).
- Progress bar is two panels (fill width from the # share of `progress_bar`). Checks are 8 rows with coloured
  OK / ! / X / -- markers. A 3 px strip at the very top: green running, amber heartbeat stopped, red no state.
- The URL text box is gone; each part row has **Copy** (datasheet link to the clipboard through a TEdit placed off
  the form at Left -1000). Message line wraps to 2 lines.
- Unproven in this Altium: nested panels with `Align`, OnMouseDown/OnMouseUp on a TPanel (handler parameter types
  TMouseButton / TShiftState), `Sender.Color` on a TObject, clipboard through an off-form TEdit.

### 26a. Run in Altium 26.11.1 (3feaca8 + one fix; Nov 30; nothing saved)
127 tests pass. copilot_hud.pas not open in the editor.
- **Fix:** the form loaded, but the PROPOSAL and PARTS IN PLAY titles did not show (the Parts tab still opened when
  its empty bar was clicked). `lblPropHdr` / `lblPartsHdr` were TLabels beside the header TPanels, and a TLabel draws
  on its parent under every windowed control. `hud_dfm.py` now puts them inside the header panel (`header_label=`);
  the regenerated .dfm is byte-identical to the one run. SELECTION / BOARD AND CHECKS were fine (panel caption).

| Item | Result |
|---|---|
| Load | Pass (no error) |
| Strip / message | Pass: copilot stopped -> 3 px amber strip, message line empty; Start copilot -> green |
| Screenshots | Full HUD, Parts closed / open, Collapse (pills + progress only) / Expand (back to full, Parts stays open) |
| D5 | Pass: header "v PARTS IN PLAY (D5)"; Datasheet opened Chrome on the parts.yaml link, which is a **404** (littelfuse.com/assetdocs/littelfuse-tvs-diode-smbj-datasheet, same for D4-D7); Copy put that link on the clipboard; Notes shows the guidance. The part text is cut at "Input" by the Datasheet button |
| Press | Pass with a note: grey buttons go LIGHTER while held (RGB 68 -> 96), back on release; Accept / Start copilot go grey while held, blue again on release (released off the button, so nothing ran) |
| Pills | Pass: ASSIST then MANUAL, the active pill turns blue |
| Checks / bar | Pass: X red, OK green, ! amber, -- dim; blue fill at 4.3 % |
End: copilot.py stopped, HUD open, D5 deselected, no copper added, PcbDoc not saved (its tab showed "*" before this run).
- Changes after 26a (Dec 1, NOT yet run): pressed buttons go DARKER (RGB 48, PressColor 3158064; Bjorn); a part row
  shows only designator and part (the use text was cut off by Datasheet) and the Parts header shows
  `(D5 - Input TVS)` for one part. Open: the Littelfuse SMBJ datasheet link in parts.yaml (D4-D7) is a 404; the
  cloud container cannot reach littelfuse.com to find the new one.
- Dec 1 (after the PC run of ebe8f18, all pass; new SMBJ link 80ad9cd): (1) Dump board / Auto moved into the BOARD AND
  CHECKS header bar, owners text gets the full row (it was cut). (2) FitHeight keeps the form on its monitor
  (TForm.Monitor, test SpikeMonitor in copilot_spike.pas first). (3) Old SMBJ link also replaced in
  reference/datasheets.md and gen_sheet2.py (the SchDoc parameter changes only when the sheets are regenerated).
  Known: the first click on the board after using the HUD only activates the PCB window (the HUD took focus);
  not fixed (needs a non-activating window, no API for it found yet).

### 26b. Run in Altium 26.11.1 (main 1ab637a: PRs #19 + #20; Nov 30; nothing saved)
127 tests pass. HUD closed and copilot_hud.pas not open before the run.
- **Setup note:** at the start Altium asked to reload DebugBoard.PcbDoc ("modified at 9:04:40 AM"): only the file time
  had changed (a git stash/pop during a rebase; same bytes). Answered No, so the open board stayed as it was.

| Item | Result |
|---|---|
| a. SpikeMonitor | Pass: "Monitor top 0, height 1080, form top 130, form height 265". copilot_spike.pas is not in RouterCopilot.PrjScr (removed in 9eb72a9) and Browse only opens .PrjScr files, so it was added for the run (Add Existing to Project) and excluded again (Exclude from project, file kept); the .PrjScr on disk is unchanged. Monitor.Height is the full screen (taskbar included) |
| b. RunCopilotHud | Pass: loads, no error |
| c. Board header | Pass: Dump board and Auto: off sit in the dark BOARD AND CHECKS bar on the right; "Owners: locked 0 released 0 pending 0 unassigned 98" in full on its own row. Dump board -> "full dump 1: 0 tracks, 0 arcs, 0 vias, 0 areas, 353 unrouted, 1413 ms"; Auto: off -> on -> off |
| d. Stay on screen | Pass: HUD dragged so its bottom was near the screen bottom (taskbar auto-hidden on this PC); opening PARTS IN PLAY moved it up (top about 470 -> 190 px), bottom stayed on screen, top on screen. Closing the tab left it in place. Collapse / Expand work |
| e. D5 links | Pass: header "(D5 - Input TVS)"; Datasheet -> HUD "opened in the browser", Chrome shows TVS-Diode-SMBJ-Datasheet.pdf (that tab was also open from the last run); Copy -> clipboard has https://www.littelfuse.com/assetdocs/tvs-diodes-smbj-series-datasheet?assetguid=ba555e99-a12d-4f72-a0b6-86b06c67171e (read with Get-Clipboard, not Notepad) |
| f. TentVias | Pass: Mask > Solder Mask Expansion: TentVias, scope IsVia, Tented ticked (bottom linked, ticked), expansion 0; Priorities: 1 TentVias, 2 SolderMaskExpansion. Test Queries: expression 16, applicable 16, expression and rule priority 16. SolderMaskExpansion: All, 10 mil, not tented. Cancelled, nothing changed |

- **Found:** Test Queries with the HUD open fails: "Another script executing now. Scripting system is not able to execute
  more than one script simultaneously." Close the HUD first (it worked after that). The HUD (stay on top) also covers
  the Rules dialog; drag the dialog aside.
End: HUD closed, copilot.py not running, nothing selected, no copper added, PcbDoc not saved.
- Decisions after 26b (Dec 1): copilot_spike.pas is back in RouterCopilot.PrjScr as Document3 (no procedure names
  clash with the HUD or board_setup), so new API calls can be tried from File » Run Script without editing the project.
  FitHeight keeps using Monitor.Height minus 48 px (the taskbar margin); the work area is a TRect record, which is an
  untested type in this scripting, and the margin is harmless with an auto-hidden taskbar. The guide now says the
  HUD must be closed for Test Queries and other scripts.

