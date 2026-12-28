"""Animated schematics for the lower left of a shot. Wires grow out of the symbol, then carry the same current
as the board beside them. One class per circuit; each knows its own story in time.

Coordinates are film pixels (1920 x 1080). Every part and net is from hardware/DebugBoardxxx.SchDoc.
"""
import math
import re
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from panels import BOLD, INK, MONO, WHITE, font

INK = INK | {"white": (226, 229, 233)}                 # white: regulated supplies made on the board
GREY = (178, 182, 188)

WIRE = (120, 125, 132)
X0, Y0, WIDE, HIGH = 80, 430, 740, 560             # the part of the picture a schematic may use


def ease(t, a, b):
    x = min(max((t - a) / (b - a), 0), 1)
    return x * x * (3 - 2 * x)


def mix(a, b, k):
    return tuple(round(p + (q - p) * k) for p, q in zip(a, b))


class Sheet:
    def __init__(self, stay=1.0, top=Y0):
        self.stay = stay                                    # 1, then down to 0 as the drawing goes back into the chip
        self.top, self.high = top, Y0 + HIGH - top
        self.im = Image.new("RGBA", (WIDE * 2, self.high * 2))
        self.hot = Image.new("RGB", (WIDE, self.high))            # what glows, at half size
        self.d, self.g = ImageDraw.Draw(self.im), ImageDraw.Draw(self.hot)

    def at(self, x, y, k=2):
        return (x - X0) * k, (y - self.top) * k

    def line(self, pts, color, w=2.5, alpha=1.0):
        if alpha > 0.01 and len(pts) > 1:
            self.d.line([self.at(*p) for p in pts], fill=(*color, round(255 * alpha)), width=round(w * 2), joint="curve")

    def text(self, x, y, s, size=20, color=WHITE, kind="Inter-Regular.otf", anchor="ls", alpha=1.0):
        if alpha > 0.01:
            size = max(size, 20)
            self.d.text(self.at(x, y), s, font=font(size * 2, kind), fill=(*color, round(255 * alpha)), anchor=anchor)

    def dot(self, x, y, r, color, alpha=1.0):
        if alpha > 0.01:
            a, b = self.at(x, y)
            self.d.ellipse((a - 2 * r, b - 2 * r, a + 2 * r, b + 2 * r), fill=(*color, round(255 * alpha)))

    def wire(self, pts, grow, current=None):
        """grow 0..1 draws it from its first point. current = (ink, strength, pulse travel px, px already behind this wire, fill px).
        The wire fills once, quickly; pulses then follow. strength below 0.3 means live but idle: no pulses."""
        lengths = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
        left, path = sum(lengths) * grow, [pts[0]]
        for (a, b), n in zip(zip(pts, pts[1:]), lengths):
            if left <= 0:
                break
            f = min(left / n, 1)
            path.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
            left -= n
        if grow <= 0:
            return
        self.line(path, WIRE)
        if 0 < grow < 1:                                       # the drawing point is bright
            self.dot(*path[-1], 3.5, WHITE)
        if not current or current[1] < 0.01:
            return
        ink, strength, front, start, fill = current
        run = start
        for (a, b), n in zip(zip(pts, pts[1:]), lengths):      # short pieces, each as bright as the pulse there
            steps = max(1, round(n / 5))
            for i in range(steps):
                here = run + n * (i + 0.5) / steps
                if fill <= here:
                    continue
                u = (front - here) % 190
                pulse = 0.45 + 0.55 * min(u / 12, 1) * math.exp(-u / 55) if strength > 0.3 else 1
                k = strength * min((fill - here) / 14, 1) * pulse
                p, q = ((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f) for f in (i / steps, (i + 1) / steps))
                c = mix(WIRE, mix(INK[ink], (255, 246, 232), max(k - 0.75, 0) * 1.6), min(k * 1.5, 1))
                self.line([p, q], c, 3.4)
                self.g.line([self.at(*p, 1), self.at(*q, 1)], fill=mix((0, 0, 0), INK[ink], k * 0.8), width=4)
            run += n

    def resistor(self, x, y, name, value, k, flat=False, side=1, label=None):
        """Zigzag, 44 long, centred at x, y."""
        if k <= 0:
            return
        z = [(-22, 0), (-18, -7), (-11, 7), (-4, -7), (4, 7), (11, -7), (18, 7), (22, 0)]
        pts = [(x + a, y + b) if flat else (x + b, y + a) for a, b in z]
        # clear the wire underneath, then draw
        a, b = self.at(x, y)
        w, h = (44, 7) if flat else (7, 44)
        self.d.rectangle((a - w, b - h, a + w, b + h), fill=(0, 0, 0, round(255 * k)))
        self.line(pts, WHITE, 2.4, k)
        if flat:
            self.text(x, y - 15, f"{name}  {value}", 19, WHITE, MONO, "ms", k)
        else:
            self.text(x + 16 * side, y - 2, name, 19, WHITE, MONO, "ls" if side > 0 else "rs", k)
            self.text(x + 16 * side, y + 20, value, 19, GREY, MONO, "ls" if side > 0 else "rs", k)

    def ground(self, x, y, k):
        for i, w in enumerate((13, 8, 3)):
            self.line([(x - w, y + i * 5), (x + w, y + i * 5)], WIRE, 2.4, k)

    def chip(self, x0, y0, x1, y1, name, sub, x, at=1.5, above=False):
        """A box that draws itself, then shows its name."""
        c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
        self.wire(c, ease(x, at, at + 0.9) * self.stay)
        if x > at + 0.9:
            self.line(c, (205, 208, 212), 2.8, self.stay)
        k = ease(x, at + 0.7, at + 1.2) * self.stay
        self.text((x0 + x1) / 2, y0 - (34 if sub else 12) if above else y1 + 27, name, 20, WHITE, BOLD, "ms", k)
        if sub:
            self.text((x0 + x1) / 2, y0 - 12 if above else y1 + 49, sub, 18, GREY, anchor="ms", alpha=k)

    def clear(self, x, y, w, h, k):
        a, b = self.at(x, y)
        self.d.rectangle((a - w, b - h, a + w, b + h), fill=(0, 0, 0, round(255 * k)))

    def diode(self, x, y, way, k, name="", kind="", lit=0.0, ink="amber", side=1):
        """way: direction of current, (1,0) right or (0,1) down. kind: "", "tvs" or "led"."""
        if k <= 0:
            return
        dx, dy = way
        p = lambda a, b: (x + a * dx - b * dy, y + a * dy + b * dx)  # noqa: E731
        self.clear(x, y, *((22, 7) if dx else (7, 22)), k)
        c = mix((205, 208, 212), INK[ink], min(lit, 1))
        tri = [p(-11, -11), p(-11, 11), p(11, 0), p(-11, -11)]
        if lit > 0.02:
            self.d.polygon([self.at(*q) for q in tri], fill=(*INK[ink], round(255 * k * min(lit, 1))))
            if kind == "led":
                a, b = self.at(x, y, 1)
                self.g.ellipse((a - 16, b - 16, a + 16, b + 16), fill=mix((0, 0, 0), INK[ink], min(lit, 1)))
        if kind == "led" and lit > 0.5:
            c = (255, 226, 220)                             # so the symbol still reads inside its own glow
        self.line(tri, c, 2.4, k)
        self.line([p(11, -12), p(11, 12)], c, 2.8, k)
        if kind == "tvs":
            self.line([p(11, -12), p(5, -16)], c, 2.4, k)
            self.line([p(11, 12), p(17, 16)], c, 2.4, k)
        if kind == "led":
            for o in (0, 9):
                a, b = p(-2 + o, -17), p(6 + o, -27)
                self.line([a, b], c, 2, k)
        if name:
            if dx:
                self.text(x, y + 36, name, 19, WHITE, MONO, "ms", k)
            else:
                self.text(x + 22 * side, y + 7, name, 19, WHITE, MONO, "ls" if side > 0 else "rs", k)

    def fet(self, x, y, name, on, k):
        """N-channel, gate on the left at (x - 34, y), drain up, source down."""
        if k <= 0:
            return
        c = mix((205, 208, 212), INK["ice"], on)
        self.line([(x - 34, y), (x - 14, y)], WIRE, 2.4, k)
        self.line([(x - 14, y - 17), (x - 14, y + 17)], c, 3, k)
        for a in (-15, 0, 15):
            self.line([(x - 7, y + a - 6), (x - 7, y + a + 6)], c, 3, k)
        self.line([(x - 7, y - 15), (x + 8, y - 15), (x + 8, y - 34)], c, 2.4, k)
        self.line([(x - 7, y + 15), (x + 8, y + 15), (x + 8, y + 34)], c, 2.4, k)
        self.line([(x - 7, y), (x + 8, y), (x + 8, y + 15)], c, 2, k)
        self.text(x + 24, y + 2, name, 19, WHITE, MONO, alpha=k)
        self.text(x + 24, y + 22, "2N7002", 17, GREY, MONO, alpha=k)

    def contact(self, a, b, closed, ink, k, gap=0.55, live=1.0):
        """A switch from a to b. closed 0..1 swings the arm in."""
        t = (1 - closed) * gap
        n = math.dist(a, b)
        u = math.atan2(b[1] - a[1], b[0] - a[0]) - t
        tip = a[0] + n * math.cos(u), a[1] + n * math.sin(u)
        self.line([a, tip], mix((205, 208, 212), INK[ink], closed * live), 4, k)
        for q in (a, b):
            self.dot(*q, 5, WHITE, k)

    def over(self, pic, alpha=1.0):
        box = slice(self.top, self.top + self.high), slice(X0, X0 + WIDE)
        glow = cv2.GaussianBlur(np.asarray(self.hot), (0, 0), 9).astype(np.float32) * 1.5
        a = np.asarray(self.im.resize((WIDE, self.high), Image.BOX)).astype(np.float32)
        k = a[:, :, 3:] / 255 * alpha
        pic[box] = (pic[box] + glow * alpha) * (1 - k) + a[:, :, :3] * k
        return pic


