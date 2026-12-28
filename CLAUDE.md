# Squid Debugger — SDSL (ASU Sun Devil Satellite Laboratory)

Handoff from a claude.ai design chat (Nov 5 2026). Claude Code reads this file automatically; it is the
project memory. Keep it updated as decisions change.

## REPO (Nov 26 2026): this folder is the git repo (private GitHub "squid-debugger")
- Working Altium project = `hardware/` (copied from `Documents/Altium/Debugging Board V1/`, which is now an ARCHIVE,
  still linked to Altium 365 VCS - do not edit it). Open `hardware/Debugging Board V1.PrjPcb`.
- Docs for humans: README.md + docs/01..06. Keep them in sync with design changes.
- Tools are repo-relative: gen_sheet2.py (templates in tools/templates), verify_gen.py, compare_nets.py, schnet.py,
  libpins.py, intlib_extract.py; one-off sheet-1 scripts in tools/oneoff/.
- Vendor PDFs in reference/ are gitignored (links in reference/datasheets.md).

## Who / how to work
- User: Bjorn Bengtsson, EE student (embedded, avionics, drones). Co-designer: Alex Jaber (V0 author).
- Wants: concise but complete, technical, step-by-step math with defined variables, real part numbers,
  tradeoffs, and direct correction of mistakes. C/C++ / STM32 / RP2040 mindset.
- Altium Designer 26.10.1. Work LOCALLY first (they lost work with workspace git), upload to the
  Altium 365 workspace later. Claude cannot edit .SchDoc/.PcbDoc; it produces values, net tables,
  diagrams and checks, and the user captures them in Altium.

## The board
Bench/flight debugger for SquidSat (modular 3U CubeSat, CAN-networked boards, EPS rails
3.3 V / 5 V / 5 V_RF (LDO, low noise) / 12 V (boost) from a 2S Li-ion pack — see reference/SSC26 paper).
- U1 Raspberry Pi Pico (RP2040): USB to PC, SWD/UART/CAN debug firmware.
- CAN: Pico SPI1 → U6 MCP2515 (Y1 16 MHz, C7/C8 22 pF) → U2 TCAN330 → CAN_P/CAN_N.
- J1 "Squid Standard Debug Port": JST-GH 12-pin BM12B-GHS-TBT, 1 A/contact.
  1 +3.3V · 2 +5V · 3 +12V · 4 +5V_RF · 5,6 GND · 7 CAN_P · 8 CAN_N · 9 SWO · 10 SWCLK · 11 SWDIO ·
  12 MCU_RESET · 13,14 GND (mech). P3/P4 = 2.54 mm breakouts of the same signals.
- PSU input: banana jacks TP1–TP5. USB: Pico VBUS → U4 MIC2544 → U13 AP63203 buck (3.3 V).
- Pico pin map (V0, verified from schematic): GP2 SWCLK, GP3 SWDIO, GP4 RST, GP5 SWO, GP6 CAN_S,
  GP7 CAN_SHDN, GP8 UART_TX, GP9 UART_RX, GP10–13 CAN SPI (SCK/MOSI/MISO/CS), GP20 CAN_INT, GP21 CAN_RST.
  FREE: GP0/1 (keep for Pico console), GP14–19, GP22, GP26–28 (ADC).

## Power architecture — CURRENT STATUS (read this first)
History:
1. v1 page: two-stage TPS2121 chain, Stack>PSU in stage A, then vs USB in stage B.
2. v2 page (design/power-path-v2.html, power-block-diagram-v2.png): user's original order —
   stage A = PSU (IN1) vs USB (IN2), stage B = Stack (IN1) vs stage-A output (IN2). 5V_RF/12V: Stack vs PSU.
3. THEN found: stack power has no separate input. On real targets (OBC Rev2, screenshots 08/09/11/12)
   stack power enters via the backplane connector J2 (pin 3 EPS_+3V3, CAN 19/21, GND 17/20/22/23), and
   the OBC already muxes USB vs EPS_+3V3 locally (ESD/REG/MUX block U1/U2/U4). OBC Rev2 has NO JST-GH
   debug port (P1 2x6 header is likely its debug header — unverified).
   If stack power arrived on J1, mux IN1 and OUT would be the same net → TPS2121 oscillates. v2 is invalid.

