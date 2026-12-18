"""List tracks of the board for removal by tools/altium/board_setup.pas RunRemoveTracks (unattended routing run).

    python tools/route/remove.py NET X1 Y1 X2 Y2 [LAYER] [--write] [--add]
    python tools/route/remove.py --nets NET,NET,... [--write]        (all free tracks and vias of whole nets)

Lists every free track of NET that lies completely inside the rectangle (mils, board frame), optionally on one
layer (top / bottom). With --write the lines go to route_session/remove_tracks.txt (--add appends), in the text
form the Altium script compares with: the numbers are copied from the dump text, never reformatted."""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import copilot as cp  # noqa: E402

TRACK = re.compile(r'\{"n":"([^"]*)","l":"([^"]*)","x1":([-\d.Ee]+),"y1":([-\d.Ee]+),"x2":([-\d.Ee]+),"y2":([-\d.Ee]+),"w":([-\d.Ee]+),"c":(\d)\}')


def tracks_in(text: str, net: str, rect, layer: str = "") -> list[tuple]:
    x1, y1, x2, y2 = rect
    out = []
    for m in TRACK.finditer(text):
        n, lay, a, b, c, d, w, comp = m.groups()
        if n != net or comp != "0" or (layer and not lay.lower().startswith(layer.lower())):
            continue
        if all(x1 <= float(v) <= x2 for v in (a, c)) and all(y1 <= float(v) <= y2 for v in (b, d)):
            out.append((lay, a, b, c, d, w))
    return out


VIA = re.compile(r'\{"n":"([^"]*)","x":([-\d.Ee]+),"y":([-\d.Ee]+),"d":([-\d.Ee]+),"h":([-\d.Ee]+),"c":(\d)\}')


def whole_nets(text: str, nets: set[str]) -> list[str]:
    """Every free track and via of these nets, as lines for remove_tracks.txt."""
    lines = [f"|{m.group(2)}|{m.group(3)}|{m.group(4)}|{m.group(5)}|{m.group(6)}|" for m in TRACK.finditer(text)
             if m.group(1) in nets and m.group(8) == "0"]
    lines += [f"|via|{m.group(2)}|{m.group(3)}|" for m in VIA.finditer(text) if m.group(1) in nets and m.group(6) == "0"]
    return lines


def main(argv):
    if argv and argv[0] == "--nets":          # python remove.py --nets A,B,C [--write]: all free copper of whole nets
        text = (cp.SESSION / "board_dump.json").read_text(encoding="utf-8")
        lines = whole_nets(text, set(argv[1].split(",")))
        print(f"{sum(1 for x in lines if not x.startswith('|via|'))} tracks, {sum(1 for x in lines if x.startswith('|via|'))} vias")
        if "--write" in argv:
            (cp.SESSION / "remove_tracks.txt").write_text("".join(x + "\r\n" for x in lines), encoding="ascii", newline="")
            print("written to route_session/remove_tracks.txt")
        return lines

    args = [a for a in argv if not a.startswith("--")]
    net, rect = args[0], tuple(float(v) for v in args[1:5])
    layer = args[5] if len(args) > 5 else ""
    text = (cp.SESSION / "board_dump.json").read_text(encoding="utf-8")
    found = tracks_in(text, net, rect, layer)
    for t in found:
        print(f"{net} {t[0]:13} ({t[1]},{t[2]}) -> ({t[3]},{t[4]})  w {t[5]}")
    if "--write" in argv:
        path = cp.SESSION / "remove_tracks.txt"
        old = path.read_text(encoding="ascii") if "--add" in argv and path.exists() else ""
        path.write_text(old + "".join(f"|{t[0]}|{t[1]}|{t[2]}|{t[3]}|{t[4]}|\r\n" for t in found), encoding="ascii", newline="")
        print(f"{len(found)} line(s) written to {path}")
    return found


if __name__ == "__main__":
    main(sys.argv[1:])
