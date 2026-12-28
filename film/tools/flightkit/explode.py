# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2025 Sun Devil Rocketry, 2026 Bjorn Bengtsson
"""Exploded assemblies: parts lift along an axis and settle in a wave."""
import bpy
from mathutils import Matrix, Vector

from .curves import ease


def bounds(objects):
    """World-space (low, high) corners of the objects and their children."""
    seen = {o for obj in objects for o in (obj, *obj.children_recursive)}
    points = [o.matrix_world @ Vector(c) for o in seen if o.type == "MESH" for c in o.bound_box]
    if not points:
        raise ValueError("bounds: no mesh objects")
    return (Vector(map(min, zip(*points))), Vector(map(max, zip(*points))))


class Exploded:
    """Remember where parts sit, then pull them apart by any amount.

    parts     objects, in any parent arrangement except parts parented to parts
    lift      distance for each part: a number, or a function of the object
    axis      direction the parts lift
    wave      0 to 1: how much later the last part moves than the first
    wave_axis direction the wave travels
    frame     object whose space axis and wave_axis are in; move it and the
              whole assembly follows. None means world space.
    """

    def __init__(self, parts, lift=1.0, axis=(0, 0, 1), wave=0.35, wave_axis=(1, 0, 0), frame=None):
        self.parts = list(parts)
        if not self.parts:
            raise ValueError("Exploded: no parts")
        chosen = set(self.parts)
        for o in self.parts:
            p = o.parent
            while p:
                if p in chosen:
                    raise ValueError(f"Exploded: {o.name} is parented to {p.name}, which is also a part")
                p = p.parent
        bpy.context.view_layer.update()
        self.frame, self.wave = frame, wave
        self.axis = Vector(axis).normalized()
        to_frame = frame.matrix_world.inverted() if frame else Matrix()
        self.rest = [to_frame @ o.matrix_world for o in self.parts]
        self.lift = [lift(o) if callable(lift) else lift for o in self.parts]
        along = [m.translation.dot(Vector(wave_axis).normalized()) for m in self.rest]
        lo, span = min(along), max(along) - min(along)
        self.phase = [(a - lo) / span if span > 1e-9 else 0.0 for a in along]

    def pose(self, amount):
        """amount 0 = assembled, 1 = fully apart."""
        if self.frame:
            bpy.context.view_layer.update()
        base = self.frame.matrix_world if self.frame else Matrix()
        for o, rest, lift, phase in zip(self.parts, self.rest, self.lift, self.phase):
            k = ease(amount * (1 + self.wave) - self.wave * phase)
            o.matrix_world = base @ Matrix.Translation(self.axis * lift * k) @ rest