def seconds_of(shot):
    import content
    return next(content.seconds(c) for c in content.SHOTS if c["id"] == shot)


class Mux:
    """U5, 5 V rail. The bench supply sags to 4.40 V and comes back; the chip follows its real thresholds."""
    SECONDS = seconds_of("mux")
    SAG, BACK, FULL = (7.6, 9.0), (11.0, 12.0), (14.6, 15.6)            # down to LOW, up to HOLD, up to HIGH
    LOW, HOLD, HIGH = 4.40, 4.60, 5.00
    FALL, RISE = 4.52, 4.70
    START = 5.4                                                # current begins

    def __init__(self):
        cross = lambda a, b, v0, v1, v: self.solve(a, b, v0, v1, v)  # noqa: E731
        self.to_usb = cross(*self.SAG, self.HIGH, self.LOW, self.FALL)
        self.to_bench = cross(*self.FULL, self.HOLD, self.HIGH, self.RISE)

    @staticmethod
    def solve(a, b, v0, v1, v):
        lo, hi = a, b
        for _ in range(40):
            m = (lo + hi) / 2
            if ((v0 + (v1 - v0) * ease(m, a, b)) - v) * (v1 - v0) < 0:
                lo = m
            else:
                hi = m
        return lo

    def bench(self, x):
        return self.HIGH + (self.LOW - self.HIGH) * ease(x, *self.SAG) + (self.HOLD - self.LOW) * ease(x, *self.BACK) + (self.HIGH - self.HOLD) * ease(x, *self.FULL)

    def on_usb(self, x):
        return self.to_usb <= x < self.to_bench

    def pr1(self, x):
        """R23 8.25k from the jack, R24 10.0k to ground, R25 150k to ST. ST: 10k to 3.3 V when high, 0 V when low."""
        v = self.bench(x)
        if self.on_usb(x):
            return (v / 8.25) / (1 / 8.25 + 1 / 10 + 1 / 150)
        return (v / 8.25 + 3.3 / 160) / (1 / 8.25 + 1 / 10 + 1 / 160)

    def flows(self, x):
        """How much each source feeds the output. Seconds each current has been running, and its strength. None = has not started."""
        k = ease(x, self.START, self.START + 0.5)
        out = 1 - ease(x, self.SECONDS - 1.9, self.SECONDS - 1.5)
        usb = ease(x, self.to_usb, self.to_usb + 0.25) - ease(x, self.to_bench, self.to_bench + 0.25)
        since = x - (self.START if x < self.to_usb else self.to_usb if x < self.to_bench else self.to_bench)
        return {"bench": (1 - usb) * k * out, "usb": usb * k * out, "since": max(since, 0), "run": max(x - self.START, 0), "alive": k * out}

    def draw(self, x):
        stay = 1 - ease(x, self.SECONDS - 1.55, self.SECONDS - 0.85)
        s, f = Sheet(stay), self.flows(x)
        bench, usb, px, fast = f["bench"], f["usb"], 105, 330
        first = x < self.to_usb
        g = lambda a, d=0.7: ease(x, a, a + d) * stay  # noqa: E731
        run, since = f["run"] * px, f["since"]
        fill = f["run"] * fast                                 # both inputs stay live; only the chosen one carries current
        a_in = "amber", max(bench, 0.2 * f["alive"]), run, 0, fill
        b_in = "ice", max(usb, 0.2 * f["alive"]), run, 0, fill
        out = ("ice" if usb > 0.5 else "amber"), max(usb, bench), run, 460, fill if first else 460 + since * fast * 2

        # the chip, drawn first
        c = [(360, 545), (560, 545), (560, 865), (360, 865), (360, 545)]
        s.wire(c, g(1.5, 0.9))
        if x > 2.4:
            s.line(c, (205, 208, 212), 2.8, stay)
        # wires leave the pins
        s.wire([(360, 590), (310, 590)] if x < 3.2 else [(310, 590), (360, 590)], g(2.4, 0.4), (*a_in[:3], 200, fill))
        s.wire([(220, 590), (110, 590)] if x < 3.6 else [(110, 590), (220, 590)], g(2.9, 0.5), a_in)
        s.wire([(360, 830), (110, 830)] if x < 3.4 else [(110, 830), (360, 830)], g(2.5, 0.8), b_in)
        s.wire([(560, 625), (716, 625)], g(2.5, 0.8), out)
        lit = f["alive"] * ease(fill, 380, 440)
        s.wire([(360, 680), (165, 680)], g(2.8))
        s.wire([(165, 590), (165, 680)], g(3.3, 0.4))
        s.wire([(165, 680), (165, 765)], g(3.3, 0.4))
        s.wire([(360, 745), (262, 745)], g(2.8, 0.5))
        s.wire([(560, 745), (668, 745), (668, 690)], g(2.8, 0.7))
        s.wire([(338, 680), (338, 505), (590, 505), (590, 745)], g(3.4, 1.1))
        for p, t in (((165, 590), 3.6), ((165, 680), 3.7), ((338, 680), 3.5), ((590, 745), 4.4)):
            s.dot(*p, 4.5, (205, 208, 212), g(t, 0.2))
        # parts
        k = g(3.0, 0.5)
        if k:
            p, q = s.at(220, 566), s.at(310, 614)
            s.d.rectangle((*p, *q), fill=(0, 0, 0, round(255 * k)), outline=(205, 208, 212, round(255 * k)), width=5)
            s.text(265, 587, "eFUSE", 18, WHITE, BOLD, "ms", k)
            s.text(265, 607, "U15", 17, GREY, MONO, "ms", k)
        s.resistor(165, 636, "R23", "8.25k", g(3.7, 0.4), side=1)
        s.resistor(165, 726, "R24", "10.0k", g(3.9, 0.4), side=-1)
        s.ground(165, 766, g(4.0, 0.3))
        s.resistor(465, 505, "R25", "150k hysteresis", g(4.2, 0.4), flat=True)
        s.resistor(668, 716, "R26", "10k", g(4.1, 0.4), side=1)
        s.text(668, 682, "3.3 V aux", 18, GREY, anchor="ms", alpha=g(4.2, 0.4))

        # inside the chip
        k = g(2.3, 0.5)
        s.text(460, 895, "U5  TPS2121", 21, WHITE, BOLD, "ms", k)
        for name, xx, y, anchor in (("IN1", 370, 583, "ls"), ("PR1", 370, 673, "ls"), ("CP2", 370, 765, "ls"), ("IN2", 370, 823, "ls"),
                                    ("OUT", 552, 652, "rs"), ("ST", 552, 765, "rs")):
            s.text(xx, y, name, 17, GREY, MONO, anchor, k)
        k = g(4.3, 0.5)
        if k:
            s.wire([(360, 590), (470, 590)], k, (*a_in[:3], 250, fill))
            s.wire([(360, 830), (478, 830), (478, 660), (470, 660)], k, (*b_in[:3], 250, fill))
            s.line([(360, 680), (412, 680), (412, 695)], WIRE, 2, k)
            s.line([(360, 745), (412, 745), (412, 730)], WIRE, 2, k)
            s.line([(404, 688), (404, 738), (446, 713), (404, 688)], (205, 208, 212), 2.2, k)
            s.text(409, 707, "+", 16, WHITE, MONO, alpha=k)
            s.text(409, 732, "\u2212", 16, WHITE, MONO, alpha=k)
            for i in range(446, 508, 10):                      # the comparator moves the switch
                s.line([(i, 713), (i + 5, 713)], GREY, 1.8, k)
            for i in range(640, 712, 10):
                s.line([(508, i), (508, i + 5)], GREY, 1.8, k)
            snap = ease(x, self.to_usb, self.to_usb + 0.16) - ease(x, self.to_bench, self.to_bench + 0.16)
            tip = 470, 590 + 70 * snap
            ink = mix(INK["amber"], INK["ice"], snap)
            s.line([(534, 625), tip], mix((205, 208, 212), ink, lit), 4.2, k)
            if lit > 0.02:
                s.g.line([s.at(534, 625, 1), s.at(*tip, 1)], fill=mix((0, 0, 0), ink, 0.7 * lit), width=5)
            s.line([(534, 625), (560, 625)], mix(WIRE, ink, lit), 3.4, k)
            for p in ((470, 590), (470, 660), (534, 625)):
                s.dot(*p, 5, WHITE, k)

        # labels and live values
        k = g(3.5, 0.5)
        s.text(110, 556, "Bench 5 V", 21, INK["amber"], BOLD, alpha=k)
        s.text(110, 862, "USB 5 V", 21, INK["ice"], BOLD, alpha=k)
        s.text(716, 612, "Target 5 V", 21, WHITE, BOLD, "rs", k)
        s.text(254, 751, "2.50 V", 20, WHITE, MONO, "rs", k)
        live = f["alive"]
        v, p = self.bench(x), self.pr1(x)
        low = self.on_usb(x)
        s.text(330, 556, f"{v:.2f} V", 21, INK["red"] if v < self.FALL else INK["amber"], MONO, "rs", live)
        s.text(330, 672, f"{p:.2f} V", 20, INK["red"] if p < 2.5 else WHITE, MONO, "rs", live)
        s.text(604, 772, "ST low" if low else "ST high", 19, INK["ice"] if low else INK["amber"], MONO, "ls", live)
        note = ("Bench supply selected" if x < self.SAG[0] else "Bench supply sagging" if x < self.to_usb else
                "Below 4.52 V: switched to USB" if x < self.BACK[0] + 0.7 else "4.60 V is not enough: stays on USB until 4.70 V" if x < self.to_bench else
                "Above 4.70 V: back on the bench supply")
        s.text(716, 653, "from USB" if low else "from bench", 19, INK["ice"] if low else INK["amber"], MONO, "rs", live)
        s.text(96, 945, note, 26, WHITE, BOLD, alpha=live)
        s.text(96, 974, "Simplified: OV, ILM and SS pins and capacitors not shown", 18, GREY, alpha=k)
        return s


