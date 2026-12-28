# SPDX-License-Identifier: GPL-3.0-or-later
"""A whole film as one function, pose(t), driven by one timing table.

The commands follow the stages in BLENDER_FILM_WORKFLOW.md:

    storyboard   numbered frames and a page with time, action and camera move
    looks        the same frames in each style, side by side
    stills       1080p stills at chosen storyboard numbers or times
    motion       the whole film, rough: EEVEE, 640x360, 12 fps
    final        Cycles, 1080p, numbered frames; stops and resumes. --test renders 3 stills first
    video        joins the frames of motion or final into an MP4 (needs ffmpeg)
    titles       where each title's leader line points, for toolkit/titles/titles.py
    events       storyboard beats and events with exact times and frames, for sound
    check        tests that pose(t) depends only on t

Beats are given by length, so making one longer moves everything after it.
"""
import argparse
import csv
import json
import subprocess
from html import escape
from pathlib import Path
from typing import NamedTuple, Optional

from .curves import ramp
from .film import Film, script_args
from .tiers import TIERS


class Beat(NamedTuple):
    name: str
    seconds: float
    action: str = ""
    camera: str = ""
    at: Optional[tuple] = None      # storyboard frames, 0 to 1 within the beat; default: mid-action and at rest


class Event(NamedTuple):
    name: str
    beat: str
    after: float = 0.0              # seconds after the beat starts


PAGE = """<!doctype html><meta charset="utf-8"><title>{title}</title><style>
body{{background:#111;color:#ddd;font:15px system-ui,sans-serif;margin:24px}}img{{width:100%;display:block}}
.g{{display:grid;grid-template-columns:repeat({cols},1fr);gap:24px 16px}}b{{color:#fff;font-size:18px}}
p{{margin:6px 0 0}}</style><h1>{title}</h1><div class="g">{body}</div>
"""


