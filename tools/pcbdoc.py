"""Read copper geometry straight from an Altium .PcbDoc (binary), without Altium.

    from pcbdoc import load
    b = load("hardware/DebugBoard.PcbDoc")   # {'nets', 'components', 'pads', 'vias', 'tracks'}

Lengths are in mm, in the file's own absolute frame; 'xi' / 'yi' keep Altium's internal units (10000 per mil) so a
script can find the same object again exactly. Layers: 1 Top, 32 Bottom, 74 Multi-Layer (through-hole pads).
Record layouts were worked out on Altium Designer 26.10 files (review of Dec 27 2026); they are not documented by
Altium, so a file from another version can fail on an assert here rather than give wrong numbers silently.
Not read: arcs, fills, regions (teardrops, polygons), plane splits."""
from __future__ import annotations

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cfb import read_cfb, records  # noqa: E402

UNIT_MM = 0.0254 / 10000.0          # one internal unit in mm
TOP, BOTTOM, MULTI = 1, 32, 74
ROUND = 1                           # pad shape code


def _text_records(blob: bytes) -> list[dict]:
    out = []
    for r in records(blob):
        d = {}
        for item in r.rstrip(b"\0").decode("latin-1").split("|"):
            if "=" in item:
                k, v = item.split("=", 1)
                d[k.upper()] = v
        out.append(d)
    return out


def load(path) -> dict:
    fs = read_cfb(str(path))
    nets = [d.get("NAME") for d in _text_records(fs["Nets6/Data"])]
    comps = _text_records(fs["Components6/Data"])

    def net(i):
        return nets[i] if i != 0xFFFF and i < len(nets) else ""

    def des(i):
        return (comps[i].get("SOURCEDESIGNATOR") or "") if i != 0xFFFF and i < len(comps) else ""

    def fp(i):
        return (comps[i].get("PATTERN") or "") if i != 0xFFFF and i < len(comps) else ""

    tracks = []
    b, i = fs["Tracks6/Data"], 0
    while i < len(b):
        assert b[i] == 4, "not a track record"
        n = struct.unpack_from("<I", b, i + 1)[0]
        r = b[i + 5:i + 5 + n]
        i += 5 + n
        layer, _f1, _f2, ni, _pi, ci = struct.unpack_from("<BBBHHH", r, 0)
        x1, y1, x2, y2, w = struct.unpack_from("<iiiii", r, 13)
        tracks.append({"layer": layer, "net": net(ni), "des": des(ci), "x1": x1 * UNIT_MM, "y1": y1 * UNIT_MM,
                       "x2": x2 * UNIT_MM, "y2": y2 * UNIT_MM, "w": w * UNIT_MM,
                       "x1i": x1, "y1i": y1, "x2i": x2, "y2i": y2, "wi": w})
    vias = []
    b, i = fs["Vias6/Data"], 0
    while i < len(b):
        assert b[i] == 3, "not a via record"
        n = struct.unpack_from("<I", b, i + 1)[0]
        r = b[i + 5:i + 5 + n]
        i += 5 + n
        ni = struct.unpack_from("<H", r, 3)[0]
        ci = struct.unpack_from("<H", r, 7)[0]
        x, y, dia, hole = struct.unpack_from("<iiii", r, 13)
        vias.append({"net": net(ni), "des": des(ci), "x": x * UNIT_MM, "y": y * UNIT_MM, "d": dia * UNIT_MM,
                     "h": hole * UNIT_MM, "xi": x, "yi": y})
    pads = []
    b, i = fs["Pads6/Data"], 0
    while i < len(b):
        assert b[i] == 2, "not a pad record"
        i += 1
        subs = []
        for _ in range(6):
            n = struct.unpack_from("<I", b, i)[0]
            subs.append(b[i + 4:i + 4 + n])
            i += 4 + n
        name = subs[0][1:1 + subs[0][0]].decode("latin-1")
        r = subs[4]
        layer = r[0]
        ni = struct.unpack_from("<H", r, 3)[0]
        ci = struct.unpack_from("<H", r, 7)[0]
        x, y, tx, ty, _mx, _my, _bx, _by, hole = struct.unpack_from("<9i", r, 13)
        rot = struct.unpack_from("<d", r, 52)[0]
        pads.append({"des": des(ci), "pad": name, "footprint": fp(ci), "layer": layer, "net": net(ni),
                     "x": x * UNIT_MM, "y": y * UNIT_MM, "sx": tx * UNIT_MM, "sy": ty * UNIT_MM, "rot": rot,
                     "hole": hole * UNIT_MM, "shape": r[49], "xi": x, "yi": y})
    components = {c.get("SOURCEDESIGNATOR") or "": {"footprint": c.get("PATTERN") or "", "layer": c.get("LAYER") or ""}
                  for c in comps}
    return {"nets": nets, "components": components, "pads": pads, "vias": vias, "tracks": tracks}


if __name__ == "__main__":
    board = load(sys.argv[1])
    print({k: len(v) for k, v in board.items()})