class Circuit:
    """Shared clock and helpers. Drawing runs from 1.5 s to about 4.3 s, then the current starts."""
    START, FOOT, TOP, NETS = 4.6, "", Y0, ()                    # NETS: nets whose copper changes on its own, "name" or "name:layer"

    def __init__(self):
        self.SECONDS = seconds_of(self.shot)

    def tick(self, x):
        self.x, self.run = x, max(x - self.START, 0)
        self.alive = ease(x, self.START, self.START + 0.5) * (1 - ease(x, self.SECONDS - 1.9, self.SECONDS - 1.5))
        self.stay = 1 - ease(x, self.SECONDS - 1.55, self.SECONDS - 0.85)
        return Sheet(self.stay, self.TOP)

    def g(self, a, d=0.6):
        return ease(self.x, a, a + d) * self.stay

    def on(self, a, b=1e9, d=0.25):
        """1 between two times, with soft edges."""
        return ease(self.x, a, a + d) - ease(self.x, b, b + d)

    def cur(self, ink, k=1.0, start=0, since=None, reverse=False):
        """Current for a wire that lies start px down the path. since: when this path opened (default: at the start)."""
        fill = (self.x - (self.START if since is None else since)) * 420
        run = self.run * 105
        return ink, k * self.alive, run, start, fill

    def story(self, s, notes, color=WHITE):
        """notes: (from second, text), the last one that has begun is shown."""
        self.notes = notes
        text = [n for a, n in notes if self.x >= a]
        if text:
            s.text(96, 945, text[-1], 26, color, BOLD, alpha=self.alive)
        s.text(96, 974, self.FOOT, 18, GREY, alpha=self.g(3.6))

    def light(self, x):
        """The board at this moment.
        ink: colour of each path. level: its strength; idle: steady glow without pulses.
        nets: {name: (strength, ink or None)} for copper that differs from the rest of its path. rest: strength outside "keep"."""
        return {}

    def thrown(self, x):
        return 0.0


class Tvs(Circuit):
    """A hot-plug spike stays below D5's breakdown (docs/02 2.7: about 10 V). An ESD or surge spike does not."""
    shot, FOOT = "tvs", "Spike shapes and widths are illustrative"
    PLUG, ESD = (6.9, 5.0), (9.5, 18.0)                         # second, volts above the rail

    def raw(self, x):
        return 5 + sum(v * math.exp(-(x - a) / 0.8) for a, v in (self.PLUG, self.ESD) if x >= a)

    def volts(self, x):
        v = self.raw(x)
        return v if v < 14.4 else 14.4 + (v - 14.4) * 0.17

    def light(self, x):
        k = min(max(self.raw(x) - 14.4, 0) / 3, 1)
        return {"ink": {"a": "amber"}, "nets": {"near": (1, blend("amber", "red", k))}}

    def draw(self, x):
        s = self.tick(x)
        hit = min(max(self.raw(x) - 14.4, 0) / 3, 1) * self.alive
        s.wire([(110, 580), (300, 580)], self.g(1.6), self.cur("red" if hit > 0.05 else "amber"))
        s.wire([(300, 580), (716, 580)], self.g(2.1, 0.8), self.cur("amber", 1, 190))
        s.wire([(300, 580), (300, 720)], self.g(2.4), ("red", hit, self.run * 300, 0, 999))
        s.ground(300, 722, self.g(2.9, 0.3))
        s.dot(300, 580, 4.5, (205, 208, 212), self.g(2.3, 0.2))
        s.diode(300, 650, (0, -1), self.g(2.7), "", "tvs", hit, "red")
        k = self.g(3.0)
        s.text(272, 648, "D5", 20, WHITE, MONO, "rs", k)
        s.text(272, 672, "SMBJ13A", 20, GREY, MONO, "rs", k)
        s.text(110, 556, "Bench 5 V", 21, INK["amber"], BOLD, alpha=k)
        s.text(716, 556, "to eFUSE U15", 21, WHITE, BOLD, "rs", k)
        s.text(110, 612, "TP1", 20, GREY, MONO, alpha=k)
        x0, x1, base, top = 440, 716, 880, 680
        k = self.g(3.4)
        v = lambda volts: base - volts / 24 * (base - top)  # noqa: E731
        s.line([(x0, top - 10), (x0, base), (x1, base)], WIRE, 2, k)
        for i in range(x0, x1, 14):
            s.line([(i, v(14.4)), (i + 6, v(14.4))], INK["red"], 1.6, k)
        s.text(x0 - 8, v(14.4) + 7, "14.4 V", 20, INK["red"], MONO, "rs", k)
        s.text(x0 - 8, v(5) + 7, "5 V", 20, GREY, MONO, "rs", k)
        span, n = 5.0, 139
        when = [x - span + i / (n - 1) * span for i in range(n)]
        px = [(x0 + i * 2, t) for i, t in enumerate(when) if t >= self.START]
        free = [(p, v(self.raw(t))) for p, t in px if self.raw(t) >= 14.4 and t >= self.ESD[0]]
        if free:                                                # what the jack would see without D5
            s.line([(free[0][0], v(14.4)), *free], GREY, 2, self.alive)
            if free[0][0] > x0 + 130:
                s.text(free[0][0] - 10, v(20), "without D5", 20, GREY, anchor="rs", alpha=self.alive * ease(x, self.ESD[0], self.ESD[0] + 0.3))
        s.line([(p, v(self.volts(t))) for p, t in px], INK["amber"], 3, self.alive)
        s.text(x0, 906, "voltage at the jack", 20, GREY, alpha=k)
        s.text(272, 700, "conducting" if hit > 0.05 else "off", 20, INK["red"] if hit > 0.05 else GREY, MONO, "rs", self.alive)
        self.story(s, ((0, "5 V passes, D5 does nothing"), (self.PLUG[0], "Hot-plug spike, about 10 V: D5 stays off"),
                       (self.ESD[0], "ESD or surge above 14.4 V: D5 conducts"), (11.1, "Spike over: D5 turns off by itself")))
        return s


