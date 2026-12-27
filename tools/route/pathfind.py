"""Clearance-aware path finder for hand-planned routes (unattended routing run, Dec 18 2026).

The engineer (here: Claude) decides WHAT connects to what, on which layers, how wide and through which points.
This module finds the exact 45-degree geometry between two anchors that keeps the clearance to every pad and to
all copper of other nets, on a 5 mil grid, on Top and Bottom, with vias. It is not an autorouter: one leg at a
time, in the order given, and every result still goes through proposal.review before it may become copper.

    r = Router(dump, constraints, net_class)          # dump = board_dump.json (pads + copper on the board)
    leg = r.find("+3V3_LIM", "U14-5", "U3-7", width=1.0, neck=0.5, layers="TB")
    r.commit(leg)                                     # later legs keep clear of it / may join it
    proposal = r.proposal("P-301", "3V3 bench path")

Anchors: "U3-7" (a pad), (x, y, "T"|"B") (a point on a layer), or "net" (as the goal: any planned copper of the net).
"""
from __future__ import annotations

import heapq
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge  # noqa: E402

GRID = 5.0                       # mils
RMAX = 80.0                      # distance fields are capped here (mils)
MARGIN = 2.0                     # extra clearance for the grid (mils)
LAYER_NAMES = ("Top Layer", "Bottom Layer")
DIRS = ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1))
STEP = tuple(GRID * math.hypot(dx, dy) for dx, dy in DIRS)
MIN_RUN = 3                      # cells that must be walked straight between two 45-degree turns
EDGE_MM = 0.40                   # copper to board edge


class NoPath(RuntimeError):
    pass


def _li(layer: str) -> tuple[int, ...]:
    if layer == "Top Layer":
        return (0,)
    if layer == "Bottom Layer":
        return (1,)
    if layer == "Multi Layer":
        return (0, 1)
    return ()


