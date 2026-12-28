"""Draw the technical text and labels over the storyboard, stills or motion frames.
  python panels.py storyboard        writes storyboard/titled/ and storyboard/titled.html
"""
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import content

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT.parent / "film/tools/titles/fonts"
W, H, X = 1920, 1080, 96
WHITE, GREY, LINE = (244, 242, 238), (150, 154, 160), (70, 74, 80)
INK = {"amber": (255, 163, 61), "ice": (120, 186, 255), "red": (255, 86, 70)}
ORDER = [s["id"] for s in content.SHOTS]


def font(size, kind="Inter-Regular.otf"):
    return ImageFont.truetype(str(FONTS / kind), size)


BOLD, MONO = "Inter-Bold.otf", "DejaVuSansMono.ttf"


class Pen:
    """Draws at twice the size, so lines come out smooth."""
    def __init__(self):
        self.layers = []
        self.cut(None)

    def cut(self, kind):
        """Finish the current layer and start the next. Layers fade in one after another in the film."""
        if kind:
            self.layers.append((kind, self.im.resize((W, H), Image.LANCZOS)))
        self.im = Image.new("RGBA", (W * 2, H * 2))
        self.d = ImageDraw.Draw(self.im)

    def flat(self):
        out = Image.new("RGBA", (W, H))
        for _, im in self.layers:
            out.alpha_composite(im)
        return out

    def text(self, x, y, s, size, color=WHITE, kind="Inter-Regular.otf", anchor="ls"):
        self.d.text((x * 2, y * 2), s, font=font(size * 2, kind), fill=color, anchor=anchor)

    def width(self, s, size, kind="Inter-Regular.otf"):
        return font(size * 2, kind).getlength(s) / 2

    def line(self, pts, color=LINE, w=1.5):
        self.d.line([(x * 2, y * 2) for x, y in pts], fill=color, width=round(w * 2), joint="curve")

    def rect(self, x0, y0, x1, y1, color):
        self.d.rectangle((x0 * 2, y0 * 2, x1 * 2, y1 * 2), fill=color)

    def dot(self, x, y, r, color):
        self.d.ellipse(((x - r) * 2, (y - r) * 2, (x + r) * 2, (y + r) * 2), fill=color)

    def arrow(self, x, y, dx, dy, color, s=8):
        n = math.hypot(dx, dy)
        dx, dy = dx / n * s, dy / n * s
        self.d.polygon([((x + dx) * 2, (y + dy) * 2), ((x - dx * .7 - dy) * 2, (y - dy * .7 + dx) * 2),
                        ((x - dx * .7 + dy) * 2, (y - dy * .7 - dx) * 2)], fill=color)


def wrap(p, s, size, width):
    """Lines that fit, without a single word left over on the last one."""
    lines = fit(p, s, size, width)
    while len(lines) > 1 and " " not in lines[-1] and width > 300:
        width -= 20
        again = fit(p, s, size, width)
        if len(again) > len(lines):
            break
        lines = again
    return lines


def fit(p, s, size, width):
    out, now = [], ""
    for w in s.split():
        if p.width((now + " " + w).strip(), size) > width:
            out.append(now)
            now = w
        else:
            now = (now + " " + w).strip()
    return [*out, now]


# dark behind the text column, clear over the board
SCRIM = Image.new("L", (W, 1))
SCRIM.putdata([round(235 * min(max((930 - x) / 230, 0), 1)) for x in range(W)])
SCRIM = SCRIM.resize((W, H))


def tag(p, x, y, name, side="R", color=WHITE):
    """A label in clear space with a hairline to the part. side: R or L, with D for below, or (x, y) for the box itself."""
    p.dot(x, y, 4, color)
    w = p.width(name, 24, BOLD) + 20
    if not isinstance(side, str):
        bx, by = side
        p.line([(x, y), (bx + w if bx < x else bx, by)], color, 1.6)
        p.d.rounded_rectangle((bx * 2, (by - 18) * 2, (bx + w) * 2, (by + 18) * 2), 8, fill=(8, 9, 11, 225))
        p.text(bx + 10, by + 9, name, 24, color, BOLD)
        return
    left = "L" in side or x + 34 + w > W - 20
    dy = 34 if "D" in side else -34
    bx = x - 34 - w if left else x + 34
    p.line([(x, y), (bx + w if left else bx, y + dy)], color, 1.6)
    p.d.rounded_rectangle(((bx) * 2, (y + dy - 20) * 2, (bx + w) * 2, (y + dy + 16) * 2), 8, fill=(8, 9, 11, 225))
    p.text(bx + 10, y + dy + 7, name, 24, color, BOLD)