class Efuse(Circuit):
    shot, FOOT = "efuse", "0.30 A load and timing are illustrative. dVdt, FLT, OVCSEL not shown"
    NETS = ("efuselim",)
    SHORT, HOT, TRY, CLEAR, OK = 6.8, 8.6, (9.9, 11.0), 11.6, 12.1
    DROP, RISE = (13.9, 15.0), (16.4, 17.3)

    def volts(self, x):
        return 5 - 1.8 * (ease(x, *self.DROP) - ease(x, *self.RISE))

    def __init__(self):
        super().__init__()
        t = [i / 200 for i in range(2600, 3700)]
        self.uv = next(x for x in t if self.volts(x) < 3.52), next(x for x in t if x > self.RISE[0] and self.volts(x) > 3.84)

    def amps(self, x):
        if self.uv[0] <= x < self.uv[1]:
            return 0.0
        if x < self.SHORT:
            return 0.30
        if x < self.HOT or any(a <= x < a + 0.35 for a in self.TRY):
            return 0.90
        return 0.30 if x >= self.OK else 0.0

    def light(self, x):
        i = self.amps(x)
        ink = "red" if i == 0.9 else "amber"
        return {"ink": {"a": ink}, "level": {"a": float(i > 0), "b": 0}, "idle": {"a": 0.18 * (i == 0), "b": 0.3}, "nets": {"efuselim": (float(i > 0), None)}}

    def draw(self, x):
        s, i = self.tick(x), self.amps(x)
        limit = i == 0.9
        ink, k = ("red" if limit else "amber"), 1.0 if i else 0.0
        s.chip(320, 540, 520, 790, "U15  TPS259621", "", x)
        s.wire([(110, 580), (320, 580)], self.g(2.1), self.cur(ink, max(k, 0.2)))
        s.wire([(520, 580), (716, 580)], self.g(2.1), self.cur(ink, k, 400))
        s.wire([(165, 580), (165, 800)], self.g(2.5, 0.8))
        s.wire([(165, 700), (320, 700)], self.g(2.9))
        s.wire([(520, 690), (600, 690), (600, 790)], self.g(2.5, 0.8))
        for p in ((165, 580), (165, 700)):
            s.dot(*p, 4.5, (205, 208, 212), self.g(3.1, 0.2))
        s.resistor(165, 640, "R61", "220k", self.g(3.2), side=-1)
        s.resistor(165, 752, "R62", "100k", self.g(3.4), side=-1)
        s.ground(165, 802, self.g(3.6, 0.3))
        s.resistor(600, 742, "R63", "1.02k", self.g(3.3), side=1)
        s.ground(600, 792, self.g(3.6, 0.3))
        k2 = self.g(2.6)
        for name, xx, y, an in (("IN", 330, 572, "ls"), ("EN/UVLO", 330, 692, "ls"), ("OUT", 512, 572, "rs"), ("ILM", 512, 682, "rs")):
            s.text(xx, y, name, 17, GREY, MONO, an, k2)
        k3 = self.g(3.8)
        s.wire([(320, 580), (385, 580)], k3, self.cur(ink, max(k, 0.2), 210))
        s.wire([(455, 580), (520, 580)], k3, self.cur(ink, k, 340))
        s.contact((455, 580), (385, 580), 1 - ease(x, self.HOT, self.HOT + .12) + sum(self.on(a, a + 0.35, 0.08) for a in self.TRY) + ease(x, self.OK, self.OK + .12) - self.on(*self.uv, .12), ink, k3 , 0.5, self.alive)
        s.text(110, 556, "Bench 5 V", 21, INK["amber"], BOLD, alpha=self.g(3.0))
        s.text(716, 556, "to mux U5", 21, WHITE, BOLD, "rs", self.g(3.0))
        v = self.volts(x)
        low = self.uv[0] <= x < self.uv[1]
        s.text(110, 530, f"{v:.2f} V", 22, INK["red"] if v < 3.84 else INK["amber"], MONO, "ls", self.alive)
        shorted = self.SHORT <= x < self.CLEAR
        s.text(716, 622, f"{i:.2f} A", 28, INK["red"] if i != 0.3 else INK["amber"], MONO, "rs", self.alive)
        s.text(716, 652, "output shorted" if shorted else "load", 18, INK["red"] if shorted else GREY, anchor="rs", alpha=self.alive)
        s.text(306, 730, f"{v / 3.2:.2f} V", 20, INK["red"] if low else WHITE, MONO, "rs", self.alive)
        s.text(306, 756, "on > 1.20 V", 20, GREY, anchor="rs", alpha=self.alive)
        s.text(306, 780, "off < 1.10 V", 20, GREY, anchor="rs", alpha=self.alive)
        s.text(420, 640, "limiting" if limit else "undervolt." if low else "off, cooling" if i == 0 else "on", 20, INK["red"] if limit or i == 0 else INK["amber"], MONO, "ms", self.alive)
        self.story(s, ((0, "Normal load passes"), (self.SHORT, "Short circuit: held at 0.90 A"), (self.HOT, "Too hot: output off"),
                       (self.TRY[0], "Retries every 95 ms while shorted"), (self.OK, "Short removed: recovers by itself"),
                       (self.uv[0], "Input below 3.52 V: output off"), (self.uv[1], "Input above 3.84 V: output on again")))
        return s


class Aux(Circuit):
    shot, FOOT = "aux", "Capacitors not shown"
    NETS = ("auxoff", "aux12", "auxusb", "auxvaux")
    ARRIVE, LEAVE = 7.4, 10.8
    ROWS = (("3.3 V", 545), ("5 V", 600), ("5 V RF", 655), ("12 V", 710), ("USB", 765))

    def light(self, x):
        self.x = x
        big = self.on(self.ARRIVE, self.LEAVE)
        src = blend("ice", "amber", big)
        return {"ink": {"a": "white", "b": "white"}, "nets": {"auxoff": (0, None), "aux12": (big, "amber"), "auxusb": (1 - 0.75 * big, "ice"), "auxvaux": (1, src)}}

    def draw(self, x):
        s = self.tick(x)
        big = self.on(self.ARRIVE, self.LEAVE)
        bus = 300
        for n, (name, y) in enumerate(self.ROWS):
            live = {"12 V": big, "USB": 1.0}.get(name, 0.0)
            flow = {"12 V": big, "USB": 1 - big}.get(name, 0.0)
            ink = "ice" if name == "USB" else "amber"
            s.wire([(170, y), (226, y)], self.g(1.6 + 0.1 * n), self.cur(ink, max(flow, 0.2 * live), 0, self.ARRIVE if name == "12 V" else None))
            s.wire([(226, y), (bus, y)], self.g(1.9 + 0.1 * n), self.cur(ink, flow, 56, self.ARRIVE if name == "12 V" else None))
            s.diode(226, y, (1, 0), self.g(2.4 + 0.1 * n), "", "", flow * self.alive, ink)
            s.text(160, y + 7, name, 20, mix(GREY, INK[ink], live * self.alive), BOLD, "rs", self.g(2.2))
        for name, y in (("D8", 578), ("D9", 688), ("D10", 743)):
            s.text(226, y, name, 17, GREY, MONO, "ms", self.g(3.0))
        ink = "amber" if big > 0.5 else "ice"
        s.wire([(bus, 545), (bus, 655)], self.g(2.3))
        s.wire([(bus, 765), (bus, 710)], self.g(2.3), self.cur("ice", 1 - big, 130))
        s.wire([(bus, 710), (bus, 655)], self.g(2.3), self.cur(ink, 1, 185))
        s.wire([(bus, 655), (380, 655)], self.g(2.7), self.cur(ink, 1, 240))
        for _, y in self.ROWS[1:4]:
            s.dot(bus, y, 4, (205, 208, 212), self.g(2.9, 0.2))
        s.chip(380, 610, 500, 700, "U9  LDO", "", x, 2.0)
        s.text(440, 663, "3.3 V", 21, WHITE, MONO, "ms", self.g(3.0))
        s.wire([(500, 655), (716, 655)], self.g(2.9), self.cur("white", 1, 400))
        s.wire([(570, 655), (570, 830)], self.g(3.1), self.cur("white", 1, 470))
        s.wire([(570, 790), (716, 790)], self.g(3.4), self.cur("white", 1, 600))
        s.dot(570, 655, 4.5, (205, 208, 212), self.g(3.2, 0.2))
        s.dot(570, 790, 4.5, (205, 208, 212), self.g(3.5, 0.2))
        s.resistor(570, 722, "R13", "2.00k", self.g(3.5))
        s.wire([(570, 830), (570, 880)], self.g(3.4))
        s.diode(570, 842, (0, -1), self.g(3.7), "", "tvs", 0.6 * self.alive, "white")
        s.text(596, 850, "U10 LM4040", 18, GREY, MONO, alpha=self.g(3.8))
        s.ground(570, 882, self.g(3.7))
        k = self.g(3.6)
        s.text(716, 641, "3.3 V aux", 20, WHITE, BOLD, "rs", k)
        s.text(716, 776, "2.50 V ref", 20, WHITE, BOLD, "rs", k)
        s.text(340, 640, "VAUX", 18, GREY, MONO, "ms", k)
        s.text(716, 683, "always on", 18, WHITE, MONO, "rs", self.alive)
        self.story(s, ((0, "USB alone powers the control logic"), (self.ARRIVE, "12 V arrives: the highest input takes over"),
                       (self.LEAVE, "12 V removed: USB carries on, no interruption")))
        return s


