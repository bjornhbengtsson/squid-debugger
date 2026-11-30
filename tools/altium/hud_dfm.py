"""Writes tools/altium/copilot_hud.dfm: the Router copilot HUD layout (Altium dark style).

The layout lives here as data so it can be changed and regenerated instead of hand-editing the .dfm:
    python tools/altium/hud_dfm.py
Sections are TPanels with Align = alTop, stacked in this order; only their heights change at run time
(the Parts tab opens / closes by changing secParts.Height, Collapse shrinks the form to secTop).
Buttons are flat TPanels (OnClick + FlatDown / FlatUp for the pressed look); Tag = 1 marks a primary button.
Colours / heights used by copilot_hud.pas are printed at the end: keep its constants in sync.
"""
from __future__ import annotations

from pathlib import Path

OUT = Path(__file__).with_name("copilot_hud.dfm")


def rgb(r: int, g: int, b: int) -> int:          # Delphi TColor: $00BBGGRR
    return b * 65536 + g * 256 + r


BG = rgb(43, 43, 43)          # panel background (Altium dark)
HDR = rgb(58, 58, 58)         # section header strip
FOOT = rgb(36, 36, 36)        # footer
BTN = rgb(68, 68, 68)         # flat button
PRIMARY = rgb(0, 110, 190)    # Altium blue: Accept, active mode
TRACK = rgb(30, 30, 30)       # progress bar track
FILL = rgb(0, 140, 220)       # progress bar fill
TEXT = rgb(220, 220, 220)
DIM = rgb(150, 150, 150)
AMBER = rgb(235, 170, 40)

W = 460                       # ClientWidth
FONT = "Segoe UI"


def font(color: int = TEXT, bold: bool = False, height: int = -12, name: str = FONT) -> list[str]:
    return ["Font.Charset = DEFAULT_CHARSET", f"Font.Color = {color}", f"Font.Height = {height}",
            f"Font.Name = '{name}'", f"Font.Style = [{'fsBold' if bold else ''}]", "ParentFont = False"]


def obj(name: str, cls: str, props: list[str], children: list[list[str]] | None = None) -> list[str]:
    lines = [f"object {name}: {cls}"] + ["  " + p for p in props]
    for ch in children or []:
        lines += ["  " + c for c in ch]
    return lines + ["end"]


def geo(l: int, t: int, w: int, h: int) -> list[str]:
    return [f"Left = {l}", f"Top = {t}", f"Width = {w}", f"Height = {h}"]


def label(name, l, t, w, h, caption="", color=TEXT, bold=False, wrap=False, click=None, size=-12):
    p = geo(l, t, w, h) + ["AutoSize = False", f"Caption = '{caption}'", "Transparent = True"] + font(color, bold, size)
    if wrap:
        p.append("WordWrap = True")
    if click:
        p += ["Cursor = crHandPoint", f"OnClick = {click}"]
    return obj(name, "TLabel", p)


def panel(name, l, t, w, h, color, caption="", extra=None, children=None):
    p = geo(l, t, w, h) + ["BevelOuter = bvNone", f"Caption = '{caption}'", f"Color = {color}",
                           "ParentBackground = False"] + (extra or [])
    return obj(name, "TPanel", p, children)


def button(name, l, t, w, caption, click, h=22, primary=False, bold=False):
    extra = ["Cursor = crHandPoint", f"Tag = {1 if primary else 0}", f"OnClick = {click}",
             "OnMouseDown = FlatDown", "OnMouseUp = FlatUp"] + font(TEXT, bold or primary)
    return panel(name, l, t, w, h, PRIMARY if primary else BTN, caption, extra)


def section(name, top, height, color, children, header=None, header_click=None, header_label=None):
    # header_label goes INSIDE the header panel: a TLabel next to it on the section would be painted over by the
    # panel (a TLabel draws on its parent, under every windowed child). Seen in Altium on the first restyle run.
    kids = []
    if header is not None:
        hdr_extra = ["Alignment = taLeftJustify"] + font(TEXT, True, -11)
        if header_click:
            hdr_extra += ["Cursor = crHandPoint", f"OnClick = {header_click}"]
        kids.append(panel(name + "Hdr", 0, 0, W, 22, HDR, header, hdr_extra,
                          [header_label] if header_label else None))
    kids += children
    return panel(name, 0, top, W, height, color, "", ["Align = alTop"], kids)


# ------------------------------------------------------------------ sections
TOP_H, PROP_H, SEL_H, PARTS_CLOSED, PARTS_OPEN, BOARD_H, FOOT_H = 74, 138, 56, 24, 290, 192, 64
N_CHECKS = 8

top = section("secTop", 0, TOP_H, BG, [
    panel("pnlBeat", 0, 0, W, 3, DIM),
    button("pnlManual", 8, 10, 74, "MANUAL", "pnlManualClick", bold=True),
    button("pnlAssist", 86, 10, 74, "ASSIST", "pnlAssistClick", bold=True),
    button("pnlAuto", 164, 10, 74, "AUTO", "pnlAutoClick", bold=True),
    label("lblPaused", 244, 14, 56, 16, "", AMBER, True),
    button("btnPause", 304, 10, 70, "Pause", "btnPauseClick"),
    button("btnCollapse", 378, 10, 74, "Collapse", "btnCollapseClick"),
    label("lblProgress", 8, 38, 444, 16, "progress: -", TEXT, True),
    panel("pnlBarBg", 8, 58, 444, 6, TRACK),
    panel("pnlBarFill", 8, 58, 0, 6, FILL),
])