def overlay(entry):
    """All text for one shot, as a Pen whose layers are in reading order. "tag" layers wait for the camera to stop."""
    s = next(s for s in content.SHOTS if s["id"] == entry["shot"])
    p, spots = Pen(), {k: (u * W, (1 - v) * H) for k, (u, v) in entry["spots"].items()}
    if s["id"] == "bus":
        p.text(X, 130, s["title"], 46, WHITE, BOLD)
        p.text(X, 182, s["line"], 28, WHITE)
        p.text(X, 222, s["note"], 24, GREY)
        p.cut("text")
        for n, (name, mcu, what) in s["boards"].items():
            x, y = spots[n]
            for i, (t, size, col, kind) in enumerate(((name, 26, WHITE, BOLD), (mcu, 24, GREY, MONO), (what, 24, INK["ice"], MONO))):
                p.text(x, y + 26 + i * 31, t, size, col, kind, "ms")
            p.cut("tag")
        x, y = spots["DBG"]
        p.text(x, y + 26, "Squid Debugger", 26, INK["amber"], BOLD, "ms")
        p.cut("tag")
        return p
    if s["id"] == "live":                           # closing card
        p.text(X, 540, s["title"], 60, WHITE, BOLD)
        p.cut("text")
        for i, t in enumerate(wrap(p, s["line"], 30, 560)):
            p.text(X, 596 + i * 42, t, 30, INK["amber"])
        p.cut("text")
        return p
    lines = wrap(p, s["line"], 28, 600)
    under = s.get("schematic")                      # a circuit or code below: text goes to the top. Otherwise it is centred
    pitch, drop = (48, 33) if under else (56, 37)
    height = 60 + 40 * len(lines) + 30 + pitch * len(s["rows"]) + (50 if s.get("note") else 0) + (50 if s.get("legend") else 0)
    y = 112 if under else max(150, 540 - height / 2 + 40)
    size = 46
    while p.width(s["title"], size, BOLD) > 640:
        size -= 1
    p.text(X, y, s["title"], size, WHITE, BOLD)
    for t in lines:
        y += 40
        p.text(X, y + 8, t, 28, WHITE)
    p.cut("text")
    y += 46
    for k, v in s["rows"]:
        p.line([(X, y), (X + 620, y)])
        p.text(X, y + drop, k, 24, GREY)
        p.text(X + 200, y + drop, v, 24, WHITE, MONO) if p.width(v, 24, MONO) < 425 else p.text(X + 200, y + drop, v, 21, WHITE, MONO)
        y += pitch
        p.cut("text")
    if s["rows"]:
        p.line([(X, y), (X + 620, y)])
    if s.get("legend"):
        x = X
        for ink, t in s["legend"]:
            p.line([(x, y + 34), (x + 34, y + 34)], INK[ink], 5)
            p.text(x + 46, y + 42, t, 24, WHITE)
            x += 260
        y += 50
    if s.get("note"):
        for t in wrap(p, s["note"], 24, 620):
            y += 38
            p.text(X, y, t, 24, GREY)
    if s.get("chain"):                          # where we are on the power path
        x = X
        for i, name in enumerate(content.CHAIN):
            on = i == s["chain"]
            p.text(x, 1016, name, 22, INK["amber"] if on else GREY, BOLD if on else "Inter-Regular.otf")
            x += p.width(name, 22, BOLD if on else "Inter-Regular.otf") + 18
            if i < len(content.CHAIN) - 1:
                p.arrow(x, 1008, 1, 0, GREY, 6)
                x += 20
    p.cut("text")
    for ref, name, *side in s["tags"]:
        tag(p, *spots[ref], name, *side)
        p.cut("tag")
    for i, name in enumerate(s.get("layers", []), 1):
        x, yy = spots[f"L{i}"]
        p.line([(x, yy), (x - 60, yy)], GREY, 1.6)
        p.text(x - 72, yy + 9, name, 26, INK["amber"] if "SIGNAL" in name else WHITE, BOLD, "rs")
        p.cut("tag")
    return p


if __name__ == "__main__":
    folder = ROOT / sys.argv[1]
    anchors = json.loads((ROOT / "anchors.json").read_text())
    out = folder / "titled"
    out.mkdir(exist_ok=True)
    for pic in sorted(folder.glob("[0-9][0-9].jpg")):
        n = int(pic.stem) - 1 - len(content.OPENING)
        if n < 0:
            Image.open(pic).convert("RGB").resize((W, H), Image.LANCZOS).save(out / pic.name, quality=92)
            continue
        shot = ORDER[n]
        entry = [e for e in anchors.values() if e["shot"] == shot][-1]
        im = Image.open(pic).convert("RGB").resize((W, H), Image.LANCZOS)
        if shot != "bus":
            im.paste((0, 0, 0), (0, 0), SCRIM)
        im.paste(ov := overlay(entry).flat(), (0, 0), ov)
        im.save(out / pic.name, quality=92)
    page = (folder / "index.html").read_text().replace('src="', 'src="titled/')
    (folder / "titled.html").write_text(page)