class Usb(Circuit):
    shot, FOOT = "usb", "Load is illustrative. Thermal cycling, capacitors and L1 not shown"
    NETS = ("usbbuck",)
    SHORT, CLEAR = 7.4, 11.0

    def bad(self):
        return self.on(self.SHORT, self.CLEAR, 0.15)

    def light(self, x):
        self.x = x
        bad = self.bad()
        return {"ink": {"a": blend("ice", "red", bad), "b": "red"}, "level": {"b": 0}, "idle": {"b": 0.3 * bad}, "nets": {"usbbuck": (1 - bad, "ice")}, "D1": bad}

    def draw(self, x):
        s, bad = self.tick(x), self.bad()
        ink = "red" if bad > 0.5 else "ice"
        s.chip(250, 545, 390, 820, "U4  MIC2544", "", x)
        s.wire([(110, 580), (250, 580)], self.g(2.1), self.cur(ink))
        s.wire([(390, 580), (716, 580)], self.g(2.1, 0.8), self.cur(ink, 1, 280))
        s.wire([(150, 580), (150, 790), (250, 790)], self.g(2.5, 0.9), self.cur("red", bad, 0, self.SHORT))
        s.wire([(390, 740), (440, 740), (440, 850)], self.g(2.5, 0.8))
        s.wire([(500, 580), (500, 700), (540, 700)], self.g(2.8), self.cur("ice", 1 - bad, 390))
        s.chip(540, 660, 640, 740, "U13  buck", "", x, 2.2)
        s.wire([(640, 700), (716, 700)], self.g(3.1), self.cur("ice", 1 - bad, 650))
        s.wire([(250, 580), (390, 580)], self.g(3.4), self.cur(ink, 1, 140))
        for p in ((150, 580), (500, 580)):
            s.dot(*p, 4.5, (205, 208, 212), self.g(3.2, 0.2))
        s.resistor(150, 645, "R3", "261", self.g(3.3), side=-1)
        s.diode(150, 732, (0, 1), self.g(3.5), "D1", "led", bad * self.alive, "red", side=-1)
        s.resistor(440, 796, "R5", "576", self.g(3.4))
        s.ground(440, 852, self.g(3.6, 0.3))
        k = self.g(3.0)
        for name, xx, y, an in (("IN", 260, 572, "ls"), ("FLG", 260, 782, "ls"), ("OUT", 382, 572, "rs"), ("ILIM", 382, 732, "rs")):
            s.text(xx, y, name, 17, GREY, MONO, an, k)
        s.text(590, 707, "3.3 V", 20, WHITE, MONO, "ms", self.g(3.2))
        s.text(110, 556, "USB 5 V", 21, INK["ice"], BOLD, alpha=k)
        s.text(716, 566, "to 5 V mux", 20, WHITE, BOLD, "rs", k)
        s.text(716, 640, "to 3.3 V mux", 20, WHITE, BOLD, "rs", k)
        s.text(320, 640, "0.40 A" if bad > 0.5 else "0.25 A", 25, INK[ink], MONO, "ms", self.alive)
        s.text(320, 668, "limiting" if bad > 0.5 else "load", 18, INK["red"] if bad > 0.5 else GREY, anchor="ms", alpha=self.alive)
        s.text(240, 818, "low" if bad > 0.5 else "open", 18, INK["red"] if bad > 0.5 else GREY, MONO, "rs", self.alive)
        self.story(s, ((0, "USB feeds the 5 V and 3.3 V rails"), (self.SHORT, "5 V rail shorted: held at 0.40 A, D1 lights"),
                       (self.CLEAR, "Short removed: D1 off, normal load again")))
        return s


class Ovp(Circuit):
    shot, FOOT = "ovp", "5 V bench input shown, USB not connected. Typical thresholds"
    NETS = ("muxnet",)
    UP, DOWN = (7.0, 9.0), (11.0, 12.8)

    def volts(self, x):
        return 5.0 + 1.0 * (ease(x, *self.UP) - ease(x, *self.DOWN))

    def __init__(self):
        super().__init__()
        t = [i / 200 for i in range(1000, 2800)]
        bad = [x for x in t if self.volts(x) / 5.42 > 1.06]
        self.trip = bad[0]
        self.back = next(x for x in t if x > self.DOWN[0] and self.volts(x) / 5.42 < 1.04)      # 1.04 V falling

    def light(self, x):
        self.x = x
        look = 0.22 + 0.78 * (1 - self.on(self.UP[0] - 0.4))                    # the other rails step back
        return {"ink": {"a": "amber"}, "keep": ("muxnet", look), "nets": {"muxnet": (1 - self.on(self.trip, self.back, 0.12), None)}, "level": {"b": 0}, "idle": {"b": 0.25}}

    def draw(self, x):
        s = self.tick(x)
        v, ov = self.volts(x), self.volts(x) / 5.42
        off = self.on(self.trip, self.back, 0.12)
        s.chip(370, 540, 580, 830, "U5  TPS2121", "", x)
        s.wire([(110, 580), (220, 580)], self.g(2.1), self.cur("amber", max(1 - off, 0.2)))
        s.wire([(310, 580), (370, 580)], self.g(2.3), self.cur("amber", max(1 - off, 0.2), 200))
        s.chip(220, 556, 310, 604, "", "", x, 2.0)
        s.text(265, 587, "eFUSE", 18, WHITE, BOLD, "ms", self.g(2.9))
        s.wire([(160, 580), (160, 830)], self.g(2.5, 0.8))
        s.wire([(160, 710), (370, 710)], self.g(2.8), self.cur("ice", 0.25))
        s.wire([(580, 580), (716, 580)], self.g(2.3), self.cur("amber", 1 - off, 480))
        for p in ((160, 580), (160, 710)):
            s.dot(*p, 4.5, (205, 208, 212), self.g(3.1, 0.2))
        s.resistor(160, 645, "R29", "44.2k", self.g(3.2))
        s.resistor(160, 772, "R30", "10.0k", self.g(3.4))
        s.ground(160, 832, self.g(3.6, 0.3))
        k = self.g(2.7)
        for name, xx, y, an in (("IN1", 380, 572, "ls"), ("OV1", 380, 702, "ls"), ("OUT", 572, 572, "rs")):
            s.text(xx, y, name, 17, GREY, MONO, an, k)
        k = self.g(3.7)
        s.wire([(370, 580), (440, 580)], k, self.cur("amber", max(1 - off, 0.2), 290))
        s.wire([(510, 580), (580, 580)], k, self.cur("amber", 1 - off, 420))
        s.contact((510, 580), (440, 580), 1 - off, "amber", k, 0.5, self.alive)
        s.line([(370, 710), (426, 710)], WIRE, 2, k)
        s.line([(400, 760), (426, 760)], WIRE, 2, k)
        s.line([(426, 692), (426, 778), (490, 735), (426, 692)], (205, 208, 212), 2.4, k)
        s.text(432, 717, "+", 18, WHITE, MONO, alpha=k)
        s.text(432, 766, "\u2212", 18, WHITE, MONO, alpha=k)
        s.text(395, 804, "1.06 V", 18, WHITE, MONO, "ls", k)
        for y in range(612, 730, 11):
            s.line([(520, y), (520, y + 6)], INK["red"] if off > 0.5 else GREY, 2, k)
        s.line([(490, 735), (520, 735)], INK["red"] if off > 0.5 else GREY, 2, k)
        s.text(110, 556, "Bench 5 V", 21, INK["amber"], BOLD, alpha=self.g(3.0))
        s.text(716, 566, "Target", 21, WHITE, BOLD, "rs", self.g(3.0))
        hot = off > 0.5
        s.text(110, 526, f"{v:.2f} V", 26, INK["red"] if hot else INK["amber"], MONO, "ls", self.alive)
        s.text(350, 742, f"{ov:.2f} V", 21, INK["red"] if hot else WHITE, MONO, "rs", self.alive)
        s.text(716, 612, "off" if hot else "on", 21, INK["red"] if hot else INK["amber"], MONO, "rs", self.alive)
        self.story(s, ((0, "OV1 sits at 0.92 V, below the 1.06 V limit"), (self.UP[0], "Bench supply turned up too far"),
                       (self.trip, "Above 5.75 V: input disconnected"), (self.back, "Back below the limit: input reconnects")))
        return s


