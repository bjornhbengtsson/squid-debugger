"""Picture of a board region from the bridge dump, with proposals drawn in (design/ROUTING_RUN_PLAN.md stage 0).

For the unattended run: a way to SEE pads, nets, existing copper and a candidate route without Altium.
Same frame as board_dump.json (mils, X right, Y up; the bottom side is NOT mirrored).

    python tools/route/render.py X1 Y1 X2 Y2 OUT.png [--side top|bottom|both] [--scale 4] [--prop P-101 ...]
                                                     [--spec SPEC.json ...] [--nets] [--grid 50]

Colours: Top pads red, Bottom pads blue, through-hole gold; copper on the board in the darker tone of its layer;
proposal copper green (Top) / cyan (Bottom); vias white rings.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge  # noqa: E402

COL = {"Top Layer": (220, 60, 60), "Bottom Layer": (70, 110, 235), "Multi Layer": (215, 175, 40)}
COPPER = {"Top Layer": (150, 30, 30), "Bottom Layer": (40, 60, 160)}
PROP = {"Top Layer": (60, 220, 90), "Bottom Layer": (60, 220, 230)}


def render(dump: dict, rect, out: Path, side: str = "both", scale: float = 4.0, proposals=(), show_nets: bool = True,
           grid: float = 0.0) -> Path:
    x1, y1, x2, y2 = rect
    w, h = int((x2 - x1) * scale), int((y2 - y1) * scale)
    img = Image.new("RGB", (w, h), (18, 18, 22))
    d = ImageDraw.Draw(img, "RGBA")
    try:
        font = ImageFont.truetype("arial.ttf", max(9, int(scale * 3.2)))
    except OSError:
        font = ImageFont.load_default()

    def pt(x, y):
        return (x - x1) * scale, (y2 - y) * scale

    def want(layer):
        return side == "both" or layer == "Multi Layer" or layer.lower().startswith(side)

    if grid:
        gx = (x1 // grid) * grid
        while gx <= x2:
            d.line([pt(gx, y1), pt(gx, y2)], fill=(45, 45, 55), width=1)
            d.text((pt(gx, y2)[0] + 2, 2), f"{gx:.0f}", fill=(110, 110, 130), font=font)
            gx += grid
        gy = (y1 // grid) * grid
        while gy <= y2:
            d.line([pt(x1, gy), pt(x2, gy)], fill=(45, 45, 55), width=1)
            d.text((2, pt(x1, gy)[1] + 1), f"{gy:.0f}", fill=(110, 110, 130), font=font)
            gy += grid

    def seg(o, colour):
        if not want(o["l"]):
            return
        a, b = pt(o["x1"], o["y1"]), pt(o["x2"], o["y2"])
        wd = max(1, int(o["w"] * scale))
        d.line([a, b], fill=colour + (200,), width=wd)
        r = wd / 2
        for c in (a, b):
            d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=colour + (200,))

    def via(v, colour):
        c = pt(v["x"], v["y"])
        r, rh = v["d"] / 2 * scale, v["h"] / 2 * scale
        d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=colour + (230,))
        d.ellipse([c[0] - rh, c[1] - rh, c[0] + rh, c[1] + rh], fill=(18, 18, 22, 255))

    for p in dump.get("pads") or []:
        if not want(p["l"]) or p["x2"] < x1 or p["x1"] > x2 or p["y2"] < y1 or p["y1"] > y2:
            continue
        a, b = pt(p["x1"], p["y2"]), pt(p["x2"], p["y1"])
        col = COL.get(p["l"], (150, 150, 150))
        if p.get("sh") == bridge.ROUND_PAD:
            d.rounded_rectangle([a, b], radius=min(b[0] - a[0], b[1] - a[1]) / 2, fill=col + (150,), outline=col)
        else:
            d.rectangle([a, b], fill=col + (150,), outline=col)
    for o in dump.get("tracks") or []:
        seg(o, COPPER.get(o["l"], (120, 120, 120)))
    for v in dump.get("vias") or []:
        via(v, (170, 170, 170))
    for p in proposals:
        for o in p.get("tracks") or []:
            seg(o, PROP.get(o["l"], (200, 200, 200)))
        for v in p.get("vias") or []:
            via(v, (255, 255, 255))
    for p in dump.get("pads") or []:
        if not want(p["l"]) or p["x2"] < x1 or p["x1"] > x2 or p["y2"] < y1 or p["y1"] > y2:
            continue
        a = pt(p["x1"], p["y2"])
        d.text((a[0] + 1, a[1]), f"{p['d']}-{p['p']}", fill=(255, 255, 255), font=font)
        if show_nets and p.get("n"):
            d.text((a[0] + 1, a[1] + font.size), p["n"][:14], fill=(255, 235, 140), font=font)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def main(argv: list[str]) -> int:
    import copilot as cp
    import waypoints
    if len(argv) < 5:
        print(__doc__)
        return 2
    rect = [float(v) for v in argv[:4]]
    out = Path(argv[4])
    side, scale, grid, props, show_nets = "both", 4.0, 0.0, [], False
    session = cp.SESSION
    dump = bridge.load_dump(session) or {}
    if not dump.get("pads"):                          # copper-only dump: pads from the cache file
        cache = json.loads((session / "pads_cache.json").read_text(encoding="utf-8"))
        dump = dict(dump, pads=cache.get("pads") or [], components=cache.get("components") or [])
    i = 5
    while i < len(argv):
        a = argv[i]
        if a == "--side":
            side = argv[i + 1]; i += 1
        elif a == "--scale":
            scale = float(argv[i + 1]); i += 1
        elif a == "--grid":
            grid = float(argv[i + 1]); i += 1
        elif a == "--nets":
            show_nets = True
        elif a == "--prop":
            props.append(json.loads((session / "proposals" / f"{argv[i + 1]}.json").read_text(encoding="utf-8"))); i += 1
        elif a == "--spec":
            board, constraints, _ = cp.load_inputs()
            board = bridge.board_from_dump(dump) or board
            classes = cp.net_classes(constraints, sorted(board["pads"]))
            props.append(waypoints.build(json.loads(Path(argv[i + 1]).read_text(encoding="utf-8")), board, constraints, classes)); i += 1
        i += 1
    print(render(dump, rect, out, side, scale, props, show_nets, grid))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