class Take(Film):
    def __init__(self, root, beats, events=(), looks=("default",), fps=30, background=(0, 0, 0)):
        super().__init__(fps, background)
        self.root, self.beats, self.looks = Path(root), list(beats), tuple(looks)
        self.spans, t = {}, 0.0
        for b in self.beats:
            if b.seconds <= 0 or b.name in self.spans:
                raise ValueError(f"beat {b.name!r} needs a length above 0 and its own name")
            if any(not 0 <= x <= 1 for x in b.at or ()):
                raise ValueError(f"beat {b.name!r}: storyboard positions run from 0 to 1")
            self.spans[b.name] = (t, t + b.seconds)
            t += b.seconds
        self.seconds, self.look = t, self.looks[0]
        self.events = sorted((self.spans[e.beat][0] + e.after, e.name, e.beat) for e in events)
        if self.events and self.events[-1][0] > t:
            raise ValueError(f"event {self.events[-1][1]!r} is after the end of the film")

    # ---- used by the scene script
    def scene(self, build):
        """Register build(look): it makes the scene once and returns pose(t), t in seconds."""
        def shot():
            pose = build(self.look)
            return lambda u: pose(u * self.seconds)
        self.shots["film"] = (shot, self.seconds)
        return build

    def progress(self, beat, t, start=0.0, end=1.0):
        """Eased 0 to 1 through a beat, or through the part of it from start to end."""
        a, b = self.spans[beat]
        return ramp(t, a + (b - a) * start, a + (b - a) * end)

    # ---- stages
    def _u(self, i, count, fps):
        return min(i / fps / self.seconds, 1.0)      # exact time, so sounds land on the frame

    def board(self):
        """Storyboard frames: (number, time, beat)."""
        out = []
        for b in self.beats:
            a, z = self.spans[b.name]
            for x in b.at or (0.5, 1.0):
                # stay a hair inside the beat, so its last frame is not the next beat's first
                out.append((len(out) + 1, min(a + x * (z - a), z - 1e-3), b))
        return out

    def _chosen(self, only):
        board = self.board()
        unknown = set(only or ()) - {n for n, _, _ in board}
        if unknown:
            raise ValueError(f"the storyboard has frames 1 to {len(board)}; no {sorted(unknown)}")
        return [row for row in board if not only or row[0] in only]

    def _render_at(self, times, tier, engine=None):
        """times: (seconds, path) pairs."""
        pose = self.build("film", tier, engine)
        for t, path in times:
            path.parent.mkdir(parents=True, exist_ok=True)
            self._render(pose, t / self.seconds, str(path.resolve()))

    def storyboard(self, only=None, engine=None):
        out = self.root / "storyboard"
        chosen = self._chosen(only)
        self._render_at([(t, out / f"{n:02d}.jpg") for n, t, _ in chosen], "storyboard", engine)
        board = self.board()
        for p in out.glob("[0-9][0-9].jpg"):
            if int(p.stem) > len(board):
                p.unlink()
        cells = [f'<div><img src="{n:02d}.jpg" alt="Frame {n}"><p><b>{n}</b> &nbsp;{t:.1f} s &nbsp;{escape(b.name)}</p>'
                 f"<p>{escape(b.action)}</p><p>Camera: {escape(b.camera or 'still')}</p></div>" for n, t, b in board]
        return self._page(out, f"Storyboard, {self.seconds:g} s", 3, cells)

    def look_test(self, only=None, engine=None):
        out, chosen, cells = self.root / "looks", self._chosen(only), []
        kept = self.look
        try:
            for self.look in self.looks:
                self._render_at([(t, out / f"{n:02d}_{self.look}.jpg") for n, t, _ in chosen], "storyboard", engine)
        finally:
            self.look = kept
        for n, _, _ in chosen:
            cells += [f'<div><img src="{n:02d}_{k}.jpg" alt="Frame {n}, {k}"><p><b>{n}</b> &nbsp;{escape(k)}</p></div>'
                      for k in self.looks]
        return self._page(out, "Look test", len(self.looks), cells)

    @staticmethod
    def _page(out, title, cols, cells):
        path = out / "index.html"
        path.write_text(PAGE.format(title=title, cols=cols, body="\n".join(cells)), encoding="utf-8")
        return path

    def polished(self, only=None, at=None, engine=None):
        if any(not 0 <= t <= self.seconds for t in at or ()):
            raise ValueError(f"the film runs from 0 to {self.seconds:g} s")
        out = self.root / "stills"
        rows = [(t, out / f"t{t:06.2f}.png") for t in at] if at else \
               [(t, out / f"{n:02d}.png") for n, t, _ in self._chosen(only)]
        self._render_at(rows, "still", engine)
        return out

    def final_test(self, engine=None):
        out = self.root / "renders" / "final-test"
        self._render_at([(self.seconds * x, out / f"{i}.png") for i, x in enumerate((0.15, 0.5, 0.85), 1)],
                        "final", engine)
        return out

    def run(self, stage, beat=None, force=False, engine=None):
        """Render motion or final. Finished frames are skipped, so it can stop and resume."""
        out = self.root / "renders" / stage
        fps = TIERS[stage].fps or self.fps
        first, last = 0, None
        if beat:
            if beat not in self.spans:
                raise ValueError(f"no beat {beat!r}; there are {', '.join(self.spans)}")
            a, z = self.spans[beat]
            first, last = round(a * fps), min(round(z * fps), self.frame_count("film", fps)) - 1
        self.frames("film", str(out), first, last, stage, engine, fps, force)
        return out

    def video(self, stage):
        out, fps = self.root / "renders" / stage, TIERS[stage].fps or self.fps
        want = self.frame_count("film", fps)
        missing = [i for i in range(want) if not (out / f"{i:05d}.png").exists()]
        if missing:
            raise ValueError(f"{len(missing)} of {want} frames are missing, first {missing[0]}; run {stage} again")
        path = out.with_suffix(".mp4")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(fps), "-i", str(out / "%05d.png"),
                        "-frames:v", str(want), "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", str(path)],
                       check=True)
        return path

    def export_events(self):
        rows = [(a, name, "beat") for name, (a, _) in self.spans.items()]
        rows += [(t, name, f"event in {beat}") for t, name, beat in self.events]
        path = self.root / "events.csv"
        with open(path, "w", newline="", encoding="utf-8") as f:
            out = csv.writer(f, lineterminator="\n")
            out.writerow(["seconds", "frame", "name", "kind"])
            out.writerows([f"{t:.3f}", round(t * self.fps), name, kind] for t, name, kind in sorted(rows))
        return path

    def export_anchors(self):
        """Track every anchor in titles.json on screen, once per frame. Nothing is rendered."""
        import bpy
        from bpy_extras.object_utils import world_to_camera_view
        from mathutils import Vector
        text = json.loads((self.root / "titles.json").read_text(encoding="utf-8"))
        names = sorted({t["anchor"] for t in text["titles"] if t.get("anchor")})
        pose = self.build("film", "final")
        missing = [n for n in names if n not in bpy.data.objects]
        if missing:
            raise ValueError(f"no object named {', '.join(missing)}; see bpy.data.objects")
        tracks, scene = {n: [] for n in names}, bpy.context.scene
        for i in range(self.frame_count("film", self.fps) + 1):
            pose(min(i / self.fps / self.seconds, 1.0))
            bpy.context.view_layer.update()
            for n in names:
                o = bpy.data.objects[n]
                centre = sum((Vector(c) for c in o.bound_box), Vector()) / 8 if o.type == "MESH" else Vector()
                x, y, depth = world_to_camera_view(scene, scene.camera, o.matrix_world @ centre)
                tracks[n].append([round(x, 5), round(1 - y, 5)] if depth > 0 else None)
        path = self.root / "anchors.json"
        path.write_text(json.dumps({
            "seconds": self.seconds, "fps": self.fps, "beats": self.spans,
            "stages": {k: TIERS[k].fps or self.fps for k in ("motion", "final")},
            "storyboard": {n: t for n, t, _ in self.board()}, "anchors": tracks}), encoding="utf-8")
        return path

    def main(self, argv=None):
        p = argparse.ArgumentParser(description="Render a film stage by stage. See BLENDER_FILM_WORKFLOW.md.")
        sub = p.add_subparsers(dest="stage", required=True)
        for name in ("storyboard", "looks", "stills", "motion", "final", "video", "titles", "events", "check"):
            s = sub.add_parser(name)
            if name in ("storyboard", "looks", "stills"):
                s.add_argument("--only", nargs="+", type=int, metavar="N", help="storyboard frame numbers")
            if name == "stills":
                s.add_argument("--at", nargs="+", type=float, metavar="T", help="times in seconds")
            if name in ("motion", "final"):
                s.add_argument("--beat", help="only this beat")
                s.add_argument("--force", action="store_true", help="render frames that already exist")
            if name == "final":
                s.add_argument("--test", action="store_true", help="only 3 stills, before the full run")
            if name == "video":
                s.add_argument("of", choices=("motion", "final"))
            if name in ("storyboard", "looks", "stills", "motion", "final"):
                s.add_argument("--engine", choices=("cycles", "eevee"))
            if name in ("stills", "motion", "final"):
                s.add_argument("--look", choices=self.looks, default=self.looks[0])
        a = p.parse_args(script_args() if argv is None else argv)
        self.look = getattr(a, "look", self.look)
        try:
            if a.stage == "check":
                bad = self.check("film")
                if bad:
                    p.exit(1, "depends on earlier poses: " + ", ".join(bad) + "\n")
                out = "ok"
            elif a.stage == "storyboard":
                out = self.storyboard(a.only, a.engine)
            elif a.stage == "looks":
                out = self.look_test(a.only, a.engine)
            elif a.stage == "stills":
                out = self.polished(a.only, a.at, a.engine)
            elif a.stage == "final" and a.test:
                out = self.final_test(a.engine)
            elif a.stage in ("motion", "final"):
                out = self.run(a.stage, a.beat, a.force, a.engine)
            elif a.stage == "video":
                out = self.video(a.of)
            elif a.stage == "titles":
                out = self.export_anchors()
            else:
                out = self.export_events()
        except (ValueError, FileNotFoundError) as e:
            p.error(str(e))
        print(f"{a.stage}: {out}")