class Rail(Circuit):
    """One DIS line: pulled up = rail off. The Pico pulls it down through Q2; the DIP switch does the same by hand."""
    shot, FOOT, ACT = "rail", "5 V rail shown, the other three are the same", 7.4
    NETS = ("muxnet", "dis5:b", "en5:b", "enoff:b")
    NOTES = ("Pico absent or GP17 low: DIS high, rail off", "GP17 high: Q2 pulls DIS low, rail on")

    def light(self, x):
        self.x = x
        k = self.on(self.ACT)
        en = {"en5:b": (k, None), "enoff:b": (0, None)} if self.shot == "rail" else {}
        return {"ink": {"a": "amber"}, "keep": ("muxnet", 0), "nets": {"muxnet": (k, None), "dis5:b": (1 - k, None), **en}}

    def driver(self, s, k):
        go = self.on(self.ACT)
        s.wire([(100, 740), (238, 740)], self.g(1.8), self.cur("ice", go, 0, self.ACT))
        s.wire([(238, 740), (274, 740)], self.g(2.2), self.cur("ice", go, 138, self.ACT))
        s.wire([(238, 740), (238, 850)], self.g(2.4))
        s.dot(238, 740, 4.5, (205, 208, 212), self.g(2.6, 0.2))
        s.resistor(170, 740, "R42", "100", self.g(2.8), flat=True)
        s.resistor(238, 800, "R43", "100k", self.g(3.0), side=-1)
        s.ground(238, 852, self.g(3.2, 0.3))
        s.fet(300, 740, "Q2", go * self.alive, self.g(2.3))
        s.wire([(308, 706), (308, 630)], self.g(2.6), None)
        s.wire([(308, 774), (308, 850)], self.g(2.6))
        s.ground(308, 852, self.g(3.2, 0.3))
        s.text(100, 692, "GP17", 20, INK["ice"], BOLD, alpha=self.g(3.0))
        s.text(100, 776, "EN high" if go > 0.5 else "EN low", 19, INK["ice"] if go > 0.5 else GREY, MONO, alpha=self.alive)

    def draw(self, x):
        s = self.tick(x)
        go = self.on(self.ACT)
        self.driver(s, go)
        high = self.cur("ice", 1 - go)
        s.wire([(308, 520), (308, 630)], self.g(2.2), high)
        s.wire([(308, 630), (430, 630)], self.g(2.6), (*high[:3], 122, high[4]))
        s.wire([(430, 630), (430, 600), (560, 600)], self.g(2.8), (*high[:3], 200, high[4]))
        s.wire([(430, 630), (430, 660), (560, 660)], self.g(2.8), (*high[:3], 200, high[4]))
        s.dot(308, 630, 4.5, (205, 208, 212), self.g(2.8, 0.2))
        s.dot(430, 630, 4.5, (205, 208, 212), self.g(2.9, 0.2))
        s.resistor(308, 575, "R41", "4.7k", self.g(3.0), side=-1)
        s.text(308, 508, "3.3 V aux", 18, GREY, anchor="ms", alpha=self.g(3.1))
        for y in (600, 660):
            s.diode(490, y, (1, 0), self.g(3.2), "", "", (1 - go) * self.alive, "ice")
        s.text(490, 637, "D14", 17, GREY, MONO, "ms", self.g(3.3))
        s.chip(560, 560, 690, 800, "U5  TPS2121", "", x, 1.7)
        k = self.g(2.9)
        for name, y in (("OV1", 592), ("OV2", 652), ("IN1", 742)):
            s.text(568, y, name, 17, GREY, MONO, "ls", k)
        s.text(682, 742, "OUT", 17, GREY, MONO, "rs", k)
        since = self.ACT + 0.2
        s.wire([(430, 750), (560, 750)], self.g(2.8), self.cur("amber", max(go, 0.2)))
        s.wire([(560, 750), (596, 750)], self.g(3.4), self.cur("amber", max(go, 0.2), 130))
        s.wire([(652, 750), (690, 750)], self.g(3.4), self.cur("amber", go, 0, since))
        s.wire([(690, 750), (760, 750)], self.g(3.0), self.cur("amber", go, 40, since))
        s.contact((652, 750), (596, 750), go * self.alive if x > self.ACT else 0, "amber", self.g(3.5), 0.55)
        s.text(430, 786, "5 V in", 19, INK["amber"], BOLD, alpha=self.g(3.2))
        s.text(774, 734, "Target", 20, WHITE, BOLD, "rs", self.g(3.2))
        s.text(774, 780, "on" if go > 0.5 else "off", 20, INK["amber"] if go > 0.5 else GREY, MONO, "rs", self.alive)
        s.text(322, 655, "DIS low" if go > 0.5 else "DIS high", 19, GREY if go > 0.5 else INK["ice"], MONO, alpha=self.alive)
        self.story(s, ((0, self.NOTES[0]), (self.ACT, self.NOTES[1])))
        return s


class Dip(Rail):
    shot, ACT, NETS = "dip", 7.0, ("muxnet", "dis5:b")
    NOTES = ("Default: DIS high, rail off", "SW1 position 2 closed: DIS low, rail on")

    def thrown(self, x):
        return ease(x, self.ACT, self.ACT + 0.25)

    def driver(self, s, k):
        go = self.on(self.ACT)
        s.wire([(308, 630), (308, 712)], self.g(2.6))
        s.wire([(308, 790), (308, 850)], self.g(2.6))
        s.ground(308, 852, self.g(3.2, 0.3))
        s.contact((308, 790), (308, 712), go, "ice", self.g(2.8), 0.5)
        s.text(262, 746, "SW1", 20, WHITE, BOLD, "rs", self.g(3.0))
        s.text(262, 770, "position 2", 18, GREY, anchor="rs", alpha=self.g(3.0))
        s.text(262, 796, "ON" if go > 0.5 else "OFF", 20, INK["ice"] if go > 0.5 else GREY, MONO, "rs", self.alive)


class Adc(Circuit):
    shot, FOOT = "adc", "5 V rail shown. 5 V RF is not measured"
    NETS = ("muxnet", "adc5:b")
    RISE, SWAP = (4.8, 7.2), 9.4

    def light(self, x):
        self.x = x
        k = ease(x, *self.RISE)
        return {"ink": {"a": blend("amber", "ice", self.on(self.SWAP))}, "keep": ("muxnet", 0), "keep_b": ("adc5:b", 0), "level": {"a": k, "b": k}}

    def draw(self, x):
        s = self.tick(x)
        v = 5.0 * ease(x, *self.RISE)
        up, usb = min(v / 5, 1), self.on(self.SWAP)
        s.chip(470, 540, 716, 830, "U1  Raspberry Pi Pico", "", x)
        s.wire([(110, 580), (210, 580), (210, 780)], self.g(2.0, 0.9), self.cur("ice" if usb > 0.5 else "amber", up))
        s.wire([(210, 670), (470, 670)], self.g(2.6), self.cur("ice", up, 190))
        s.wire([(470, 760), (420, 760), (420, 860), (110, 860)], self.g(2.4, 1.0), None)
        if self.alive > 0.01:
            s.wire([(110, 860), (420, 860), (420, 760), (470, 760)], 1, self.cur("ice" if usb > 0.5 else "amber", 0.28 if usb > 0.5 else 0.8))
        s.dot(210, 670, 4.5, (205, 208, 212), self.g(2.9, 0.2))
        s.resistor(210, 625, "R52", "100k", self.g(3.0))
        s.resistor(210, 726, "R53", "100k", self.g(3.2))
        s.ground(210, 782, self.g(3.4, 0.3))
        s.resistor(260, 860, "R57", "100k", self.g(3.3), flat=True)
        k = self.g(2.8)
        s.text(480, 662, "GP27 ADC", 17, GREY, MONO, alpha=k)
        s.text(480, 752, "GP15", 17, GREY, MONO, alpha=k)
        s.text(110, 556, "Target 5 V", 21, INK["ice" if usb > 0.5 else "amber"], BOLD, alpha=k)
        s.text(110, 896, "ST from mux U5", 20, WHITE, BOLD, alpha=k)
        s.text(460, 655, f"{v / 2:.2f} V", 22, INK["ice"], MONO, "rs", self.alive)
        s.text(110, 612, f"{v:.2f} V", 20, INK["ice" if usb > 0.5 else "amber"], MONO, "ls", self.alive)
        # what the firmware works out
        s.text(593, 588, "\u00d7 2.0", 20, GREY, MONO, "ms", self.alive)
        s.text(593, 628, f"{v:.2f} V", 32, WHITE, MONO, "ms", self.alive)
        s.text(593, 718, "rail good" if v > 4.5 else "rising", 20, WHITE if v > 4.5 else GREY, MONO, "ms", self.alive)
        s.text(593, 802, "source USB" if usb > 0.5 else "source bench", 21, INK["ice"] if usb > 0.5 else INK["amber"], MONO, "ms", self.alive)
        s.text(400, 896, "low" if usb > 0.5 else "high", 20, INK["ice"] if usb > 0.5 else INK["amber"], MONO, "rs", self.alive)
        self.story(s, ((0, "Rail rises: the Pico reads half of it"), (self.RISE[1], "5 V confirmed"),
                       (self.SWAP, "Mux switched: ST low tells the Pico it is on USB")))
        return s


