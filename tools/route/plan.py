"""Run an ordered list of legs through pathfind.Router and turn the result into a checked proposal.

Used by the stage scripts in tools/route/specs/ (unattended routing run, Dec 18 2026). A stage script calls:

    p = Plan("P-301", "bench power")
    p.vias([...])                          # preset vias (obstacles and join targets)
    p.leg("+3V3_PSU", "TP3-1", "U14-4", w=1.0, neck=0.5, layers="B", twin=True)
    p.finish(render=[(x1, y1, x2, y2, "name")], write=True)
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge  # noqa: E402
import copilot as cp  # noqa: E402
import pathfind  # noqa: E402
import proposal  # noqa: E402
import render as render_mod  # noqa: E402
import waypoints  # noqa: E402


class Plan:
    def __init__(self, pid: str, note: str, extra: list[dict] | None = None):
        self.pid, self.note = pid, note
        self.session = cp.SESSION
        self.dump = bridge.load_dump(self.session)
        if not self.dump.get("pads"):
            cache = json.loads((self.session / "pads_cache.json").read_text(encoding="utf-8"))
            self.dump = dict(self.dump, pads=cache.get("pads") or [], components=cache.get("components") or [])
        drop = set(filter(None, os.environ.get("ROUTE_PLAN_WITHOUT", "").split(",")))
        if drop:                                           # what-if runs: plan as if these nets had no copper yet
            self.dump = dict(self.dump, tracks=[t for t in self.dump["tracks"] if t["n"] not in drop],
                             vias=[v for v in self.dump["vias"] if v["n"] not in drop])
        _, self.constraints, _ = cp.load_inputs()
        self.board = bridge.board_from_dump(self.dump)
        self.classes = cp.net_classes(self.constraints, sorted(self.board["pads"]))
        self.router = pathfind.Router(self.dump, self.constraints, self.classes)
        extra = list(extra or []) + [json.loads(Path(f).read_text(encoding="utf-8"))
                                     for f in filter(None, os.environ.get("ROUTE_PLAN_EXTRA", "").split(","))]
        for p in extra:                              # proposals written earlier in this stage, not yet on the board
            self.router.tracks += [dict(o) for o in p["tracks"]]
            self.router.vias += [dict(v) for v in p["vias"]]
        self.failed, self.log = [], []

    def vias(self, items):
        """[(net, x, y, 'D/H' in mm)]"""
        out = []
        for net, x, y, kind in items:
            d, h = waypoints.via_size(kind, self.constraints)
            out.append({"n": net, "x": x, "y": y, "d": d, "h": h})
        self.router.add(vias=out)

    def tracks(self, spec_routes):
        """Hand-written pieces in the waypoints.py path syntax."""
        p = waypoints.build({"id": "x", "routes": spec_routes}, self.board, self.constraints, self.classes)
        self.router.add(tracks=p["tracks"], vias=p["vias"])

    def leg(self, net, a, b, w=None, neck=None, layers="TB", via=None, twin=False, via_cost=None, **kw):
        cls = (self.constraints.get("net_classes") or {}).get(self.classes.get(net, "")) or {}
        via = via or ("power" if cls.get("via") == "power" else "default")
        t = time.time()
        try:
            leg = self.router.find(net, a, b, width=w, neck=neck, layers=layers, via=via,
                                   via_cost=via_cost or (300.0 if twin else 150.0), twin=twin, **kw)
        except pathfind.NoPath as exc:
            self.failed.append((net, a, b, str(exc)))
            print(f"FAILED {net}: {a} -> {b}: {exc}")
            return None
        missing = self.router.twin_vias(leg) if twin and leg["vias"] else 0
        self.router.commit(leg)
        msg = (f"{net:13} {str(a):>18} -> {str(b):<18} {leg['length_mm']:6.1f} mm  {len(leg['vias'])} vias"
               f"{'  (' + str(missing) + ' without twin)' if missing else ''}  {time.time() - t:.1f} s")
        self.log.append(msg)
        print(msg)
        return leg

    def finish(self, render=(), write=True, scratch: Path | None = None) -> dict:
        p = self.router.proposal(self.pid, self.note)
        proposal.apply_class_widths(p, self.constraints, self.classes)
        owners = {n: r.get("state", "") for n, r in bridge.load_owners(self.session).items()}
        r = proposal.review(p, set(self.board["pads"]), owners, self.constraints, self.classes,
                            self.board.get("obstacles"), self.dump)
        extra = waypoints.angle_errors(p) + waypoints.self_clearance(p, self.constraints)
        conn = waypoints.connectivity(p, self.board, self.dump)
        lengths = waypoints.net_lengths_mm(p)
        print(f"\n{p['id']}: {len(p['tracks'])} tracks, {len(p['vias'])} vias, status {r['status']}")
        for c in r["checks"]:
            print(f"  {c['id']:9} {c['status']:5} {c['text']}")
        for e in extra:
            print(f"  SELF     {e}")
        for net, c in sorted(conn.items()):
            state = "complete" if c["groups"] == 1 else f"{c['groups']} islands: " + " | ".join(",".join(g) for g in c["islands"])
            print(f"  NET      {net}: {lengths.get(net, 0):.1f} mm, {sum(1 for v in p['vias'] if v['n'] == net)} vias, {c['pads']} pads, {state}")
        for f in self.failed:
            print(f"  FAILED   {f[0]}: {f[1]} -> {f[2]}")
        for x1, y1, x2, y2, name, *opt in render:
            out = (scratch or self.session / "pictures") / f"{name}.png"
            render_mod.render(self.dump, (x1, y1, x2, y2), out, opt[0] if opt else "both", opt[1] if len(opt) > 1 else 1.0,
                              [p], False, 100)
        ok = r["status"] == "pending" and not extra
        if write and ok:
            q = dict(p)
            q.pop("widths", None)
            cp.write_atomic(self.session / "proposals" / f"{p['id']}.json", json.dumps(q, indent=1) + "\n")
            print(f"wrote proposals/{p['id']}.json")
        elif not ok:
            print("NOT written")
        if os.environ.get("ROUTE_PLAN_SAVE"):              # what-if runs: keep the result for the next what-if stage
            Path(os.environ["ROUTE_PLAN_SAVE"]).write_text(json.dumps(p), encoding="utf-8")
        self.result, self.review, self.conn = p, r, conn
        return p