RECOMMENDED (awaiting user + Alex sign-off; page/diagram NOT yet updated):
- Port standard: J1 power pins are INPUTS to the target. Each target feeds them into its own power-path
  mux at LOWEST priority (like OBC's USB). Targets never drive power out on J1. "Stack first" happens on
  the target. Unused rails NC on target.
- Debugger = pure source:
  - U3: 3V3 PSU(IN1) vs +3V3_USB(IN2) → +3V3_PU.  U7: 5V PSU(IN1) vs +VBUS_PROT(IN2) → +5V_PU.
  - 12 V and 5 V_RF: PSU only.
  - Per-rail output switch to J1, OFF by default: reuse TPS2121 (IN2=GND, PR1/CP2=GND, OV1 as active-high
    disable). Back-to-back FETs block both directions when off.
  - TGT_PWR_EN from Pico GP22 + slide switch OFF / PICO / ON (PSU-only use without laptop).
  - ST of U3/U7 → GP14/GP15. ADC GP26–28 read 3V3/5V/12V outputs via dividers.
  - XREF diode-OR shrinks to 4 PSU rails + VBUS (3× BAT54C).

## Proven design values (TPS2121RUXR, datasheet SLVSEA3F §10.4 XREF)
Pins (RUX): IN1 7 · IN2 2 · OUT 1,8 · CP2 3 · OV2 4 · OV1 5 · PR1 6 · ST 9 · ILM 10 · SS 11 · GND 12.
VREF 1.06 V typ (1.01–1.10). OVx ≥ VREF disables channel. PR1 > CP2 → IN1 preferred. CP2 ≥ VREF enables
fast switchover (t_FSW ≈ 5 µs). Only one valid input → it powers OUT regardless of PR1/CP2.
- XREF_2V5: VAUX (Schottky OR) → U14 TLV70433 (+3V3_AUX) → 2.00 kΩ → U15 LM4040-2.5 B (150–400 µA).
- PR1 divider (R_B = 10.0k), hysteresis R_H from PR1 to ST (ST pulled up 10k to +3V3_AUX):
  V_fall = Vx + R_T[Vx/R_B − (3.3−Vx)/(R_H+R_PU)],  V_rise = Vx + R_T[Vx/R_B + Vx/R_H]
  3V3: R_T 2.10k, R_H 54.9k → 3.00 / 3.12 V.  5V & 5V_RF: 8.25k, 150k → 4.52 / 4.70 V.
  12V: 34.8k, 287k → 11.1 / 11.5 V.  (TI's 1 MΩ does nothing with these low-Z dividers.)
- OV dividers (R_B 10.0k): 3V3 26.1k → 3.83 V; 5V 44.2k → 5.75 V; 12V 118k → 13.6 V.
- ILM 100k (max) → 1.24 A typ (≈0.83–1.65 A); I_LIM ≈ 65.2/R_ILM[kΩ]^0.861. SS 100 nF (~800 V/s).
- C_OUT: 2× 22 µF (GCM31CR71A226KE02K) on rails driving J1; 12 V: 2× 10 µF 35 V (CGA5L1X7R1V106K160AE).
  Droop: V_min = V_SW − t_FSW·I/C → 3.00 − 5 µs·1 A/44 µF = 2.89 V.
- MIC2544: R5 261 Ω → 464 Ω (I = 230/R = 0.5 A, USB 2.0 budget).
- tools/calc.py recomputes all of this.

## V1 STATUS (Nov 26 2026) — architecture decided, schematic cleaned
- Plan + all math: design/V1_PLAN.md (numbers from tools/calc_v1.py). One TPS2121 per rail; DIS_x → BAT54A →
  OV1/OV2 for off-by-default enable; Pico GP16–19 via 2N7002 + DIP force-on; ADC GP26–28.
- Backup of untouched V0: C:\Users\Public\Documents\Altium\Debugging Board V0 backup 2026-11-26\
- Done in Altium (saved locally, NOT committed / not saved to server):
  sheet 2 DebugBoardMuxes emptied (title block kept); sheet 1: U3, unwired TPS2121, R11–R18, P1 jumper deleted;
  nets renamed: +5V_PSU, +3V3_PSU, +12V_PSU, +5V_RF_PSU (banana), +3V3_TGT/+5V_TGT/+12V_TGT/+5V_RF_TGT (J1, P3),
  +3V3_RPI (Pico 3V3 + CAN chips), +3V3_USB, +VBUS_PROT, CAN_P/N→CAN_H/L, RST→MCU_RESET; R5 → 464 Ω + note.
- MIC2544-2 is active-LOW EN (datasheet checked) → with EN tied to VBUS, U4 was always off. DONE Nov 26:
  U4 = MIC2544-1YMM-TR (workspace CMP-00008-1, footprint FP-MSOP-8LD-PL-1-MFG), rewired and netlist-verified
  (IN+EN=+VBUS, OUT=+VBUS_PROT, FLG→D1/R3, ILIM→R5 576 Ω→GND). C4 100 nF on +VBUS_PROT (output HF bypass).
  C23 = 1 µF 25 V ceramic 0805 (−55…125 °C → X7R-class) on +VBUS (U4 IN bypass), verified Nov 26.
  No MPN parameter on the symbol — check ActiveBOM shows a part choice. PCB: C23 at U4 pin 7, C4 at pins 6/8.
- Altium popups (dropdown lists, Components panel, replace dialogs) are invisible to computer-use screenshots;
  docked Properties panel + modal dialogs work. Leave part swaps / font picks to the user.
- Sheet 1 has a "NET SUFFIX CONVENTION" text frame (Times font; user may switch it to Courier New).
- Datasheet review done (V1_PLAN §8): TPS2121/AP63203/TCAN330G/MCP2515/TLV704/LM4040 all match plan & schematic.
  Datasheet PDFs: fetch with WebFetch, then `pdftotext -layout` (in /mingw64/bin) on the saved file.
  Open sheet-1 issues: UART LED R6/R7 260 Ω load lines (→1.5–2.2 k), no CAN 120 Ω
  termination, no SWD series R. Pico/RP2040 verified (reference/ PDFs): 3V3 out <300 mA; GPIO V_PIN ≤ IOVDD+0.5 V
  → stack-powered target can back-power an unplugged Pico via J1 signals: add series R (100 Ω out / 1 kΩ on
  SWO, UART_RX) or an Ioff buffer. Still unverified: BAT54A/C pinout, Y1 C_L.
- DONE Nov 26: R6/R7 2.2k; series R R2 SWCLK/R4 SWDIO/R8 MCU_RESET/R11 UART_TX = 100 Ω, R9 SWO/R12 UART_RX = 1k
  (between Pico pins and ports; labels overlap → tidy). 50 parts.
- Computer use: NEVER call open_application on Altium when it's running (it spawns extra X2.exe instances);
  click its window instead. Multi-select via SCH Filter query (e.g. IsPart And (Designator = 'R?')), then
  Properties edits all; Tools→Annotation→Annotate Schematics Quietly for designators.
- Local backup lib: Debugging Board V1/Libraries/SquidDebugger_V1/ (LibPkg + compiled IntLib, 13 parts, verified).
  Bring Altium forward with PowerShell AppActivate(5656) — never open_application.
- Sheets: 1 DebugBoard, 2 DebugBoardMuxes (inputs/AUX/5V RF/12V), 3 DebugBoardPowerControl, 4 DebugBoard3V3Mux,
  5 DebugBoard5VMux. Sheets 2-5 are GENERATED by tools/gen_sheet2.py (4 output paths) in the "wired" style
  (tools/wired.py Block + tools/wired_blocks.py layouts; templates in tools/templates); verify with tools/verify_gen.py
  (93/93, errors=0). Sheet grid = sheet 1 (snap 5, visible 10, mils). After regenerating: Altium Reload = Yes,
  stale copies = Don't Save / Save None.
- Sheet 1 is GENERATED too (Nov 26): tools/gen_sheet1.py from tools/templates/sheet1_source.SchDoc (frozen hand
  capture; parts reused as their own templates), verify with tools/verify_sheet1.py (nets+pins+names, label/port clash).
  Series R moved beside J1/P2; Pico-side nets PICO_SWCLK/SWDIO/MCU_RESET/SWO/UART_TX/UART_RX. No-ERC on unused pins.
  CAN diff-pair directive dropped. Altium Validate: only the 6 known TPS2121 errors (OUT1/OUT8, ST->GND), no off-grid.
  Gotcha: Altium joins net label<->label and port<->port only; never use one name as both on a sheet.
  Hand edits in Altium are fine now, but regenerating would overwrite them.
  Sheet-1 Pico ports added by tools/patch_sheet1_pico.py. SchDoc header Weight must = record count.
- PCB (Nov 27): design/V1_LAYOUT.md = options, weights, stack-up (SIG/GND/GND/SIG, 7628, NOT yet in Layer Stack
  Manager), placement, review. hardware/DebugBoard.PcbDoc has all V1 parts PLACED (139 then, 161 with the limiters), NOT ROUTED (waiting for user OK).
  Placement table = tools/pcb_place.py -> tools/altium/place_v1.pas (File > Run Script > SquidPcbTools.PrjScr > PlaceV1,
  StackV1, DumpV1). Loop: DumpV1 (writes real pad/text geometry to tools/altium/pcb_dump.txt) -> python tools/pcb_place.py
  -> PlaceV1 -> DumpV1 -> save -> python tools/pcb_check.py (expect errors = 0) -> Tools > Design Rule Check (Alt+R)
  -> python tools/drc_summary.py. State Nov 27: board is 61 x 110 mm (UP = 10 in pcb_place.py; StretchV1 moves outline + region; holes 51 x 100), GND jack on the
  centre line, placement + 139 designators + stack-up done, TPS2121 vias enlarged to 0.25/0.52 by PlaceV1, Clarke quote
  removed, title = "By: Bjorn Bengtsson and Alex Jaber". DRC = 320 unrouted + 16 antennae + 8 SOIC mask slivers. J1 pin 1 is on the RIGHT. User said: do not route yet.
  After StretchV1 always run RegionV1 (Board.RebuildSplitBoardRegions) or the solid board keeps the old shape. PlaceV1
  attaches local STEP models (STEP dict in pcb_place.py); Model rotations/lifts are in the STEP table (probe with ProbeV1: a new body lands with model origin at absolute 0,0;
  set rotation BEFORE adding, then centre its box on the pads). ArtV1 restores V0 mantis artwork from _backup/DebugBoard_V0.PcbDoc
  (git show ab26c01:hardware/DebugBoard.PcbDoc). User likes the mantis: never cut big holes in it. View scripts: ViewFront / ViewBack / ViewBoth hide the other side's layers (user wants one side at a time).
  Script gotchas: BoundingRectangleNoNameComment includes silk; artwork texts on Bottom Overlay are text frames
  (MultilineTextWidth/Height); RemovePCBObject silently failed on V0's free "TX RX" frame tracks; File > Save Project
  only shows when a non-PCB document (e.g. the DRC report) is active. To see the PCB: File > Smart PDF (current document) then render the PDF with PyMuPDF,
  because the PCB view does not show in computer-use screenshots. In Smart PDF / ECO dialogs mouse clicks are flaky:
  use Alt+N / Escape / Return, and Finish needs two clicks. Altium ignores Text.XLocation in scripts: use MoveByXY.
- 3D MODEL RULE (learned the hard way, Nov 27): never report a 3D model as correct from a straight-down view or a
  box check. Look at it in a TILTED 3D view from the side the part is on and see legs down on pads, then add the STEP
  file to VERIFIED in tools/pcb_place.py (pcb_check.py fails for unlisted models). Turn the model BEFORE adding the
  body; get its true axes with ProbeV1, not from raw STEP points (assembly files lie). Seat check = Z lines in the dump.
  To get a tilted view: the user's own tilt persists; View > Flip Board switches sides while keeping it.
- LIMITERS (Nov 27, changelog #29): one TPS259621DDAR eFuse per bench rail (U14 3V3, U15 5V, U16 5V RF, U17 12V) between
  the jack (+x_PSU) and TPS2121 IN1 (new nets +x_LIM); R_ILM 1.02k = 0.90 A (0.83-0.97); EN divider 100k/100k (470k/100k
  on 12 V); OVCSEL GND / 402k / open = 3.8 / 5.7 / 13.8 V clamp. Sheet 6 hardware/DebugBoardLimiters.SchDoc, generated by
  gen_sheet2.py (5 output paths now); verify_gen.py = 115/115. Board now has 161 parts, all placed (eFuses on the bottom
  beside their jacks), NOT routed. DRC = 369 unrouted + 16 antennae + 8 slivers. The ILM 100k on the TPS2121 is its
  MINIMUM limit (1.24 A typ), not a connector protection: that was the reason for the eFuses.
  Footprint SOIC127P600X170-9N was made by script (MakeDDA8) with pads 50000 mil from its reference point: run FixDDA
  after importing/updating those parts, then PlaceV1. A text that ran off to ~188000 mil has a corrupt bounding box
  (32-bit coordinate limit); FixDDA brings it back by its anchor. PCBM_BoardRegisteration via SendMessageToRobots
  crashes this Altium; AddPCBObject alone works. Open: check footprint vs TI DDA0008, STEP model, FLT -> GP22 option.
- Docs: docs/07-bench-procedure.md (plug order, live stack, CAN termination, tests). Mermaid diagrams have SVG twins in
  docs/img made by tools/doc_diagrams.py (keep both in sync). Silkscreen artwork redo (mantis + ladybug from design/art,
  tools/silk_art.py) is deferred by the user until everything else is done; source photos are NOT committed.
- Nov 27 (changelog #30): user had the V0 mantis artwork REMOVED from the bottom silk (ArtOff script; ArtV1 restores it).
  Do not put it back unasked. User takes the PCB images for the repo themself (screenshots/V1_pcb_*.jpg).
- eFuse 3D model (changelog #31): hardware/Libraries/SquidDebugger_V1/3D/TPS259621DDAR_simplified.step is OUR OWN box model,
  written by tools/make_efuse_step.py (plain AP214 boxes with colours; Altium reads it fine). Verified tilted, bottom side.
- PlaceV1 re-positions the title, labels and every designator from the tables in pcb_place.py: a hand move in Altium is
  undone on the next run. Before running PlaceV1 after the user has worked in Altium, compare their view with the tables
  (title is now at TITLE = (30.5, 5.6), text "By: Bjorn Bengtsson & Alex Jaber", set by the user Nov 27).
- HAND-PLACED TEXT (changelog #32): the user moves designators/labels by eye; SYMMETRY matters to them. tools/des_pins.json pins
  all designators (PlaceV1 restores them; solver only for unpinned). After the user moved text: DumpV1 -> python tools/pcb_place.py pin
  BEFORE any PlaceV1. Rail labels = LABELS table (centred on jacks), title = TITLE.
- PICTURES: python tools/pcb_shots.py (all | flat | tilt | 2d) drives Altium by keys + Shift+right-drag and writes
  screenshots/V1_pcb_{top,bottom,top_3d,bottom_3d}.jpg and V1_pcb_2d_{top,bottom}.png. It captures with PrintWindow (works for
  the 3D view) and refuses to type unless Altium is the foreground process. A small always-on-top Claude window floats over
  Altium on this PC: never send Esc/keys blindly. Schematic images: File > Smart PDF > Alt+N, Alt+P (Current Project), Alt+N,
  Finish twice -> python tools/sch_images.py (writes V1_sheet1..6 PNGs + V1_schematic.pdf); delete the PDF in hardware/ after.
  The V0 board STEP body ("Debugging board v2") was removed from the PcbDoc (OldBoardOff).
- ARTWORK (changelog #33): the user placed their own mantis + ladybug halftone on the bottom silk (4680 free regions) and views
  the back in LANDSCAPE (view rotated; do not press 0 / run pcb_shots.py without asking, it resets their view rotation).
  ArtWindows (from the last DumpV1) deletes dots under bottom designators / pads / title, never pieces > 1.5 mm; ArtCut then CLIPS
  the windows out of the big pieces (PCBContourUtilities.ClipSetContour + rebuild with holes via NR.GeometricPolygon := GP; works,
  takes ~3 min; ArtCutTest does one piece). Run both after the user moves bottom text: DumpV1 -> pcb_place.py pin -> ArtWindows -> ArtCut. The title is
  hand-set (rotated 270): PlaceV1 no longer moves it. ArtOff would delete their artwork: never run it unasked.
- Nov 27 late: the user redrew the bottom artwork in PORTRAIT (bigger mantis, ladybug top-left, SDSL logo top-right turned 270, title turned 270
  between the headers). Logo and title are hand-placed: PlaceV1 no longer calls PutLogo or moves the title (LOGO_BOX / TITLE_BOX are
  only keep-outs). pcb_shots.py BOTTOM_TURN = 0. The user supplies the repo pictures themself when they prefer their own shots.
- A365 (Nov 27, 3:51 PM): on the user's request hardware/ was copied into the server-linked folder Documents/Altium/Debugging Board V1
  (its git origin = afs-vcs-uw1.365.altium.com; backup next to it: "... backup before V1 copy 20261127_1548"). The USER clicks Save to Server
  on that (5/6-sheet, lower) project; never click it yourself, and never on the hardware/ copy (same ManagedProjectGUID, GitHub remote).
  Keep editing in hardware/; re-copy before each server save (robocopy /E /R:1 /W:1, skip History/Project Logs/Outputs/__Previews).
- Nov 27 (changelog #36): eFuse footprint VERIFIED against TI (DDA0008B 4214849/B + datasheet land pattern 4208951-6/D): pads
  1.55x0.6 at 5.4 rows, thermal 2.4x3.1 (3.1 along the pins). At routing add TI's 2.95x4.9 copper + 6 vias 0.33 on 1.3 grid.
  D4-D6 are generated from template TVS5 (SMBJ5.0A, Littelfuse) in gen_sheet2.py; D7 = SMBJ13A. After gen_sheet2.py, git checkout
  the sheets that did not change in content (UniqueIDs are random per run). TI PDFs: drawings are graphics; render pages with
  PyMuPDF and read them as images (ti.com/lit/pdf/pptd058; datasheet pages 44-46).
- ROUTER COPILOT (Nov 29, changelog #37): read-only HUD. `python tools/route/copilot.py --watch` writes route_session/
  (state.json + state.hud/parts.hud flat views; gitignored); Altium: tools/altium/RouterCopilot.PrjScr > RunCopilotHud
  (copilot_hud.pas/.dfm; SquidPcbTools.PrjScr untouched). Tests: python -m pytest tools/route -q. What works in this
  Altium = ROUTING_HITL.md section 10. GOTCHA: an undeclared global identifier (CreateOleObject, ShellExecute...) is
  not caught by Try/Except and blocks ALL scripts until Run > Stop: try new calls in copilot_spike.pas first.
  URL open = RunApplication('explorer.exe "url"'). 3D-view clicks select the component body. HUD RUN IN ALTIUM Nov 29:
  all test items pass (table in ROUTING_HITL.md section 10), incl. #page=N landing (Bjorn checked). NEVER `git add design`:
  design/art is untracked on purpose; add files by name. The form opens ~39 px
  further right/down on each run: take a screenshot before clicking it. Keep CRLF on the Altium .pas/.dfm files.
- BRIDGE DUMP (Nov 29, changelog #39, ROUTING_HITL.md section 12): HUD buttons Dump board / Auto (10 s, off by default) or
  RunBridgeDump write route_session/board_dump.json (copper + Altium ratsnest; read-only). tools/route/bridge.py diffs the
  free copper per net against copper_snapshot.json: changed net = hand edit = LOCKED in owners.json (stays locked; release
  comes in step 5). Width / zone / plane-layer checks now run. 38 tests. RUN IN ALTIUM Nov 29: all items pass (table in section 12):
  369 unrouted, ~1.4 s per dump (blocks Altium, so Auto stays off by default), hand-drawn track on NetD2_A -> LOCKED, stays
  LOCKED after undo. Proven: eConnectionObject, 4-layer MkSet, track x1/y1/x2/y2. STILL UNPROVEN: arc properties (no arc on
  the board yet); check bridge_log.txt if scripting freezes.
- Changelog #40 (Nov 29, RUN IN ALTIUM: full dump 1412 ms of which pads 1005; copper-only timer dumps ~390 ms; status line
  counts the dumps; 30th-dump-is-full NOT tested; table in ROUTING_HITL.md 12a): timer dumps are copper-only ("kind":"copper"; pads from route_session/
  pads_cache.json, written at each full dump = button / first / every 30th); "ms_pads" in the dump tells if pads were the
  slow part; status line shows the last dump.
- GHOST PREVIEW (Nov 29, changelog #41, ROUTING_HITL.md section 13; RUN IN ALTIUM, all items pass after one fix: the layer is
  found by number, LayerUtils.MechanicalLayer(15), because Layer2String never returns 'Mechanical 15' here. Mechanical 15 on
  this board = "Top Courtyard": Bjorn to decide on another layer. Untested: Bottom dashed ghost, via, blocked proposal): FIRST BOARD WRITE of the copilot.
  HUD Show ghost / Clear ghost draw the current proposal (route_session/proposals/P-*.json -> preview.hud) as net-less tracks
  on Mechanical 15 only; preview_drawn.txt lists them and Clear removes exactly those. Never copper. Clear the ghost before
  saving the board. Test proposal: python tools/route/proposal.py demo [NET] (ignores obstacles: never accept it) / clear.
  Proposals touching a LOCKED net or failing width/zone are "blocked". 54 tests.
- GHOST LAYER DECISION (Nov 29, changelog #42, HITL 13a; NOT yet run in Altium): Bjorn chose a dedicated mechanical layer
  named ROUTE_PROPOSAL (he adds, names and enables it in View Configuration). FindGhostLayer finds it BY NAME among mechanical
  1..32 and draws only there; the HUD never creates/enables layers. This supersedes "Mechanical 15" in the bullet above.
  RUN IN ALTIUM Nov 29 (table in ROUTING_HITL.md 13a): all pass after 2 fixes. ROUTE_PROPOSAL = mechanical 21 (layer number
  67108885). GOTCHA: board iterators with AddFilter_LayerSet(MkSet(L)) or (AllLayers) return NOTHING on mechanical layers > 16;
  use no layer filter and compare O.Layer. The layer is SAVED in hardware/DebugBoard.PcbDoc (commit a7fbac6: mechanical 21, cyan; ghost was cleared first, 0 tracks; A365 server copy not updated).
  The View Configuration right-click menu is invisible to computer use: Bjorn adds layers.
- Decision Nov 29: a BLOCKED proposal may still be drawn as a ghost (drawing is not accepting); Accept (step 4) must refuse it.
- ACCEPT = REAL COPPER (Nov 29, changelog #43, ROUTING_HITL.md section 14; NOT yet run in Altium). Bjorn lifted "do not route
  yet" for step 4 on Nov 29. HUD Accept / Accept and lock / Reject: Accept creates exactly the tracks+vias in
  route_session/apply.hud (written only for a PENDING proposal; blocked = no copper lines), all-or-nothing, one Ctrl+Z.
  New hard check HF-CLEAR (0.15 mm to other nets' pads/copper, pads by bounding box). accepted.json = copper from an Accept
  (not a hand edit; extra/moved copper still locks; undo of an Accept does not lock). Commands carry "proposal":"P-001"
  ("id" is the command's own H-n). Proposals still only from proposal.py demo (straight dogleg). 70 tests.
- Step 4 FIRST RUN IN ALTIUM Nov 29 (changelog #44, HITL 14a): Accept works (Tr.Net, Board.AnalyzeNet exist; ratsnest follows,
  1/369; DRC 0 clearance/short). Fixes after it, NOT yet run: ghost is cleared BEFORE the copper so ONE Ctrl+Z removes the
  accepted copper; Clear ghost now removes EVERY free track on ROUTE_PROPOSAL (undo-restored ghosts were not removable; cause
  unknown). Untested: Accept and lock, Reject, blocked, via. BY HAND before routing: Altium width rule is Min=Max=10 mil (All)
  -> set 0.15 / 0.2 / 2.0 mm. CHECK before Freerouting: L2/L3 show as "Layer 1/2" (signal-type?) - must not be routed (HITL 14b).
  SECOND RUN Nov 29 (c477af6): ALL PASS: one Ctrl+Z undoes an Accept, Clear ghost works after undo, Accept and lock, Reject,
  blocked (clearance), via (eViaObject, 1:4). Undo of an accept-and-lock leaves the net LOCKED as "hand edit". L2/L3 ("Layer 1",
  "Layer 2") are SIGNAL layers in the stack, not planes. HUD message hold now counts once per tick (state.hud has several message= lines).
- BOARD READY FOR ROUTING (Nov 29, changelog #45, HITL 15): width rules "Width" and "1A Routing" = 0.15/0.20/2.00 mm
  (tools/altium/board_setup.pas: RunRulesProbe read-only, RunWidthRule). Layer 1 / Layer 2 are now PLANES on GND (Layer Stack
  Manager Type drop-down, Save to PCB, double-click plane > Connect to Net). Unrouted 369 -> 353 (HUD 16 / 369). Pad boxes in the bridge
  dump come from TopXSize/TopYSize/Rotation, NOT Pd.BoundingRectangle (that is ~10 mil larger per side, more on plane nets;
  pcb_dump.txt still has the large boxes). Close the HUD before running any other script. Board saved Nov 29 13:13.
- FREEROUTING ROUND TRIP (Nov 29, changelog #46, HITL 16): Altium File > Export > Specctra Design -> route_session/DebugBoard.dsn;
  CLI (no Java) in ../route_tools/freerouting-cli-2.6.0/ (outside the repo); python tools/route/ses.py run | list | take NET.
  72 s, 0 unrouted. Signal nets come out pending; power nets BLOCKED (DSN has one width 7.87 mil / clearance 5 mil for all).
  NEXT: class widths + 0.15 mm clearance + fixed/ignored nets into the DSN; nothing from Freerouting accepted yet. 75 tests.
- CLASS WIDTHS (Nov 29, changelog #47, HITL 17): routing_constraints.yaml net_classes widths go (1) into the DSN as Specctra
  classes + 0.15 mm clearance + ignore list (ses.patch_dsn, `ses.py run`), (2) onto every proposal before review
  (proposal.apply_class_widths: widen if narrower than class; neck-down kept), (3) onto the HUD card "[CLASS w mm]".
  Run: 48 auto nets routed in 36 s, 41 pending / 7 blocked (5 clearance, 2 zone). Zones + fab via not in the DSN yet. 77 tests.
- GUIDANCE + SUGGESTIONS (Nov 29, changelog #48, HITL 18): tools/route/guide.py -> parts.hud fields 7 (guidance + notes), 8
  (sheet picture), 9 ("Sheet N"); HUD shows it when ONE part is selected + button "Schematic: Sheet N" (RunApplication explorer).
  ses.py suggest = Freerouting for hand-routed classes too (fr/suggest.ses, ~3 min); card says "HAND-ROUTE class: suggestion only".
  DSN gets keepouts (freerouting.keepout_zones). Dump has pad shape "sh" (Pd.TopShape: 1 round, 2 rect, 9 rounded rect); round
  pads measured as circles/ovals -> 47 of 48 auto nets pending. RESTART copilot.py --watch after changing tools/route. 79 tests.
- HF-CLASS (Nov 29, changelog #49, HITL 19): proposal review also fails on max_vias (CLOCK 0), max_length_mm, and a diff pair
  that is alone or uncoupled > max_uncoupled_mm; ses.py take brings the pair partner into one proposal. HITL 19 has the
  status table: build steps 5 (release/Assist/Auto, batch accept) and 6 (Ask) NOT built; no Freerouting route accepted yet;
  GND vias for SMD pads have no tool. 81 tests.
- GND VIAS (Nov 29, changelog #50, HITL 20): python tools/route/gndvias.py [--only U6,C9] [--dry] plans one via within
  0.5 mm of every SMD GND pad (+ in-pad grid for thermal pads) from the last dump and writes proposals in batches of 25.
  This board: 119 pads -> 141 vias, 5 proposals, all pending; NOT accepted yet. Not checked: far-side bodies, artwork. 86 tests.
- BATCH ACCEPT (Nov 29, changelog #51, HITL 21; RUN IN ALTIUM): proposal.select_batch = pending + auto classes or GND,
  cross-checked against each other (left out ones are named); apply_batch.hud; HUD "Accept batch (N)" with two-click confirm
  (5 s), one undo step; command accept_batch. Test: 141 GND vias + 111 tracks in 1230 ms, unrouted 353 -> 234, DRC 0 clearance /
  0 short but 20 new solder-mask slivers (vias not tented: decide). Undone; board has NO copper. Zero-length stub tracks are
  ignored by bridge.free_copper. We are building the HUD, NOT routing: never leave accepted copper on the board. 95 tests.
- PROPOSE / ROUTE BOARD (Nov 29, changelog #52, HITL 22; RUN IN ALTIUM): HUD "Propose for selection" -> {"cmd":"propose","parts":[..]};
  tools/route/propose.py takes the parts' nets (no GND, no one-pad nets, pair partner added) from fr/out.ses (auto) or
  fr/suggest.ses (hand), names missing ones, marks STALE if older than copper_snapshot/accepted.json. "Route board" =
  ses.py run as a subprocess (48 s, HUD keeps ticking). Export the DSN first (File > Export > Specctra Design; move the
  DebugBoard.cctpref it drops in hardware/ to route_session/). 102 tests.
- HOW TO USE (Nov 30): docs/09-router-copilot-quickstart.md. HUD "Start copilot" runs tools/route/start_copilot.bat via
  RunApplication('cmd.exe /k ...') (RUN IN ALTIUM Nov 29 evening: HITL 22a a-h all pass). Proposal buttons refuse while the
  heartbeat is stopped. Real cause of the old card: copilot.py --watch had crashed on a PermissionError reading a proposal
  file; now skipped per tick + the loop survives a failed tick (4972ffc). 107 tests. The Specctra export pops a Duplicate
  Pins Report + Done box: close them before clicking the HUD.
- PADS / STEPPING / AUTO PROPOSE (Nov 30, HITL 22d/22e; RUN IN ALTIUM, all pass): a plain click selects one pad ->
  {"cmd":"propose","nets":[..]}; < > step (current.txt); Auto on/off (on by default) proposes on selection change, clears
  the ghost, ~2 s to the card. Select parts for tests with Jump (J,C / J,P "SW1-3") then click at the cursor; X,A
  deselects. OPEN (22c): Freerouting put a via on SMD pad SW1-3 despite via_at_smd off. 112 tests.
- HITL 22b/22c RUN Nov 29 evening: moved ghost refused (pass). FREEROUTING decides via_in_pad from the board's own vias (TPS2121
  fixed vias) unless told: ses.run_freerouting passes --router.autorouter.via_in_pad=false, via_touching_pad=false,
  router.fanout.strategy=direct_first (CLI takes --router.* options; -h lists none) -> 0 new vias on SMD pads, 39 vias.
  ALTIUM JOINS collinear accepted tracks meeting end to end: bridge.merge_collinear keys go into accepted.json, else
  the net locks as a hand edit. Restart copilot.py after changing tools/route (Route board runs ses.py fresh). 115 tests.
- STEP 5 (Nov 30, changelog #55, HITL 23/23a; RUN IN ALTIUM Nov 29 evening; branch copilot-step5): tools/route/flow.py. HUD Lock sel /
  Release sel (pad nets, else part nets); `python tools/route/flow.py release CLASS|NET` (appends a command). Mode pills
  act (flow.json, default manual): assist proposes the next RELEASED net when nothing is pending; auto also accepts when
  auto_ok (pending, no warning, not STALE, all nets RELEASED, no hand class), once per current_key, 2 beats apart. Pause
  toggles. Reject in assist/auto skips the net for this flow. Assist skips a net for 15 s after its accept
  (flow.just_accepted: the accept is read before the dump shows its copper). STALE is PER NET since Nov 29 (Bjorn's
  choice, changelog #56, HITL 23b; RUN IN ALTIUM Nov 29 night, all pass): propose.stale_near = copper ADDED within clearance + 0.25 mm
  of that net's route, not counting the same run's route for another net. 125 tests. OPEN: HUD froze once on
  EFOpenError reading state.hud while copilot.py replaced it (debugger break with copilot_hud.pas open in the editor;
  Run > Stop from that tab clears it): close copilot_hud.pas before RunCopilotHud.
- STEP 6 DROPPED (Nov 30, changelog #57, HITL 24): Bjorn removed the chat feature. HUD has no Ask box (form 726 px);
  PR #13 / branch copilot-step6 (ask.py, Add rule, key file) closed unmerged. Do not re-add a chat to the HUD unasked.
- VIA TENTING (Nov 30, changelog #58, HITL 25): Bjorn chose to tent ALL vias, top + bottom, by one Solder Mask Expansion
  rule TentVias (IsVia, Tented Top/Bottom, priority 1), added by hand in Altium (DONE Dec 1, verified 16 vias). Order notes: vias tented both sides.
- LATER (Bjorn, Nov 30): once the debugger is DONE (routed + ordered), make a separate public GitHub repo of the router
  copilot for the community (MIT; Freerouting GPL-3 linked, not bundled; config file instead of fixed paths/origin;
  demo board; simple guides; Python tests in CI). Not before the debugger is done.
- Dec 1: no-chat HUD RUN IN ALTIUM, all pass (HITL 24a). HUD now shows state messages only after the heartbeat moves
  (GBeatSeen; an old state.hud message showed on a fresh HUD) - NOT yet run. TODO: TentVias rule (HITL 25, Bjorn by hand);
  HUD stylistic design (look and layout of the panel).
- HUD RESTYLE (Dec 1, changelog #59, HITL 26; NOT yet run): copilot_hud.dfm is GENERATED by tools/altium/hud_dfm.py (edit
  there, regenerate; colour consts in copilot_hud.pas must match). Dark Altium style, alTop sections, flat TPanel buttons
  (FlatDown/FlatUp, Tag 1 = blue), Parts tab (secParts height 24/290), checks lblCk1..8, off-form edUrl for Copy.
  docs/09 = one-page user guide with docs/img/copilot_hud.png (annotated PC screenshot). RUN IN ALTIUM Dec 1: all pass
  (HITL 26a); merged (PR #16, #17). SMBJ link fixed (parts.yaml, datasheets.md, gen_sheet2.py; PR #19). Dump/Auto in the board header and
  FitHeight (TForm.Monitor works: top 0, height 1080) RUN IN ALTIUM Dec 1, all pass (HITL 26b). TentVias VERIFIED (priority 1,
  16 vias). copilot_spike.pas is Document3 of RouterCopilot.PrjScr. Test Queries / other scripts need the HUD closed. Open: old V0 net names in the
  Altium width rules 2A Routing / 1A Routing scopes (match nothing); default solder mask expansion 10 mil (fab: ~2 mil).
- VIAS REMOVED (Dec 1, changelog #60): Bjorn had all 16 vias deleted (the TPS2121 U3/U5/U7/U8 via-in-pad stubs; no others)
  with board_setup.pas RunRemoveVias (one undo step). Board NOT saved at that point. TPS2121 datasheet wants vias under
  the power pins: they come back at routing. A footprint update from the library would restore the stubs.
- UNATTENDED ROUTING RUN (Dec 18, plan only): design/ROUTING_RUN_PLAN.md = Bjorn leaves, Claude (Fable, local) routes the whole
  board in 9 stages with per-net research + design/ROUTING_RECORD.md, on branch routing-v1. NOT started; copper and saving
  need Bjorn's go-ahead in chat (plan section 6). Board without vias is on branch remove-vias (not merged to main).
- ROUTING RUN DONE Dec 18 (branch routing-v1, changelog #61-#64, design/ROUTING_RECORD.md = per-net record + "Final state"):
  293 / 369 connections, DRC 0 clearance / short / width, 76 unrouted. Order used: CAN, sense, bench power, USB power,
  GND vias, signals. OPEN: 10 divider/reference nets over the 8 mm sense limit by placement (OV1_5V, OV2_5V, PR1_3V3 have
  no path with the power copper as it is: U3 / U5 lower pin rows are the knot), buck SW/BST (placement), CAN_OSC_2
  (Y1 180 deg off), 11 signals, 16 GND pads, P4 CAN, no stitching / teardrops / TentVias. Tools: tools/route/pathfind.py +
  plan.py + specs/stage*.py (what-if: ROUTE_PLAN_WITHOUT=net,net ... --dry), tools/route/remove.py -> board_setup.pas
  RunRemoveTracks (removes listed free tracks + vias, one undo). Altium rules edited by dialog: via style limits and
  "1A Routing" min 11.8 mil (rounding of 2-decimal mil values). gndvias.py now avoids routed copper.
- BOARD FULLY ROUTED Dec 18 15:35 (third run, changelog #65-#68, ROUTING_RECORD.md "Third run"): 369 / 369, DRC 0 unrouted /
  clearance / short / hole / antennae; left 4 via style (four 0.458/0.203 mm GND vias), 47 neck-down, 47 mask slivers, 7 silk
  (designators U13, C18 after the part move). Commit 6810693 on routing-v1; MERGED to main Dec 18 on Bjorn's word (b57f6cc). Open list = ROUTING_RECORD.md "Not done,
  for Bjorn to decide" (stitching, teardrops, TentVias, L1 footprint, long reset net 342 mm). GOTCHAS: Altium counts the L1
  pads as their centre point only: a track must end on the exact internal unit (probe: copilot_spike.pas SpikeConn; plan.py
  rounds to 0.01 mil, so edit the proposal JSON). The Run Script list holds ArtOff next to DumpV1: select, zoom, then OK.
  The HUD wraps to the top-left and then covers the File menu: close it before using menus.
- FINISHING PASS Dec 18 16:14 (changelog #69, ROUTING_RECORD.md "Finishing pass"): designators U13/C22/C18 moved + pinned
  (board_setup.pas RunMoveTextDec18), 93 GND stitching vias (specs/stage9d_stitch.py, P-904), teardrops (Tools > Teardrops:
  REMOVE them before moving tracks), rule TentVias back in the board + RunTentVias (flags + mask "from rule"; flags alone or a
  manual expansion did not work). DRC 52 = 4 via style, 47 neck-down, 1 silk to mask; 0 slivers. pcb_check errors = 5 (close
  part pairs). Tests take the connection total from pcb_dump.txt (368 by pad boxes; Altium 369). On main and routing-v1.
- ORDER REVIEW Dec 27 (changelog #70, branch ordering/jlcpcb-and-readme, NOT merged to main, no PR): design/ORDER_READINESS_REVIEW.md
  = NO-GO. Blockers: no fab outputs (OutJobs are an unmodified template), TP4 pad has no solder-mask opening, Y1 MPN
  7M-16.000MAHL-T does not exist, paste expansion rule +10 mil. Ordering = JLCPCB: design/V1_ORDERING.md + V1_BOM_JLCPCB.csv +
  V1_ORDER.csv (LCSC numbers checked Dec 27; CPL file must come from Altium; D4-D6 PCB libref says SMBJ13A but they are
  SMBJ5.0A). README is now short (AHPR-Electrical-Boards style) and does not mention tools/ on purpose: keep it that way.
  The GitHub repo is PUBLIC (not private as written above). tools/pcb_check.py has a stale hard-coded PcbDoc path.
- TOOLS REPO Dec 27: the tools were copied to their own repo github.com/bjornhbengtsson/altium-board-tools (PUBLIC since Dec 27, no
  licence yet; paths from boardtools.toml; 142 tests; Altium side NOT run there). Bjorn's decision Dec 27: KEEP BOTH copies
  until the debugger is done. tools/ here stays the working copy; improve tools HERE, and carry the improvements over to
  the new repo when the debugger is done, then remove tools/ from this repo. Not before, and not unasked.
- Change log for presentation: design/V1_CHANGELOG.md (what/why/alternatives) — append every change.
- Net scope Global (HierarchyMode=3) DONE. TPS2121RUXR = CMP-019-00076-1 (pins verified).
- MPS panel is a slide-out + right-click menu: invisible to computer use → user creates workspace parts.
- Next: remaining parts (V1_PLAN shopping list), then capture V1_PLAN §3 on sheet 2.

## Earliest V0 (seen in A365 viewer, Nov 26)
Used 2× TPS2113ADRB muxes: 5V (IN1 +5V_BNN, IN2 +VBUS_O, caps C2/C3, R2 260 ILIM) and 3.3V (IN1 +3.3V_RPI =
Pico 3V3 out, IN2 +3.3V_BNN, caps C5/C6, R8 260). No AP63203 buck yet. C2/C3/C5/C6 are leftovers of those
muxes → V1: C2 = 5V mux IN1 cap, C3 = 5V mux IN2 cap, C6 = 3V3 mux IN1 cap, C5 optional/delete.
260 Ω values came from TPS2113A I = 500/R_ILIM, not the MIC2544's 230/R.

## V0 as-built netlist audit (Nov 26 2026, tools/schnet.py on the real SchDocs)
Altium project: C:\Users\Public\Documents\Altium\Debugging Board V1\ (DebugBoard.SchDoc, DebugBoardMuxes.SchDoc).
- No rail on J1 has a real source: U3 OUT = +5V_PRI and U5 OUT = +3.3V_PRI drive nothing; J1 +3.3V/+5V nets
  have no driver. Banana nets are "+5V BNN"/"+3.3V BNN" (caps only) but mux inputs are +5V_PSU/+3.3V_PSU.
  +5V_STACK/+3.3V_STACK have no source. +3.3V_USB (U13 out) feeds nothing. 12V and 5V RF: banana → J1 direct.
- CAN chips (U2 VCC, U6 VDD, R10 pull-up) sit on +3.3V = J1 pin 1 → only powered when the TARGET powers J1.
- Divider taps wired to the rail, not the mid-node (bottom R goes rail→GND):
  U3: OV1 = +5V_STACK via 23.7k, no pull-down → IN1 always disabled. OV2 divider R15/R18 top floating → OV2=0.
  PR1 = rail via 8.2k, CP2 = rail via 10.2k, both no pull-down → PR1≈CP2, priority undefined.
  U5: OV2 = +3.3V_PSU via 23.7k, no pull-down → IN2 always disabled; PR1/CP2 same problem; OV1 OK (trip 6.1 V).
- ILM/SS/ST floating on U3 and U5. Second TPS2121 on each sheet fully unwired. Sheet-2 parts unannotated (R?).
- U4 is MIC2544-2 with EN tied to VBUS — check enable polarity (-1 vs -2 variant) in datasheet.
- Duplicate names: CAN_H/CAN_P and MCU_RESET/RST on one net each. Lib paths point to %TEMP% zips.

## V0 schematic fixes still to do
1. U3 values came from TI §10.5 XCOMP (10.2k/5k) — redo per XREF.
2. ILM / SS / ST appear unconnected on both TPS2121 instances.
3. TPS2121s split over sheets 1 and 2, unannotated R? parts → one Power_Mux.SchDoc, re-annotate.
4. Power MCP2515/TCAN330 from +3.3V_RPI (avoid back-powering RP2040); 33 Ω series on SWDIO/SWCLK.
5. P1 5V↔5V_RF jumper shorts two outputs — warn on silk or remove.
6. TVS on PSU banana inputs: SMBJ3.3A, SMBJ5.0A ×2, SMBJ13A.
7. Rename nets +5V_BNN → +5V_PSU etc.; BOM typo +5V_INN; drop BOM lines 9 and 15 (TPS2113).
8. Net Identifier Scope → Global (Netlabels and ports global).
9. Optional: switchable 120 Ω CAN termination (open BOM item).

## Open questions
- Alex/team: approve "J1 power pins are target inputs" as the Squid Debug Port standard?
- Board-under-test current per rail: unknown; design to 1 A connector limit, measure on bench later.
- Confirm OBC P1 2x6 header function.

## Next steps
1. Get sign-off on the port standard.
2. Update tools/template.html + tools/diagram.py to the recommended architecture → regenerate v3
   (`python3 tools/build.py`), and write a one-page Squid Debug Port spec for other board designers.
3. Update BOM xlsx (reference/SDSL_Squid_Debugger_V1_BOM.xlsx) with the delta.
4. Capture Power_Mux.SchDoc in Altium (local copy: Project » Project Packager, "Unlink project from the
   server during packaging"; Auto Save + Local History on; later right-click → Make Project Available Online).

## Files
- design/  power-path-v2.html (published: https://claude.ai/artifact/DuwyN3ywnTesMGacN4ii11),
  power-block-diagram-v2.png (for placing on the schematic). Both show the superseded v2 order.
- tools/   diagram.py (SVG generator), template.html (page, {{SVG}} placeholder), calc.py, shot.js,
  build.py (diagram + page + PNG). Needs Python 3 and Node + `npm i playwright` (+ `npx playwright install chromium`).
- reference/ BOM xlsx, SquidSat SSC26 paper (Notes.docx and the TI §10.4 excerpt removed Dec 28, before the public release).
- screenshots/ V1_sheet1..5 PNGs + V1_schematic.pdf (Altium Smart PDF -> PyMuPDF 250 dpi, cropped; redo after
  schematic edits), V0 PCB/schematics, whiteboard, J1 close-ups, OBC Rev2 board and crops.
- ORDER BLOCKERS Dec 27 (changelog #71, branch fix/order-blockers): Bjorn's decisions: HAND SOLDER with stencil + reflow oven
  (JLCPCB = bare boards + stencil, no assembly); parts from DIGIKEY in one cart, Mouser backup; vias allowed only under
  TPS2121 (U3/U5/U7/U8) and in thermal pads (>= 2 mm), like the EPS board; no filled vias. Board SAVED locally with: TP4
  mask/paste from rule, paste rule 0, Y1 = TXC 7M-16.000MAAJ-T, ALL 32 pad vias moved (the last 6 by plan --rip: a
  neighbour's run taken up and laid again; some +3V3_TGT / +VBUS_PROT pieces are 0.5 mm now). viapad.py check = 0.
  DRC 54 (5 via style, 48 neck-down, 1 silk). Check: python tools/route/viapad.py check; plan [--rip]
  writes route_session/via_moves.txt for board_setup.pas RunMoveVias (remove teardrops first, add after). HF-VIAPAD now
  blocks proposals. tools/pcbdoc.py reads the saved PcbDoc. Proven in Altium: eRule_PasteMaskExpansion, PasteMaskExpansionValid,
  Comment.Text write, script reload from disk without reopening. Leaving the DRC report tab needs a DOUBLE click on the
  PcbDoc tab (the tab row shifts: zoom on it first). NEVER git stash / checkout hardware/*.PcbDoc while Altium has it open.
  STILL OPEN: fab outputs (blocker 1), ordering table for DigiKey, pcb_dump.txt is stale for the moved vias (DumpV1 path).
- Dec 27 later: re-laid copper reviewed from pictures drawn off the saved PcbDoc (matplotlib; scratch script, not in tools/).
  Hand fixes go through the same route_session/via_moves.txt (X / T lines) -> RunMoveVias. R15 +3V3_TGT feed back to 1.0 mm,
  C3 single path, 14 duplicate tracks removed. The grid router leaves duplicate / overlapping tracks when a ripped group has
  more than two terminals: dedupe after plan --rip. 0.5 mm 1 oz outer = 1.45 A at 10 C rise (4 C at 0.97 A).
- STACK Dec 27 (changelog #72): board file now holds JLC04161H-7628 (8.268 mil 7628 / 41.929 mil core / 0.5 oz inner, 1.615 mm
  with mask), set by board_setup.pas RunStack7628 (LayerStack_V7 works on the plane layers when taken in stack order; verify
  with the V9_STACK_LAYERn_ fields in the saved file). Side effect: Board.ViewManager_FullUpdate turned the overlay layers on
  in Bjorn's view. Order: JLC04161H-7628, 1.6 mm.
- JLC MARK Dec 27 (changelog #73): free text JLCJLCJLCJLC on Top Overlay under the Pico at (30.5, 91.55) mm, by board_setup.pas
  RunJlcMark (PCBObjectFactory(eTextObject) + Size/Width/Text/Layer + MoveByXY works). Order: "Specify a location".
  Decided Dec 27: ENIG; one frameless stencil sheet (top + bottom, 0.12 mm), printed by hand; no fiducials.
- VIAS Dec 27 (changelog #74): the five 0.458/0.203 GND vias are 0.52/0.25 now (V lines with new size in via_moves.txt ->
  RunMoveVias). Smallest via on the board = 0.52 / 0.25 mm. DRC 49 = 48 neck-down + 1 silk to mask; via style 0.
- FAB FILES Dec 27 (changelog #75): fab/ (tracked) = Gerber RS-274X + NC drill + SquidDebugger_V1_gerbers.zip + README, from
  File > Fabrication Outputs > Gerber Files / NC Drill Files (mm, 4:4, relative origin = Board_Origin 127592758|70450592).
  Copy from hardware/Project Outputs (gitignored); outline = DebugBoard.GM renamed .GKO. Regenerate after ANY board change.
  In the Gerber Setup dialog only the GROUP tick boxes answer to clicks (row boxes do not; clicking a file name edits it).
  Each run opens an unsaved CAMtastic tab (Cancel its drill import, Return on the error box). Check = drill hits vs
  pcbdoc holes + pygerber pictures (pygerber 2.4.3 is installed). Planes plot NEGATIVE (.GP1/.GP2): check JLCPCB's preview.
- DIGIKEY CART Dec 27 (changelog #76): design/V1_DIGIKEY_CART.csv = parts for 2 boards + spares (made once from V1_BOM.csv
  with the review's substitutions; no generator kept in tools/). V1_ORDERING.md sections: 1 PCB order, 2 DigiKey, 3 not
  bought, 4 JLCPCB assembly list (not used), 5 changes. digikey.com answers the built-in browser with a bot check: do not
  try to get past it; stock is checked by Bjorn in the cart.
- CAN TERM Dec 27 (changelog #77): decided: NO terminator on V1; 120 ohm in a 2-pin plug on P4 pins 5/6. README section
  "Debugging process" (Bjorn's wording; he said "we'll begin to create" it: extend that section, keep the README short).
- 5 V JACK TVS Dec 27 (changelog #78): D5, D6 = SMBJ13A (D4 stays SMBJ5.0A), R61 / R65 = 220k (EN divider top; on 3.84 V,
  off 3.52 V). In gen_sheet2.py, board (RunTvs13), bom.py, cart. pcb_dump.txt values live on the "B|des|..|..|value" lines
  (not the C lines). V1_BOM_JLCPCB.csv and V1_ORDER.csv are stale on purpose (JLCPCB assembly is not used).
- UPLOAD CHECKS Dec 27 (changelog #79): JLCPCB quote page (cart.jlcpcb.com/quote, file input, no sign-in) detects "4 layer board
  of 110x61mm"; its Gerber Viewer needs a sign-in (Bjorn's), inner planes NOT yet seen. DigiKey: digikey.com/en/mylists
  accepts the cart CSV as a guest (second file input; map columns 3/4) and shows stock; product search pages give the bot
  check. 12 cart lines have 0 stock (list in V1_ORDERING.md section 2), substitutes NOT chosen. LED DigiKey number was wrong.
- SUBSTITUTES Dec 27 (changelog #80): cart lines changed to in-stock parts (table in V1_ORDERING.md section 2); the schematic
  and board keep the VALUES, only order numbers changed. OPEN: U13 AP63203WU-7 has no authorized stock anywhere seen
  (DigiKey says Jun 2027); GHR-12V-S; U2 only at Mouser. Stock source when DigiKey / Mouser block the browser: findchips.com
  (fetch /search/PART works from the built-in browser). Claude in Chrome was not connected to this account on Dec 27.
- U13 Dec 27 (changelog #81): AP63203WU-7 comes from LCSC (C780769, 75 in stock Dec 27), a third order next to DigiKey and
  Mouser. No drop-in from another maker was found or checked (FB tied to output: fixed 3.3 V parts only).
- PORT Dec 27 (changelog #82): Bjorn decided to ORDER V1 AS BUILT; J1 pin order = "v1.0-draft", not the standard (README,
  docs/01). v1.1 (12 V position, third ground, UART / BOOT, cable) is to be settled with Alex before any target uses J1.
- D5-D7 Dec 27 (changelog #83): SMBJ13A is bought from BOURNS (Mouser 652-SMBJ13A); datasheet read (14.4-15.9 V, 21.5 V at
  28 A). D4 SMBJ5.0A stays Littelfuse (Mouser has it; DigiKey needs it picked by search).
- ORDER FILES Dec 27 (changelog #84): design/V1_ORDER_DIGIKEY.csv (was V1_DIGIKEY_CART.csv), V1_ORDER_MOUSER.csv, V1_ORDER_LCSC.csv
  = one upload list per seller; edit these by hand (no generator). LCSC: U13 C780769, GHR-12V-S C489720 (24,575 in stock).
- TITLE BLOCKS Dec 27 (changelog #85): tools/titleblock.py fills the title block of all six sheets IN PLACE (values in its
  COMMON / SHEETS tables; --dry shows changes; idempotent). Run it after any gen_sheet1.py / gen_sheet2.py run. Bjorn
  HAND-TIDIED the sheets in Altium on Dec 27 (commit a0d8466): do NOT regenerate sheets unasked any more; patch in place.
  Altium reloads a changed SchDoc by itself when it has no unsaved edits. A parameter with value " " shows as unresolved.
- A365 Dec 27 14:06: the server-linked folder is C:\Users\Public\Documents\Altium\Debugging Board V1 (NOT under OneDrive). It
  still held the Oct 26 two-sheet V0 state (the Nov 27 copy was never saved to the server). hardware/ copied over it again
  (robocopy /E, without History / Project Outputs / __Previews / Project Logs); backup beside it: "... backup before V1 copy
  20261227_1410". Bjorn clicks Save to Server on THAT project; never on hardware/.
- A365 CORRECTION Dec 27 14:20: the Public folder's local git was 4 commits BEHIND the server (server tip b943717, Nov 29,
  already six sheets + placed board); Altium showed "Conflict Prevention" (yellow !!). Fixed with `git reset origin/master`
  (mixed: files kept, base moved to the server tip). Before copying hardware/ there next time: compare `git status -sb`
  with origin/master first; git fetch needs Altium's own sign-in (fails from the shell), Altium refreshes origin itself.
- A365 FULL SYNC Dec 27 14:19 (Bjorn said: do all you need): server tip f564c2d = board, six sheets, project file and 84
  library files, byte-identical to hardware/ (except one blank line at the end of Documentation.OutJob). Altium's Save to
  Server only lists PROJECT documents: files outside the project (Libraries sources, STEP) must be `git add` + committed
  in the Public folder from the shell; Altium shows no push for a local commit, so change one tracked project document
  (e.g. a blank line in an OutJob), Refresh (Project > History & Version Control > Refresh), then Save to Server pushes
  everything. The compiled IntLib is not on the server (.gitignore: Project Outputs*/). That one go-ahead was for Dec 27
  only: Save to Server stays Bjorn's click unless he says so again.
- MOVED Dec 27 14:30 (Bjorn's word): the repo lives at C:\Users\bjorn\OneDrive\Documents\squid-debugger and the tools repo at
  ...\Documents\altium-board-tools (both were inside Documents\Wearable_body_temp_logger by accident of where the clone was
  run on Dec 22). board_setup.pas OrderRoot follows. The other Altium scripts still hold an older root
  (C:\Users\Public\Documents\Altium\Squid-Debugger\Squid-Debugger\): check a script's root constant before running it.
  On exit Altium asks to save the project file with "Save to Server" pre-ticked: untick it for the hardware/ project.
- SUBSTITUTE DATASHEETS Dec 27 (changelog #88): all eight substitutes read at the maker (table in V1_ORDERING.md section 2):
  all OK. Real capacitance under bias: 22 uF Samsung = 18.5 uF at 3.3 V, 15.1 uF at 5 V; 10 uF Samsung = 4.7 uF at 12 V;
  droop 2.87 V / 4.35 V. Curves are readable on the makers' product pages from the built-in browser (Chart.instances on
  product.samsungsem.com/mlcc/PART.do and product.tdk.com ...info?part_no=PART); yageo.com is now yageogroup.com
  (datasheets under /content/Resource%20Library/Datasheet/). TDK C2012X7R1H105K085AC is NRND.
- PLANES POSITIVE Dec 27 (changelog #89): JLCPCB's viewer (signed in, Layers tab, Inner1 / Inner2 alone) showed Altium's negative
  plane files INVERTED. fab/DebugBoard.GP1 / .GP2 are now positive, made by tools/plane_positive.py (board fill + original
  drawing as %LPC%; rebuilds the zip; outline size is a constant in the script). Run it after EVERY new Gerber run, before
  upload. pygerber's COPPER_ALPHA picture: dark green = copper, light green = cleared. Bjorn uploaded the new zip Dec 27: both planes show filled in the viewer (check passed).
- HOLES 0.30 Dec 27 (changelog #90): smallest via = 0.52 / 0.30 mm (128 vias, board_setup.pas RunHole030); rule MinimumAnnularRing
  4 mil; DRC 49. Reason: JLCPCB adds 37.55 USD for holes < 0.3 mm. fab/ renewed (drill 0.30 x 284). viapad.py check shows 4
  GND vias 0.08-0.10 mm from a pad: accepted (plugged vias). JLCPCB quote page facts (Bjorn's screenshots): Via Covering
  "Plugged" (Tented greyed out), Mark on PCB "Remove Mark", Specify Stackup Yes > JLC04161H-7628, Confirm Production file
  Yes + "Do not confirm automatically"; stencil custom size ~200 x 170 mm (the 380 x 280 sheet adds ~11 USD shipping).
  Invoke-Item on a file while Altium shows a modal box starts stuck extra X2.exe: open files with File > Open Project >
  Browse (type the path) or a double click in the Projects panel. Altium asks for updates at start: answer No.
- A365 Dec 27 15:20 (Bjorn: "do the opening and the click", that once): server tip a66e23d = board with 0.30 mm holes. Opening the
  Public project by File > Open Project > Browse now asks "Location of project files has changed": answer "Use this as a new
  location" (NOT "Make project local"). So the Public folder is the workspace's default path again; opening hardware/ may ask
  the same question: Cancel there. Both projects were left open in Altium (upper = hardware/, lower = Public).
- GO Dec 27 (changelog #93): review + README status say GO, ready to order; carts: DigiKey public list, Mouser shared cart,
  LCSC 5 x U13 + 5 x GHR-12V-S (no share link; V1_ORDER_LCSC.csv). README has "Changes from V0" + "Why so many components?"
  (Bjorn's email wording: keep it), tagline "mantis grade bug hunting", Altium 365 link. Ordering and paying are Bjorn's / the
  team's. NEXT: JLCPCB production file for approval -> compare with fab/ (inner planes). Branch order/mouser-lcsc, not on main.
- Dec 28 (changelog #94): JLCPCB order rebuilt in the cart of the SDSL CLUB account (same settings, 54.87 USD; Material Type must
  be set back to FR4 TG135 after an upload); paying is the club's. Films (film/, film-review/, media/) were made by another session
  and are on main (PRs 30-34). Last check: fab = board file (464 holes), order lists cover all parts. Known, accepted: eFuse thermal
  pads have 4/1/1/0 vias (U15/U14/U17/U16), TI shows 6: add in a V1.1. `git fetch` hung once from the shell on Dec 28 (cause unknown).
- BENCH PROCEDURE Dec 28 (changelog #95): docs/07 rewritten for EEs and programmers; the CAN terminator table lives there (7.3), NOT in
  the README. Keep section numbers 7.2, 7.3, 7.5, 7.6 (other docs refer to them). Debugger rails always OFF for a board in a stack.
  Bjorn edits README.md on GitHub directly: get the current main before touching it.
- README Dec 28 (Bjorn's layout): Features list at the top; "Changes from V0" and "Why so many components?" REMOVED on his word (V0 history =
  V1_CHANGELOG); order = pictures, then J1 / Stackup / Dimensions as annotated film frames (docs/img/readme_*.jpg), BOM above Documentation.
  History was rewritten Dec 28: no Claude author / co-author lines in commits or PRs; do not merge branches older than that. Licence CERN-OHL-P-2.0.
- RELEASE v1.0.0 Dec 28 (changelog #96): Bjorn says the board is ORDERED. Demo firmware = film-review/code/pico_demo.c (never run on a board; needs sleep_ms(40),
  see docs/04 "Demo code"; the film shows sleep_ms(10)).