class Can(Circuit):
    shot, FOOT, MUTE = "can", "Bus waveform is illustrative. SHDN, INT and RST lines not shown", 9.4
    BITS = "0110100110010110100101101"

    NETS = ("cantx:b", "canback:b", "cans:b")

    def light(self, x):
        self.x = x
        mute = self.on(self.MUTE)
        return {"nets": {"cantx:b": (1 - mute, None), "cans:b": (mute, None)}, "back": ("canback:b", x >= self.MUTE)}

    def draw(self, x):
        s = self.tick(x)
        mute = self.on(self.MUTE)
        listen = mute > 0.5
        s.chip(100, 550, 200, 740, "U1  Pico", "", x, above=True)
        s.chip(330, 550, 440, 740, "U6  MCP2515", "controller", x, 1.7, above=True)
        s.chip(560, 550, 650, 740, "U2  TCAN330G", "transceiver", x, 1.9, above=True)
        for i, name in enumerate(("SCK", "MOSI", "MISO", "CS")):
            y = 580 + 45 * i
            back = name == "MISO"
            pts = [(330, y), (200, y)] if back else [(200, y), (330, y)]
            on = 1.0 if name == "SCK" else (1.0 if back == listen else 0.2)
            s.wire(pts, self.g(2.3 + 0.1 * i), self.cur("ice", on, 300 if back else 0))
            s.text(265, y - 7, name, 17, GREY, MONO, "ms", self.g(3.0))
        s.wire([(440, 600), (560, 600)], self.g(2.6), self.cur("ice", 0.0 if listen else 1.0, 250))
        s.wire([(560, 690), (440, 690)], self.g(2.7), self.cur("ice", 1.0, 100))
        s.text(500, 592, "TX", 17, GREY, MONO, "ms", self.g(3.0))
        s.text(500, 682, "RX", 17, GREY, MONO, "ms", self.g(3.0))
        for y, name in ((600, "CAN_H"), (690, "CAN_L")):
            s.wire([(760, y), (650, y)] if listen else [(650, y), (760, y)], self.g(2.8), self.cur("ice", 1.0, 0 if listen else 400))
            s.text(760, y - 9, name, 18, WHITE, MONO, "rs", self.g(3.1))
        s.wire([(150, 740), (150, 810), (605, 810), (605, 740)], self.g(2.9, 0.9), self.cur("ice", mute, 0, self.MUTE))
        s.text(378, 800, "GP6 silent", 18, GREY, MONO, "ms", self.g(3.6))
        s.text(620, 816, "high" if listen else "low", 19, INK["ice"] if listen else GREY, MONO, alpha=self.alive)
        s.text(385, 650, "Y1", 18, WHITE, MONO, "ms", self.g(3.3))
        s.text(385, 674, "16 MHz", 17, GREY, MONO, "ms", self.g(3.3))
        # the pair on the bus: apart = 0 (dominant), together = 1 (recessive)
        x0, x1 = 420, 760
        hi, lo = [], []
        for i in range(0, x1 - x0, 2):
            f = (self.run * 60 + i) / 26
            n = int(f)
            a, b = (float(self.BITS[m % len(self.BITS)] == "0") for m in (n - 1, n))
            k = a + (b - a) * min((f - n) * 6, 1)
            hi.append((x0 + i, 878 - 16 * k))
            lo.append((x0 + i, 878 + 16 * k))
        s.line(hi, INK["ice"], 2.4, self.alive)
        s.line(lo, WHITE, 2.4, self.alive)
        s.text(406, 884, "CAN_H, CAN_L on the bus", 18, GREY, anchor="rs", alpha=self.alive)
        self.story(s, ((0, "Joins the bus as a node: sends and receives"), (self.MUTE, "Silent mode: listens, transmits nothing")))
        return s


class Led(Circuit):
    shot, FOOT = "led", "Traffic shown is illustrative"
    FAULT, TALK = (7.1, 9.7), (9.9, 12.6)
    NETS = ("ledd1",)
    TX, RX = "1101001011100101101", "1011100100110111001"

    def bit(self, bits, x, go):
        if not go[0] <= x < go[1]:
            return 1.0
        return float(bits[int((x - go[0]) * 6) % len(bits)])

    def states(self, x):
        return (self.on(*self.FAULT, 0.1), self.bit(self.TX, x, self.TALK), self.bit(self.RX, x, self.TALK))

    def light(self, x):
        self.x = x
        d1, d2, d3 = self.states(x)
        return {"ink": {"a": "ice"}, "level": {"a": 0}, "idle": {"a": 0.18}, "nets": {"ledd1": (6 * d1, "red")}, "D1": d1, "D2": d2, "D3": d3}

    def draw(self, x):
        s = self.tick(x)
        d = self.states(x)
        rows = ((575, "USB 5 V", "R3", "261", "D1", "FAULT"), (700, "UART TX", "R6", "2.2k", "D2", "TX"), (825, "UART RX", "R7", "2.2k", "D3", "RX"))
        for i, (y, src, r, val, led, what) in enumerate(rows):
            on, ink = d[i], "red" if i == 0 else "ice"
            t = 1.6 + 0.3 * i
            s.wire([(110, y), (430, y)], self.g(t, 0.8), self.cur(ink, on))
            s.wire([(430, y), (540, y)], self.g(t + 0.6), self.cur(ink, on, 320))
            s.resistor(270, y, r, val, self.g(t + 1.2), flat=True)
            s.diode(430, y, (1, 0), self.g(t + 1.3), "", "led", on * self.alive, "red")
            s.text(430, y + 38, led, 20, WHITE, BOLD, "ms", self.g(t + 1.4))
            s.text(110, y - 15, src, 20, WHITE, BOLD, alpha=self.g(t + 0.7))
            if i:
                s.wire([(540, y), (540, y + 20)], self.g(t + 1.0))
                s.ground(540, y + 22, self.g(t + 1.2, 0.3))
                trace = []
                for j in range(0, 170, 2):
                    b = self.bit((self.TX, self.RX)[i - 1], x - (170 - j) / 170 * 1.8, (self.TALK, self.TALK)[i - 1])
                    trace.append((600 + j, y + 8 - 24 * b))
                s.line(trace, INK["ice"], 2.4, self.alive)
                s.text(600, y + 38, src + " line", 20, GREY, alpha=self.alive)
        s.chip(540, 545, 650, 605, "", "", x, 2.4)
        s.text(595, 571, "U4 FLG", 19, WHITE, MONO, "ms", self.g(3.3))
        s.text(595, 594, "low" if d[0] > 0.5 else "open", 18, INK["red"] if d[0] > 0.5 else GREY, MONO, "ms", self.alive)
        self.story(s, ((0, "UART idle: lines sit high, so D2 and D3 stay lit"), (self.FAULT[0], "USB overcurrent: FLG goes low, D1 lights"),
                       (self.TALK[0], "UART traffic: D2 and D3 flicker")))
        return s


def listing(name):
    """The lines between "film: name" and "film: end" in ../code/pico_demo.c, so the film shows exactly what compiles."""
    text = (Path(__file__).resolve().parents[1] / "code/pico_demo.c").read_text()
    return [line[4:] for line in text.split(f"// film: {name}\n")[1].split("    // film: end")[0].rstrip().split("\n")]


