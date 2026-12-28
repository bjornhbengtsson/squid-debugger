# SPDX-License-Identifier: GPL-3.0-or-later
"""Draw titles over finished renders, so changing a word takes seconds and never a rerender.

  python titles.py FILM storyboard      film/storyboard/titled/ and titled.html
  python titles.py FILM stills          film/stills/titled/
  python titles.py FILM motion          film/renders/motion-titled.mp4
  python titles.py FILM final           film/renders/final-titled.mp4

FILM is the film/ folder. The words are in FILM/titles.json. Where each leader line points comes from
FILM/anchors.json, which "film.py titles" writes; run that again after changing timing, camera or anchors.
Needs Pillow; motion and final also need ffmpeg. The layout is the SquidSat film's.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONTS = Path(__file__).resolve().parent / "fonts"
BOLD, PLAIN, MONO = "Inter-Bold.otf", "Inter-Regular.otf", "DejaVuSansMono.ttf"
LEFT = 72                                   # layout is in units of a 1280x720 frame
DRAW, TYPE, FADE = 0.4, 0.9, 0.35           # seconds: leader draws, text types, everything fades out
WHITE = (255, 255, 255)


def smooth(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def load(film):
    text = json.loads((film / "titles.json").read_text(encoding="utf-8"))
    path = film / "anchors.json"
    if not path.is_file():
        sys.exit("anchors.json is missing. Run film.py titles first.")
    data = json.loads(path.read_text(encoding="utf-8"))
    out = []
    for n, t in enumerate(text["titles"], 1):
        label = f"title {n} ({t.get('name', '?')})"
        if t.get("beat") not in data["beats"]:
            sys.exit(f"{label}: no beat {t.get('beat')!r}; there are {', '.join(data['beats'])}")
        if t.get("anchor") and t["anchor"] not in data["anchors"]:
            sys.exit(f"{label}: anchors.json has no {t['anchor']!r}. Run film.py titles again.")
        if (t.get("body") or t.get("data")) and not t.get("source"):
            sys.exit(f"{label}: add a source (paper, datasheet or schematic) for what it says")
        a, z = data["beats"][t["beat"]]
        start, end = a + t.get("start", 0.0), min(a + t["end"], z) if "end" in t else z
        if end - start < DRAW + TYPE + FADE:
            sys.exit(f"{label}: on screen {end - start:.1f} s, too short to read")
        out.append({**t, "from": start, "to": end})
    accent = text.get("accent", "#FFCC94")
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
        sys.exit("accent must look like #FFCC94")
    return out, tuple(int(accent[i:i + 2], 16) for i in (1, 3, 5)), data


def anchor_at(track, fps, t):
    """Position from 0 to 1 across and down, or None when it is behind the camera or out of frame."""
    i = min(max(t * fps, 0), len(track) - 1)
    a, b = track[int(i)], track[min(int(i) + 1, len(track) - 1)]
    if a is None or b is None:
        return a or b
    return [p + (q - p) * (i - int(i)) for p, q in zip(a, b)]


class Painter:
    def __init__(self, size, accent):
        self.size, self.k, self.accent = size, size[0] / 1280, accent
        self.fonts, w = {}, size[0]
        row = Image.new("L", (w, 1))        # dark on the left so white text reads over any render
        row.putdata([round(255 * 0.86 * max(1 - x / (w - 1) / 0.64, 0) ** 0.5) for x in range(w)])
        self.shade = row.resize(size)

    def font(self, name, px):
        key = (name, px)
        if key not in self.fonts:
            self.fonts[key] = ImageFont.truetype(str(FONTS / name), px * self.k)
        return self.fonts[key]

    def lines(self, t):
        """(text, baseline below the rule, size, font, colour, opacity)"""
        out = [(t["name"], -16, 84, BOLD, WHITE, 1.0)]
        y = 42
        if t.get("subtitle"):
            out.append((t["subtitle"], y, 29, BOLD, WHITE, 1.0))
            y += 34
        for s in t.get("body", ()):
            out.append((s, y, 21, PLAIN, WHITE, 0.86))
            y += 27
        y += 8 if t.get("body") else 0
        for s in t.get("data", ()):
            out.append((s, y, 17, MONO, self.accent, 0.95))
            y += 24
        return out, y

    def paint(self, frame, t, now, anchor):
        age, left = now - t["from"], t["to"] - now
        show = smooth(left / FADE)
        if age < 0 or show <= 0:
            return frame
        k, (w, h) = self.k, self.size
        lines, bottom = self.lines(t)
        spot = (anchor[0] * w, anchor[1] * h) if anchor and -0.05 < anchor[0] < 1.05 and -0.05 < anchor[1] < 1.05 else None
        rule = spot[1] if spot else (0.5 * h)
        rule = min(max(rule, 120 * k), h - (bottom + 10) * k)

        fade_in = show * smooth(age / DRAW)
        frame = Image.composite(Image.new("RGB", self.size), frame, self.shade.point(lambda v: round(v * fade_in)))
        layer = Image.new("RGBA", self.size, (*self.accent, 0))
        self._leader(layer, rule, spot, smooth(age / DRAW))
        typed = smooth((age - DRAW / 2) / TYPE) if age < TYPE + DRAW / 2 else 1.0
        for text, dy, px, name, colour, opacity in lines:
            part = Image.new("L", self.size)
            ImageDraw.Draw(part).text((LEFT * k, rule + dy * k), text[:round(len(text) * typed)],
                                      font=self.font(name, px), fill=round(255 * opacity), anchor="ls")
            layer.paste(Image.new("RGBA", self.size, (*colour, 255)), (0, 0), part)
        alpha = layer.getchannel("A").point(lambda v: round(v * show))
        return Image.composite(layer.convert("RGB"), frame, alpha)

    def _leader(self, layer, rule, spot, grown):
        """A rule under the name, then a 45 degree leg to a dot just short of the part."""
        k, s = self.k, 3                    # drawn at 3x and reduced, for clean edges
        if spot:
            end = (spot[0] - 8 * k, spot[1])
            points = [(LEFT * k, rule), (max(end[0] - abs(end[1] - rule), LEFT * k), rule), end]
        else:
            points = [(LEFT * k, rule), ((LEFT + 300) * k, rule)]
        length = [((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5 for a, b in zip(points, points[1:])]
        left_over, path = sum(length) * grown, [points[0]]
        for (a, b), size in zip(zip(points, points[1:]), length):
            f = min(left_over / size, 1) if size else 1
            path.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
            left_over -= size
            if left_over <= 0:
                break
        pad = 6 * k
        x0, x1 = int(min(p[0] for p in path) - pad), int(max(p[0] for p in path) + pad) + 1
        y0, y1 = int(min(p[1] for p in path) - pad), int(max(p[1] for p in path) + pad) + 1
        big = Image.new("L", ((x1 - x0) * s, (y1 - y0) * s))
        d = ImageDraw.Draw(big)
        d.line([((x - x0) * s, (y - y0) * s) for x, y in path], fill=242, width=max(round(1.6 * k * s), 1), joint="curve")
        if spot and grown >= 1:
            x, y, r = (path[-1][0] - x0) * s, (path[-1][1] - y0) * s, 3.4 * k * s
            d.ellipse((x - r, y - r, x + r, y + r), fill=242)
        small = big.resize((x1 - x0, y1 - y0), Image.LANCZOS)
        layer.paste(Image.new("RGBA", small.size, (*self.accent, 255)), (x0, y0), small)


def draw(painter, frame, titles, data, now, still=False):
    for t in titles:
        if t["from"] <= now < t["to"]:
            spot = anchor_at(data["anchors"][t["anchor"]], data["fps"], now) if t.get("anchor") else None
            # a still shows the whole title, not one caught mid-word or fading
            when = min(max(now, t["from"] + DRAW + TYPE), t["to"] - FADE) if still else now
            frame = painter.paint(frame, t, when, spot)
    return frame


def pictures(film, folder, times, titles, accent, data):
    """times: {file name: seconds}"""
    out = film / folder / "titled"
    out.mkdir(parents=True, exist_ok=True)
    painter, done = None, 0
    for name, now in times.items():
        src = film / folder / name
        if not src.is_file():
            continue
        frame = Image.open(src).convert("RGB")
        if painter is None or painter.size != frame.size:
            painter = Painter(frame.size, accent)
        draw(painter, frame, titles, data, now, still=True).save(out / name, quality=90)
        done += 1
    if not done:
        sys.exit(f"nothing rendered in {film / folder} yet")
    print(f"titles: {done} picture(s) in {out}")


def movie(film, stage, titles, accent, data):
    folder, fps = film / "renders" / stage, data["stages"][stage]
    want = round(data["seconds"] * fps)
    files = [folder / f"{i:05d}.png" for i in range(want)]
    missing = [f for f in files if not f.is_file()]
    if missing:
        sys.exit(f"{len(missing)} of {want} frames are missing, first {missing[0].name}")
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg was not found")
    painter = Painter(Image.open(files[0]).size, accent)
    out = folder.with_name(f"{stage}-titled.mp4")
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "{}x{}".format(*painter.size),
           "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", str(out)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as run:
        for i, f in enumerate(files):
            run.stdin.write(draw(painter, Image.open(f).convert("RGB"), titles, data, i / fps).tobytes())
    if run.returncode:
        sys.exit("ffmpeg failed; its message is above")
    print(f"titles: {out}")


def main():
    p = argparse.ArgumentParser(description="Draw titles over finished renders.")
    p.add_argument("film", type=Path)
    p.add_argument("stage", choices=("storyboard", "stills", "motion", "final"))
    a = p.parse_args()
    titles, accent, data = load(a.film)
    if a.stage in ("motion", "final"):
        return movie(a.film, a.stage, titles, accent, data)
    board = {int(n): t for n, t in data["storyboard"].items()}
    if a.stage == "storyboard":
        pictures(a.film, "storyboard", {f"{n:02d}.jpg": t for n, t in board.items()}, titles, accent, data)
        page = a.film / "storyboard" / "index.html"
        if page.is_file():
            html = page.read_text(encoding="utf-8").replace('src="', 'src="titled/')
            page.with_name("titled.html").write_text(html, encoding="utf-8")
    else:
        times = {f"{n:02d}.png": t for n, t in board.items()}
        times.update({f.name: float(f.stem[1:]) for f in (a.film / "stills").glob("t*.png")})
        pictures(a.film, "stills", times, titles, accent, data)


if __name__ == "__main__":
    main()