class Router:
    def __init__(self, dump: dict, constraints: dict, net_class: dict[str, str], board_mils=(2401.57, 4330.71)):
        self.constraints, self.net_class = constraints, net_class
        self.w, self.h = board_mils
        self.nx, self.ny = int(self.w // GRID) + 1, int(self.h // GRID) + 1
        self.clr = float((constraints.get("fab") or {}).get("clearance_preferred", 0.15)) / bridge.MIL
        self.pads = []                         # {'des','pad','layer','box','net','round'}
        for p in dump.get("pads") or []:
            self.pads.append({"des": p["d"], "pad": p["p"], "layer": p["l"], "box": (p["x1"], p["y1"], p["x2"], p["y2"]),
                              "net": p.get("n", ""), "round": p.get("sh") == bridge.ROUND_PAD})
        self.tracks = [dict(o) for o in dump.get("tracks") or [] if o.get("l") in LAYER_NAMES]
        self.vias = [dict(v) for v in dump.get("vias") or []]
        self.new_tracks, self.new_vias = [], []
        self.keepouts = []                     # (rect, layers tuple, set of nets allowed)
        self._fields: dict[str, np.ndarray] = {}
        zones = constraints.get("zones") or {}
        cz = (zones.get("crystal_zone") or {}).get("rect_mils")
        if cz:
            allowed = {n for n, c in net_class.items() if c == "CLOCK"} | {"GND"}
            self.keepouts.append((tuple(cz), (0, 1), allowed))
        for cname, cls in (constraints.get("net_classes") or {}).items():
            for z in cls.get("avoid_zones") or []:
                rect = (zones.get(z) or {}).get("rect_mils")
                if rect:
                    banned = {n for n, c in net_class.items() if c == cname}
                    self.keepouts.append((tuple(rect), (0, 1), ("NOT", banned)))

    # ------------------------------------------------------------ lookups
    def pad(self, ref: str) -> dict:
        nth = 1
        if "#" in ref:
            ref, n = ref.split("#", 1)
            nth = int(n)
        found = [p for p in self.pads if f"{p['des']}-{p['pad']}" == ref]
        if len(found) < nth:
            raise KeyError(f"no pad {ref}")
        return found[nth - 1]

    def all_tracks(self):
        return self.tracks + self.new_tracks

    def all_vias(self):
        return self.vias + self.new_vias

    # ------------------------------------------------------------ distance field of everything that is NOT `net`
    def _window(self, x1, y1, x2, y2, r):
        i1, i2 = max(0, int((x1 - r) // GRID)), min(self.nx - 1, int((x2 + r) // GRID) + 1)
        j1, j2 = max(0, int((y1 - r) // GRID)), min(self.ny - 1, int((y2 + r) // GRID) + 1)
        if i1 > i2 or j1 > j2:
            return None
        xs = np.arange(i1, i2 + 1) * GRID
        ys = np.arange(j1, j2 + 1) * GRID
        return i1, i2, j1, j2, xs[:, None], ys[None, :]

    def _stamp_rect(self, f, box, extra=0.0, square=False):
        win = self._window(*box, RMAX)
        if not win:
            return
        i1, i2, j1, j2, X, Y = win
        dx = np.maximum(np.maximum(box[0] - X, X - box[2]), 0)
        dy = np.maximum(np.maximum(box[1] - Y, Y - box[3]), 0)
        d = (np.maximum(dx, dy) if square else np.hypot(dx, dy)) - extra      # square: as bridge.nets_in_rect grows a zone
        f[i1:i2 + 1, j1:j2 + 1] = np.minimum(f[i1:i2 + 1, j1:j2 + 1], d)

    def _stamp_seg(self, f, x1, y1, x2, y2, radius):
        win = self._window(min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2), RMAX + radius)
        if not win:
            return
        i1, i2, j1, j2, X, Y = win
        vx, vy = x2 - x1, y2 - y1
        L2 = vx * vx + vy * vy
        if L2 < 1e-9:
            d = np.hypot(X - x1, Y - y1)
        else:
            t = np.clip(((X - x1) * vx + (Y - y1) * vy) / L2, 0, 1)
            d = np.hypot(X - (x1 + t * vx), Y - (y1 + t * vy))
        f[i1:i2 + 1, j1:j2 + 1] = np.minimum(f[i1:i2 + 1, j1:j2 + 1], d - radius)

    def field(self, net: str) -> np.ndarray:
        """[2, nx, ny]: distance in mils from each grid point to the nearest copper edge of another net (capped)."""
        if net in self._fields:
            return self._fields[net]
        f = np.full((2, self.nx, self.ny), RMAX, dtype=np.float32)
        for p in self.pads:
            if p["net"] == net:
                continue
            for li in _li(p["layer"]):
                box = p["box"]
                if p["round"]:
                    w, h = box[2] - box[0], box[3] - box[1]
                    r = min(w, h) / 2
                    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
                    if w >= h:
                        self._stamp_seg(f[li], cx - (w / 2 - r), cy, cx + (w / 2 - r), cy, r)
                    else:
                        self._stamp_seg(f[li], cx, cy - (h / 2 - r), cx, cy + (h / 2 - r), r)
                else:
                    self._stamp_rect(f[li], box)
        for o in self.all_tracks():
            if o.get("n", "") != net:
                self._stamp_seg(f[LAYER_NAMES.index(o["l"])], o["x1"], o["y1"], o["x2"], o["y2"], o["w"] / 2)
        for v in self.all_vias():
            if v.get("n", "") != net:
                for li in (0, 1):
                    self._stamp_seg(f[li], v["x"], v["y"], v["x"], v["y"], v["d"] / 2)
        edge = EDGE_MM / bridge.MIL
        X = (np.arange(self.nx) * GRID)[:, None]
        Y = (np.arange(self.ny) * GRID)[None, :]
        de = np.minimum(np.minimum(X, self.w - X), np.minimum(Y, self.h - Y)) - edge + self.clr
        for li in (0, 1):
            f[li] = np.minimum(f[li], de)
        for rect, layers, who in self.keepouts:
            banned = (net in who[1]) if (isinstance(who, tuple) and who and who[0] == "NOT") else (net not in who)
            if banned:
                for li in layers:
                    self._stamp_rect(f[li], rect, extra=-self.clr, square=True)      # the zone itself, touching counts
        self._fields[net] = f
        return f

    def _invalidate(self, net: str):
        for k in list(self._fields):
            if k != net:
                del self._fields[k]

    # ------------------------------------------------------------ anchors
    def _anchor_cells(self, net, a):
        """(set of (i, j, layer index), centre xy) for a pad reference, a point or 'net'."""
        cells = set()
        if isinstance(a, str) and a == "net":
            for o in self.all_tracks():
                if o.get("n") == net:
                    li = LAYER_NAMES.index(o["l"])
                    n = max(1, int(math.hypot(o["x2"] - o["x1"], o["y2"] - o["y1"]) / (GRID / 2)))
                    for k in range(n + 1):
                        x = o["x1"] + (o["x2"] - o["x1"]) * k / n
                        y = o["y1"] + (o["y2"] - o["y1"]) * k / n
                        i, j = round(x / GRID), round(y / GRID)
                        if math.hypot(i * GRID - x, j * GRID - y) <= max(1.0, o["w"] / 2 - 2.0):
                            cells.add((i, j, li))
            for v in self.all_vias():
                if v.get("n") == net:
                    cells.add((round(v["x"] / GRID), round(v["y"] / GRID), 0))
                    cells.add((round(v["x"] / GRID), round(v["y"] / GRID), 1))
            if not cells:
                raise NoPath(f"{net}: nothing to join yet")
            xs = [c[0] for c in cells]
            ys = [c[1] for c in cells]
            return cells, (sum(xs) / len(xs) * GRID, sum(ys) / len(ys) * GRID)
        if isinstance(a, str):
            p = self.pad(a)
            if p["net"] != net:
                raise NoPath(f"pad {a} is on {p['net'] or '(no net)'}, not {net}")
            cells = self._pad_cells(p)
            b = p["box"]
            return cells, ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        x, y, lay = a
        i, j = round(x / GRID), round(y / GRID)
        for li in ((0,) if lay.upper().startswith("T") else (1,) if lay.upper().startswith("B") else (0, 1)):
            cells.add((i, j, li))
        return cells, (x, y)

    def _pad_cells(self, p):
        b = p["box"]
        inset = min(3.0, (b[2] - b[0]) / 4, (b[3] - b[1]) / 4)
        out = set()
        i1, i2 = math.ceil((b[0] + inset) / GRID), math.floor((b[2] - inset) / GRID)
        j1, j2 = math.ceil((b[1] + inset) / GRID), math.floor((b[3] - inset) / GRID)
        if i1 > i2:
            i1 = i2 = round((b[0] + b[2]) / 2 / GRID)
        if j1 > j2:
            j1 = j2 = round((b[1] + b[3]) / 2 / GRID)
        for i in range(i1, i2 + 1):
            for j in range(j1, j2 + 1):
                if p["round"]:
                    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
                    if math.hypot(i * GRID - cx, j * GRID - cy) > max(b[2] - b[0], b[3] - b[1]) / 2:
                        continue
                for li in _li(p["layer"]):
                    out.add((i, j, li))
        return out

    # ------------------------------------------------------------ the search
    def twin_spot(self, f, i, j, d, w, spacing_mm=0.2, prefer=(), own_smd=()):
        """Grid point for a second via beside a via at (i, j): both layers free for the via there and for a track of
        width w between the two. None when there is no such point."""
        step = max(1, round((d + spacing_mm / bridge.MIL) / GRID))
        need_t = w / 2 + self.clr + MARGIN
        need_v = d / 2 + self.clr + MARGIN + 2.0
        for extra in (0, 2, 4):
            for dx, dy in list(prefer) + [q for q in DIRS if q not in prefer]:
                k = (step if dx == 0 or dy == 0 else max(1, round(step / math.sqrt(2)) + 1)) + extra
                ti, tj = i + dx * k, j + dy * k
                if not (0 <= ti < self.nx and 0 <= tj < self.ny):
                    continue
                if min(f[0, ti, tj], f[1, ti, tj]) < need_v:
                    continue
                if any(bx[0] - d / 2 <= ti * GRID <= bx[2] + d / 2 and bx[1] - d / 2 <= tj * GRID <= bx[3] + d / 2 for bx in own_smd):
                    continue
                if any(min(f[0, i + dx * q, j + dy * q], f[1, i + dx * q, j + dy * q]) < need_t for q in range(k + 1)):
                    continue
                return ti, tj
        return None

    def find(self, net, a, b, width=None, neck=None, layers="TB", via="default", via_cost=150.0, neck_radius=70.0,
             bottom_cost=1.0, max_expand=1500000, twin=False) -> dict:
        """One leg from anchor a to anchor b. width / neck in mm. Returns {'net','tracks','vias','length_mm'}."""
        cls = (self.constraints.get("net_classes") or {}).get(self.net_class.get(net, "")) or {}
        width = float(width or cls.get("width") or 0.2) / bridge.MIL
        neck = float(neck) / bridge.MIL if neck else width
        fab = self.constraints.get("fab") or {}
        vdef = fab.get("via_power" if via == "power" else "via_default") or {"hole": 0.3, "diameter": 0.6}
        if isinstance(via, str) and "/" in via:
            vd, vh = (float(v) / bridge.MIL for v in via.split("/"))
        else:
            vd, vh = float(vdef["diameter"]) / bridge.MIL, float(vdef["hole"]) / bridge.MIL
        f = self.field(net)
        need_full = width / 2 + self.clr + MARGIN
        need_neck = neck / 2 + self.clr + MARGIN
        via_need = max(vd / 2 + self.clr + MARGIN + 2.0, need_neck)
        start, sc = self._anchor_cells(net, a)
        goal, gc = self._anchor_cells(net, b)
        allowed = tuple(li for li, ch in ((0, "T"), (1, "B")) if ch in layers.upper())
        start = {c for c in start if c[2] in allowed}
        goal = {c for c in goal if c[2] in allowed}
        if not start or not goal:
            raise NoPath(f"{net}: anchor not on the allowed layers {layers}")
        gi1, gi2 = min(c[0] for c in goal), max(c[0] for c in goal)
        gj1, gj2 = min(c[1] for c in goal), max(c[1] for c in goal)
        necks = [sc] + ([gc] if not (isinstance(b, str) and b == "net") else [])

        def in_neck(i, j):
            x, y = i * GRID, j * GRID
            return any(math.hypot(x - cx, y - cy) <= neck_radius for cx, cy in necks)

        own = set(start) | set(goal)
        # Dec 27: the via HOLE keeps fab.via_hole_to_pad from every surface-mount pad of the net itself (pads of
        # other nets are kept away by the clearance). Before, only the via centre was kept 2 mil outside the pad,
        # so a hole could clip the pad edge. Thermal pads and the parts in via_in_pad.allow_parts are exempt.
        hole_gap, thermal_mm, allow = bridge.via_pad_rule(self.constraints)
        vm = vh / 2 + hole_gap
        own_smd = [p["box"] for p in self.pads if p["net"] == net and p["layer"] != "Multi Layer"
                   and not bridge.via_pad_exempt(p, thermal_mm, allow)]

        def via_spot(i, j):
            x, y = i * GRID, j * GRID
            return not any(bx[0] - vm <= x <= bx[2] + vm and bx[1] - vm <= y <= bx[3] + vm for bx in own_smd)

        def free(i, j, li):
            if not (0 <= i < self.nx and 0 <= j < self.ny):
                return False
            d = f[li, i, j]
            if d >= need_full:
                return True
            if (i, j, li) in own:
                return True
            return neck < width and d >= need_neck and in_neck(i, j)

        def h(i, j):
            dx = max(gi1 - i, 0, i - gi2)
            dy = max(gj1 - j, 0, j - gj2)
            return GRID * (max(dx, dy) + 0.4142 * min(dx, dy))

        heap, best, came = [], {}, {}
        for (i, j, li) in start:
            s = (i, j, li, 8, MIN_RUN)
            best[s] = 0.0
            heapq.heappush(heap, (h(i, j), 0.0, s))
        done, n = None, 0
        while heap:
            _, g, s = heapq.heappop(heap)
            if g > best.get(s, 1e18):
                continue
            i, j, li, d, run = s
            if (i, j, li) in goal:
                done = s
                break
            n += 1
            if n > max_expand:
                break
            for nd in range(8):
                if d != 8:
                    turn = min((nd - d) % 8, (d - nd) % 8)
                    if turn > 1 or (turn == 1 and run < MIN_RUN):
                        continue
                else:
                    turn = 0
                ni, nj = i + DIRS[nd][0], j + DIRS[nd][1]
                if not free(ni, nj, li):
                    continue
                cost = STEP[nd] * (bottom_cost if li == 1 else 1.0) + (6.0 if turn else 0.0)
                t = (ni, nj, li, nd, 1 if turn else min(run + 1, MIN_RUN))
                ng = g + cost
                if ng < best.get(t, 1e18):
                    best[t] = ng
                    came[t] = s
                    heapq.heappush(heap, (ng + h(ni, nj), ng, t))
            if (len(allowed) == 2 and min(f[0, i, j], f[1, i, j]) >= via_need and via_spot(i, j)
                    and (not twin or self.twin_spot(f, i, j, vd, width, own_smd=own_smd) is not None)):
                t = (i, j, 1 - li, 8, MIN_RUN)
                ng = g + via_cost
                if ng < best.get(t, 1e18) and free(i, j, 1 - li):
                    best[t] = ng
                    came[t] = s
                    heapq.heappush(heap, (ng + h(i, j), ng, t))
        if done is None:
            raise NoPath(f"{net}: no path from {a} to {b} ({n} states)")
        cells = []
        s = done
        while s is not None:
            cells.append(s)
            s = came.get(s)
        cells.reverse()
        tracks, vias = [], []
        k = 0
        while k < len(cells) - 1:
            i, j, li = cells[k][:3]
            ni, nj, nli = cells[k + 1][:3]
            if nli != li:
                vias.append({"n": net, "x": i * GRID, "y": j * GRID, "d": round(vd, 2), "h": round(vh, 2)})
                k += 1
                continue
            dvec = (ni - i, nj - j)
            wd = neck if (neck < width and (f[li, i, j] < need_full or f[li, ni, nj] < need_full)) else width
            m = k + 1
            while m < len(cells) - 1:
                a_, b_ = cells[m], cells[m + 1]
                if b_[2] != li or (b_[0] - a_[0], b_[1] - a_[1]) != dvec:
                    break
                wn = neck if (neck < width and (f[li, a_[0], a_[1]] < need_full or f[li, b_[0], b_[1]] < need_full)) else width
                if wn != wd:
                    break
                m += 1
            tracks.append({"n": net, "l": LAYER_NAMES[li], "x1": i * GRID, "y1": j * GRID,
                           "x2": cells[m][0] * GRID, "y2": cells[m][1] * GRID, "w": round(wd, 2)})
            k = m
        length = sum(math.hypot(o["x2"] - o["x1"], o["y2"] - o["y1"]) for o in tracks) * bridge.MIL
        return {"net": net, "tracks": tracks, "vias": vias, "length_mm": round(length, 2), "states": n}

    def to_plane(self, net, a, width=None, via="default", layer=None, max_mm=8.0):
        """Shortest track from anchor a (a pad reference or (x, y, layer)) to the nearest spot where a via fits, and
        the via there. For nets that live on an inner plane (GND): the via is the connection, so there is no second
        anchor. Stays on the anchor's own layer. The via keeps the clearance on both outer layers and its HOLE keeps
        fab.via_hole_to_pad from every surface-mount pad of the net (Dec 27: this is the way out for a pad that has
        no free via position right beside it, instead of putting the via in the pad).
        Returns {'net','tracks','vias','length_mm'}; raises NoPath."""
        cls = (self.constraints.get("net_classes") or {}).get(self.net_class.get(net, "")) or {}
        width = float(width or cls.get("width_min_at_pins") or cls.get("width") or 0.25) / bridge.MIL
        fab = self.constraints.get("fab") or {}
        vdef = fab.get("via_power" if via == "power" else "via_default") or {"hole": 0.3, "diameter": 0.6}
        if isinstance(via, str) and "/" in via:
            vd, vh = (float(v) / bridge.MIL for v in via.split("/"))
        else:
            vd, vh = float(vdef["diameter"]) / bridge.MIL, float(vdef["hole"]) / bridge.MIL
        f = self.field(net)
        need_t = width / 2 + self.clr + MARGIN
        need_v = vd / 2 + self.clr + MARGIN + 2.0
        start, _ = self._anchor_cells(net, a)
        if layer:
            start = {c for c in start if c[2] == (0 if layer.upper().startswith("T") else 1)}
        if not start:
            raise NoPath(f"{net}: anchor {a} is not on an outer layer")
        hole_gap, _thermal, _allow = bridge.via_pad_rule(self.constraints)
        vm = vh / 2 + hole_gap
        smd = [p["box"] for p in self.pads if p["net"] == net and p["layer"] != "Multi Layer"]     # no exemption here
        same = [(v["x"], v["y"], v["h"]) for v in self.all_vias() if v.get("n") == net]
        hole_min = 0.25 / bridge.MIL

        def via_fits(i, j):
            if min(f[0, i, j], f[1, i, j]) < need_v:
                return False
            x, y = i * GRID, j * GRID
            if any(bx[0] - vm <= x <= bx[2] + vm and bx[1] - vm <= y <= bx[3] + vm for bx in smd):
                return False
            return not any(math.hypot(x - vx, y - vy) - vh / 2 - h2 / 2 < hole_min for vx, vy, h2 in same)

        limit = max_mm / bridge.MIL
        heap, best, came, done = [], {}, {}, None
        for c in start:
            best[c] = 0.0
            heapq.heappush(heap, (0.0, c))
        while heap:
            g, s = heapq.heappop(heap)
            if g > best.get(s, 1e18):
                continue
            i, j, li = s
            if via_fits(i, j):
                done = s
                break
            for nd in range(8):
                ni, nj = i + DIRS[nd][0], j + DIRS[nd][1]
                if not (0 <= ni < self.nx and 0 <= nj < self.ny):
                    continue
                t = (ni, nj, li)
                if t not in start and f[li, ni, nj] < need_t:
                    continue
                ng = g + STEP[nd]
                if ng <= limit and ng < best.get(t, 1e18):
                    best[t] = ng
                    came[t] = s
                    heapq.heappush(heap, (ng, t))
        if done is None:
            raise NoPath(f"{net}: no via spot within {max_mm} mm of {a}")
        cells = [done]
        while cells[-1] in came:
            cells.append(came[cells[-1]])
        cells.reverse()
        tracks, k = [], 0
        while k < len(cells) - 1:
            dvec = (cells[k + 1][0] - cells[k][0], cells[k + 1][1] - cells[k][1])
            m = k + 1
            while m < len(cells) - 1 and (cells[m + 1][0] - cells[m][0], cells[m + 1][1] - cells[m][1]) == dvec:
                m += 1
            tracks.append({"n": net, "l": LAYER_NAMES[cells[k][2]], "x1": cells[k][0] * GRID, "y1": cells[k][1] * GRID,
                           "x2": cells[m][0] * GRID, "y2": cells[m][1] * GRID, "w": round(width, 2)})
            k = m
        vias = [{"n": net, "x": done[0] * GRID, "y": done[1] * GRID, "d": round(vd, 2), "h": round(vh, 2)}]
        length = sum(math.hypot(o["x2"] - o["x1"], o["y2"] - o["y1"]) for o in tracks) * bridge.MIL
        return {"net": net, "tracks": tracks, "vias": vias, "length_mm": round(length, 2)}

    def twin_vias(self, leg: dict, spacing_mm: float = 0.2) -> int:
        """Second via beside every via of the leg (power nets: two vias per layer change), joined on both layers by
        a short piece of track of the leg's full width. Returns how many vias could NOT get a twin."""
        net = leg["net"]
        f = self.field(net)
        own_smd = [p["box"] for p in self.pads if p["net"] == net and p["layer"] != "Multi Layer"]
        w = max([o["w"] for o in leg["tracks"]] or [0.0])
        missing = 0
        for v in list(leg["vias"]):
            i, j = round(v["x"] / GRID), round(v["y"] / GRID)
            prefer = []
            for o in leg["tracks"]:
                for (ax, ay, bx, by) in ((o["x1"], o["y1"], o["x2"], o["y2"]), (o["x2"], o["y2"], o["x1"], o["y1"])):
                    if abs(ax - v["x"]) < 0.1 and abs(ay - v["y"]) < 0.1:
                        L = math.hypot(bx - ax, by - ay)
                        if L > 1:
                            prefer.append((round((bx - ax) / L), round((by - ay) / L)))
            spot = self.twin_spot(f, i, j, v["d"], w or v["d"], spacing_mm, prefer, own_smd)
            if spot is None:
                missing += 1
                continue
            ti, tj = spot
            leg["vias"].append({"n": net, "x": ti * GRID, "y": tj * GRID, "d": v["d"], "h": v["h"]})
            for lname in LAYER_NAMES:
                leg["tracks"].append({"n": net, "l": lname, "x1": v["x"], "y1": v["y"], "x2": ti * GRID, "y2": tj * GRID,
                                      "w": round(w or v["d"], 2)})
        return missing

    def keepout(self, rect, layers="TB"):
        """No copper of any net inside rect on these layers (connector bodies, the strip between a jack and the edge)."""
        self.keepouts.append((tuple(rect), tuple(li for li, ch in ((0, "T"), (1, "B")) if ch in layers.upper()), set()))
        self._fields.clear()

    def commit(self, leg: dict):
        self.new_tracks += leg["tracks"]
        self.new_vias += leg["vias"]
        self._invalidate(leg["net"])

    def add(self, tracks=(), vias=()):
        """Hand-written copper (from waypoints.build) becomes an obstacle / join target too."""
        self.new_tracks += list(tracks)
        self.new_vias += list(vias)
        self._fields.clear()

    def proposal(self, pid: str, note: str = "", source: str = "pathfind") -> dict:
        tracks = merge_tracks(self.new_tracks)
        return {"id": pid, "source": source, "note": note, "nets": sorted({o["n"] for o in tracks + self.new_vias}),
                "tracks": tracks, "vias": [dict(v) for v in self.new_vias]}


def merge_tracks(tracks: list[dict]) -> list[dict]:
    """Drop zero-length pieces and exact duplicates."""
    out, seen = [], set()
    for o in tracks:
        if math.hypot(o["x2"] - o["x1"], o["y2"] - o["y1"]) < 0.01:
            continue
        key = (o["n"], o["l"], *sorted([(round(o["x1"], 2), round(o["y1"], 2)), (round(o["x2"], 2), round(o["y2"], 2))]), o["w"])
        if key in seen:
            continue
        seen.add(key)
        out.append({k: (round(v, 2) if isinstance(v, float) else v) for k, v in o.items()})
    return out