class Pico(Circuit):
    """Real code streams in, block by block, and the pins it uses light up."""
    shot, FOOT, TOP = "pico", "Excerpt from code/pico_demo.c, compiled with the Pico SDK", 215
    NETS = ("picopower:b", "picoswd:b", "picouart:b", "picospi:b")
    GROUPS = ((4.2, 550, "GP16, GP26", ("EN", "ADC"), "", "3.3 V rail", "Q1 and R50", "power", "Power: 3.3 V rail on, then measured"),
              (9.2, 638, "GP2 to GP5", ("SWCLK", "SWDIO", "RESET", "SWO"), "RESET SWO", "J1, P4", "target MCU", "swd", "SWD: reads the target MCU's ID"),
              (14.6, 726, "GP8, GP9", ("TX", "RX"), "", "P2", "UART header", "uart", "UART: passes the target's log to the PC"),
              (18.8, 814, "GP10 to GP13", ("SCK", "MOSI", "MISO", "CS"), "", "U6", "MCP2515", "can", "SPI: reads a CAN frame from the controller"))
    PIN = re.compile(r"(?!GPIO)\b[A-Z]+_[A-Z0-9]+\b|SWDIO|SWCLK|uart1|spi1|swd_\w+")

    def __init__(self):
        super().__init__()
        self.code = [listing(g[7]) for g in self.GROUPS]

    def focus(self, i):
        return self.on(self.GROUPS[i][0], self.GROUPS[i + 1][0] if i < 3 else 1e9, 0.3)

    def light(self, x):
        self.x = x
        return {"rest": 0.12, "nets": {n: (0.12 + 0.88 * self.focus(i), None) for i, n in enumerate(self.NETS)}}

    def stream(self, s, i, x):
        """Typed at a steady pace: white code, grey comments, blue for pins and the peripherals on them."""
        a, z = self.GROUPS[i][0], self.GROUPS[i + 1][0] if i < 3 else self.SECONDS - 1.6
        k = 1 - ease(x, z - 0.35, z - 0.05)
        if not a <= x < z or k < 0.01:
            return
        left = int((x - a) * 120)                               # characters shown so far
        wide, pitch, y = font(44, MONO).getlength("0") / 2, 34, 250
        for line in self.code[i]:
            shown = line[:max(left, 0)]
            cut = line.find("//") if "//" in line else len(line)
            color = [GREY if n >= cut else WHITE for n in range(len(line))]
            for m in self.PIN.finditer(line[:cut]):
                color[m.start():m.end()] = [INK["ice"]] * (m.end() - m.start())
            n = 0
            while n < len(shown):                               # one run of one colour at a time
                e = n
                while e < len(shown) and color[e] == color[n]:
                    e += 1
                s.text(100 + n * wide, y, shown[n:e], 22, color[n], MONO, alpha=k)
                n = e
            if 0 <= left <= len(line):
                s.line([(102 + left * wide, y - 16), (102 + left * wide, y + 4)], WHITE, 2, k)
            left -= len(line) + 1
            y += pitch

    def draw(self, x):
        s = self.tick(x)
        s.chip(100, 515, 250, 875, "U1  Pico", "", x)
        for i, (at, y, pins, names, dark, part, what, _, _) in enumerate(self.GROUPS):
            k, t = self.focus(i) * self.alive, 2.1 + 0.25 * i
            for j, name in enumerate(names):
                yy = y + (j - (len(names) - 1) / 2) * 9
                pts = [(250, yy), (545, yy)]
                on = 0.12 if name in dark.split() else max(k, 0.12)
                s.wire(pts[::-1] if name in ("SWO", "RX", "MISO", "ADC") else pts, self.g(t + 0.06 * j, 0.7), self.cur("ice", on, 40 * j, at))
            ink = mix(GREY, WHITE, k)
            wide = font(40, MONO).getlength("0") / 2
            left = 398 - len("  ".join(names)) * wide / 2
            for name in names:
                s.text(left, y - 22, name, 20, GREY if name in dark.split() else mix(GREY, INK["ice"], k), MONO, alpha=self.g(t + 0.6))
                left += (len(name) + 2) * wide
            s.text(110, y + 7, pins.replace(" to GP", "-"), 20, ink, MONO, alpha=self.g(t + 0.4))
            box = [(545, y - 30), (716, y - 30), (716, y + 30), (545, y + 30), (545, y - 30)]
            s.wire(box, self.g(t + 0.5, 0.7))
            if k > 0.02:
                s.line(box, INK["ice"], 2.6, k)
            s.text(630, y - 3, part, 21, ink, BOLD, "ms", self.g(t + 0.9))
            s.text(630, y + 21, what, 20, GREY, anchor="ms", alpha=self.g(t + 0.9))
            self.stream(s, i, x)
        self.story(s, tuple((0 if i == 0 else g[0], g[8]) for i, g in enumerate(self.GROUPS)))
        return s


CIRCUITS = {"mux": Mux} | {c.shot: c for c in (Tvs, Efuse, Aux, Usb, Ovp, Pico, Rail, Dip, Adc, Can, Led)}


def linear(ink):
    """An ink as linear light. Mixes made by blend() pass through."""
    from film import INK as LIGHT
    return (LIGHT | {"white": (0.62, 0.68, 0.75)})[ink] if isinstance(ink, str) else ink


def blend(a, b, k):
    return tuple(p + (q - p) * min(max(k, 0), 1) for p, q in zip(linear(a), linear(b)))


def board(circuit, held, x):
    """The same story on the real copper. Returns the light to add at each lit pixel, in linear colour."""
    if isinstance(circuit, Mux):
        return board_mux(circuit, held, x)
    circuit.tick(x)
    want, alive, mm = circuit.light(x), circuit.alive, circuit.run * 45
    total = np.zeros_like(held.base_at)
    if alive < 0.003:
        return total
    for n, g in held.glow.items():
        if n not in "ab":
            total += g * (want.get(n, 0) * alive)
            continue
        drawn = np.array(linear("red" if (circuit.shot, n) in (("led", "a"), ("usb", "b")) else "amber" if n == "a" else "ice"), np.float32)
        grey = (g @ (drawn / (drawn @ drawn)))[:, None]                         # the light with its colour taken out
        level, idle = want.get("level", {}).get(n, 1), want.get("idle", {}).get(n, 0)
        k = held.pulse(n, mm) * level if level > 0.003 else np.zeros_like(grey)
        if idle > 0.003:
            k = k + held.pulse(n, mm + 400, idle=True) * idle
        k = k * want.get("rest", 1)
        color = np.tile(np.array(linear(want.get("ink", {}).get(n, "amber" if n == "a" else "ice")), np.float32), (len(grey), 1))
        keep = want.get("keep" if n == "a" else "keep_b")
        if keep:                                                                # everything but one net steps back
            own = want.get("nets", {}).get(keep[0], (1, None))[0]
            k = k * (keep[1] + (own - keep[1]) * held.nets[keep[0]][:, None])
        back = want.get("back")
        if back and back[1]:                                                    # these nets now run the other way
            m = held.nets[back[0]][:, None]
            k = k * (1 - m) + held.pulse(n, mm, back=True) * m
        for name, (strength, ink) in want.get("nets", {}).items():
            if name.endswith(":b") != (n == "b") or keep and name == keep[0]:
                continue
            m = held.nets[name][:, None]
            k = k * (1 - m) + k * m * strength / want.get("rest", 1)
            if ink is not None:
                color = color * (1 - m) + np.array(linear(ink), np.float32) * m
        total += grey * color * k * ({"a": 0.95, "b": 1.25}[n] * alive)
    return total


def board_mux(circuit, held, x):
    """The same story on the real copper: strength per path pixel. Returns the light to add, in linear colour."""
    from film import INK as LIGHT
    f = circuit.flows(x)
    amber, ice = (np.array(LIGHT[k], np.float32) for k in ("amber", "ice"))
    mm = f["run"] * 45
    grey = held.glow["a"] @ (amber / (amber @ amber))[:, None]              # light on the bench path, colour removed
    target = held.target[:, None]                                           # 1 on the +5V_TGT copper after U5
    pulse_a, pulse_b = held.pulse("a", mm), held.pulse("b", mm)
    idle_a, idle_b = held.pulse("a", mm, idle=True), held.pulse("b", mm, idle=True)
    a = 0.95 * (pulse_a * f["bench"] + idle_a * 0.16 * f["usb"] * (1 - target))
    light = held.glow["a"] * a + grey * ice * (0.95 * pulse_a * f["usb"] * target)
    return light + held.glow["b"] * 1.25 * (pulse_b * f["usb"] + idle_b * 0.16 * f["bench"])
