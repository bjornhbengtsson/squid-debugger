# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2025 Sun Devil Rocketry, 2026 Bjorn Bengtsson
"""Shots as pure functions of u, with a command line for stills and frames.

    film = Film()

    @film.shot(seconds=4)
    def assemble():
        ...build the scene once...
        def pose(u):            # u runs from 0 (first frame) to 1 (last frame)
            ...place everything for u...
        return pose

    if __name__ == "__main__":
        film.main()

pose(u) must set everything it animates from u alone. Then a still, a playblast
and the final render all show the same motion, and frames can render in any
order. --check tests that.
"""
import argparse
import json
import os
import sys

import bpy

from .scene import new_scene
from .tiers import TIERS


def script_args(argv=None):
    """Arguments for this script, under `blender -P x.py -- args` or `python x.py args`."""
    argv = sys.argv if argv is None else argv
    if "--" in argv:
        return argv[argv.index("--") + 1:]
    return argv[1:] if bpy.app.module else []


def snapshot():
    """What the pose sets, for every object: place, visibility, light and camera."""
    bpy.context.view_layer.update()
    out = {}
    for o in bpy.data.objects:
        row = [x for r in o.matrix_world for x in r] + [float(o.hide_render)]
        if o.type == "LIGHT":
            row += [o.data.energy, *o.data.color]
        elif o.type == "CAMERA":
            d = o.data
            row += [d.lens, d.shift_x, d.shift_y, d.dof.focus_distance, d.dof.aperture_fstop]
        out[o.name] = row
    return out


class Film:
    def __init__(self, fps=30, background=(0, 0, 0)):
        self.fps, self.background = fps, background
        self.shots = {}

    def shot(self, seconds, name=None):
        """Register a builder: it makes the scene and returns pose(u)."""
        def add(build):
            self.shots[name or build.__name__] = (build, seconds)
            return build
        return add

    def frame_count(self, shot, fps=None):
        return max(round(self.shots[shot][1] * (fps or self.fps)), 1)

    def _u(self, i, count, fps):
        return i / max(count - 1, 1)

    def build(self, shot, tier="grey", engine=None, fps=None):
        t = TIERS[tier]
        new_scene(tier, engine or t.engine, fps or t.fps or self.fps, self.background)
        return self.shots[shot][0]()

    def check(self, shot):
        """Names of objects whose pose at u depends on the poses before it."""
        pose = self.build(shot)
        bad = set()
        for u in (0.0, 0.37, 0.8, 1.0):
            seen = []
            for before in (0.0, 1.0):
                pose(before)
                pose(u)
                seen.append(snapshot())
            a, b = seen
            bad |= a.keys() ^ b.keys()
            bad |= {n for n in a.keys() & b.keys() if any(abs(p - q) > 1e-4 for p, q in zip(a[n], b[n]))}
        return sorted(bad)

    @staticmethod
    def _render(pose, u, path):
        # write under another name first, so an interrupted frame is never kept
        part = path[:-4] + ".part" + path[-4:]
        pose(u)
        scene = bpy.context.scene
        image = scene.render.image_settings
        image.file_format = "JPEG" if path.endswith(".jpg") else "PNG"
        if image.file_format == "JPEG":
            image.quality = 88
        scene.render.filepath = part
        bpy.ops.render.render(write_still=True)
        os.replace(part, path)

    def stills(self, shot, at, out, tier="grey", engine=None):
        if any(not 0 <= u <= 1 for u in at):
            raise ValueError("stills are placed by u, from 0 to 1")
        os.makedirs(out, exist_ok=True)
        pose = self.build(shot, tier, engine)
        paths = [os.path.abspath(os.path.join(out, f"{shot}_{tier}_u{u:.3f}.png")) for u in at]
        for u, path in zip(at, paths):
            self._render(pose, u, path)
        return paths

    def frames(self, shot, out, first=0, last=None, tier="grey", engine=None,
               fps=None, force=False):
        """Render frames first to last, inclusive. Finished frames are skipped.

        The folder records its settings, so a different shot or tier is refused
        instead of being mixed in. It cannot tell that your code changed: use
        force after editing a shot.
        """
        engine, fps = engine or TIERS[tier].engine, fps or TIERS[tier].fps or self.fps
        count = self.frame_count(shot, fps)
        last = count - 1 if last is None else last
        if not 0 <= first <= last < count:
            raise ValueError(f"{shot} has frames 0 to {count - 1}; asked for {first} to {last}")
        os.makedirs(out, exist_ok=True)
        note = os.path.join(out, "render.json")
        want = {"shot": shot, "tier": tier, "engine": engine, "fps": fps, "count": count}
        if os.path.exists(note) and not force:
            with open(note, encoding="utf-8") as f:
                have = json.load(f)
            if have != want:
                raise ValueError(f"{out} holds a different render {have}; use another folder or --force")
        with open(note, "w", encoding="utf-8") as f:
            json.dump(want, f)
        paths = [os.path.abspath(os.path.join(out, f"{i:05d}.png")) for i in range(first, last + 1)]
        todo = [(i, p) for i, p in enumerate(paths, first) if force or not os.path.exists(p)]
        if todo:
            pose = self.build(shot, tier, engine, fps)
            for i, path in todo:
                self._render(pose, self._u(i, count, fps), path)
        return paths

    def main(self, argv=None):
        p = argparse.ArgumentParser(description="Render a shot.")
        p.add_argument("--shot", choices=self.shots, default=next(iter(self.shots)))
        what = p.add_mutually_exclusive_group(required=True)
        what.add_argument("--still", nargs="+", type=float, metavar="U", help="render stills at these u, 0 to 1")
        what.add_argument("--frames", nargs="*", type=int, metavar="N",
                          help="render the shot, or only frames FIRST LAST")
        what.add_argument("--check", action="store_true", help="test that the pose depends only on u")
        p.add_argument("--tier", choices=TIERS, default="grey")
        p.add_argument("--engine", choices=("cycles", "eevee"), help="default: the tier's own")
        p.add_argument("--fps", type=int, help="default: the tier's own, or the film's")
        p.add_argument("--out", default="out")
        p.add_argument("--force", action="store_true", help="render frames that already exist")
        a = p.parse_args(script_args() if argv is None else argv)
        if not bpy.app.background:
            p.error("run this in background mode (blender -b): it replaces the open file")
        try:
            if a.check:
                bad = self.check(a.shot)
                print("depends on earlier poses: " + ", ".join(bad) if bad else f"{a.shot}: ok")
                sys.exit(1 if bad else 0)
            if a.still:
                self.stills(a.shot, a.still, a.out, a.tier, a.engine)
            elif len(a.frames) in (0, 2):
                self.frames(a.shot, a.out, *a.frames, tier=a.tier, engine=a.engine, fps=a.fps, force=a.force)
            else:
                p.error("--frames takes nothing, or FIRST LAST")
        except ValueError as e:
            p.error(str(e))