prop = section("secProp", TOP_H, PROP_H, BG, [
    button("btnPrev", 386, 2, 32, "<", "btnPrevClick", h=18),
    button("btnNext", 420, 2, 32, ">", "btnNextClick", h=18),
    label("lblProp", 8, 28, 444, 48, "none", TEXT, wrap=True),
    button("btnGhost", 8, 78, 100, "Show ghost", "btnGhostClick"),
    button("btnGhostClear", 112, 78, 100, "Clear ghost", "btnGhostClearClick"),
    button("btnAccept", 224, 78, 72, "Accept", "btnAcceptClick", primary=True),
    button("btnAcceptLock", 300, 78, 84, "Accept + lock", "btnAcceptLockClick"),
    button("btnReject", 388, 78, 64, "Reject", "btnRejectClick"),
    label("lblBatch", 8, 112, 210, 16, "batch: none", DIM),
    button("btnBatch", 224, 108, 130, "Accept batch (0)", "btnBatchClick"),
    button("btnRoute", 358, 108, 94, "Route board", "btnRouteClick"),
], header="", header_label=label("lblPropHdr", 8, 4, 300, 15, "PROPOSAL", TEXT, True, size=-11))

sel = section("secSel", TOP_H + PROP_H, SEL_H, BG, [
    button("btnPropose", 8, 28, 100, "Propose", "btnProposeClick"),
    button("btnAutoProp", 112, 28, 100, "Auto: on", "btnAutoPropClick"),
    button("btnLock", 224, 28, 112, "Lock selection", "btnLockClick"),
    button("btnRelease", 340, 28, 112, "Release selection", "btnReleaseClick"),
], header="  SELECTION")

rows = []
for i in range(1, 5):
    y = 56 + (i - 1) * 26
    rows += [label(f"lblPart{i}", 8, y + 4, 180, 16, ""),
             button(f"btnDs{i}", 192, y, 66, "Datasheet", f"btnDs{i}Click"),
             button(f"btnCopy{i}", 262, y, 44, "Copy", f"btnCopy{i}Click"),
             button(f"btnLay{i}", 310, y, 90, "Layout", f"btnLay{i}Click"),
             button(f"btnNotes{i}", 404, y, 48, "Notes", f"btnNotes{i}Click")]
parts = section("secParts", TOP_H + PROP_H + SEL_H, PARTS_CLOSED, BG, [
    button("btnSch", 8, 28, 200, "Schematic", "btnSchClick"),
    label("lblMore", 216, 32, 236, 16, "", DIM),
    *rows,
    label("lblNotes", 8, 162, 444, 122, "", TEXT, wrap=True),
], header="", header_click="pnlPartsHdrClick",
   header_label=label("lblPartsHdr", 8, 4, 444, 15, "> PARTS IN PLAY", TEXT, True, click="pnlPartsHdrClick", size=-11))

checks = []
for i in range(1, N_CHECKS + 1):
    y = 56 + (i - 1) * 16
    checks += [label(f"lblCkM{i}", 8, y, 34, 16, "", DIM, True), label(f"lblCk{i}", 44, y, 408, 16, "")]
board = section("secBoard", TOP_H + PROP_H + SEL_H + PARTS_CLOSED, BOARD_H, BG, [
    button("btnDump", 300, 2, 74, "Dump board", "btnDumpClick", h=18),   # in the header bar, like < > (Dec 1:
    button("btnAuto", 378, 2, 74, "Auto: off", "btnAutoClick", h=18),    # the owners text was cut by Dump board)
    label("lblOwners", 8, 30, 444, 16, "owners: -", DIM),
    *checks,
], header="  BOARD AND CHECKS")

foot = section("secFoot", TOP_H + PROP_H + SEL_H + PARTS_CLOSED + BOARD_H, FOOT_H, FOOT, [
    label("lblMsg", 8, 6, 444, 30, "", TEXT, wrap=True),
    label("lblStatus", 8, 42, 336, 16, "not started", DIM),
    button("btnStart", 352, 38, 100, "Start copilot", "btnStartClick", primary=True),
])

hidden_edit = obj("edUrl", "TEdit", geo(-1000, 0, 100, 21) + ["TabStop = False"])  # clipboard helper, off the form
timer = obj("Timer1", "TTimer", ["Interval = 1000", "OnTimer = Timer1Timer", "Left = 420", "Top = 96"])

closed_h = TOP_H + PROP_H + SEL_H + PARTS_CLOSED + BOARD_H + FOOT_H
form = obj("CopilotHudForm", "TCopilotHudForm",
           ["Left = 220", "Top = 120", "BorderStyle = bsToolWindow", "Caption = 'Router copilot'",
            f"ClientHeight = {closed_h}", f"ClientWidth = {W}", f"Color = {BG}", "FormStyle = fsStayOnTop"]
           + font(TEXT),
           [top, prop, sel, parts, board, foot, hidden_edit, timer])

if __name__ == "__main__":
    OUT.write_text("\n".join(form) + "\n", encoding="ascii", newline="\n")
    print(f"wrote {OUT.name}: client {W} x {closed_h} (parts closed), parts open +{PARTS_OPEN - PARTS_CLOSED}")
    print(f"pas constants: PartsClosed = {PARTS_CLOSED}; PartsOpen = {PARTS_OPEN}; "
          f"BtnColor = {BTN}; PrimaryColor = {PRIMARY}; PressColor = {rgb(48, 48, 48)}; "
          f"TextColor = {TEXT}; DimColor = {DIM}; BarWidth = 444")
