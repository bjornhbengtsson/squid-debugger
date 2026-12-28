# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Bjorn Bengtsson
"""Turn an AttitudeTrack into Blender keyframes."""
import bpy


def write_curves(obj, data_path, frames, rows, interpolation="LINEAR"):
    """Replace the F-Curves of data_path with one key per frame."""
    data = obj.animation_data_create()
    if data.action is None:
        data.action = bpy.data.actions.new(obj.name)
    kind = bpy.types.Keyframe.bl_rna.properties["interpolation"].enum_items[interpolation].value
    for i, values in enumerate(zip(*rows)):
        curve = data.action.fcurve_ensure_for_datablock(obj, data_path, index=i)
        points = curve.keyframe_points
        points.clear()
        points.add(len(frames))
        points.foreach_set("co", [x for pair in zip(frames, values) for x in pair])
        points.foreach_set("interpolation", [kind] * len(frames))
        curve.update()


def bake_attitude(obj, track, frame_start=1, fps=None, speed=1.0):
    """Key obj's rotation from track, one key per frame. Returns the last frame.

    The first row of the log lands on frame_start. Existing rotation keys on obj
    are replaced. The rotation is relative to obj's parent, if it has one.
    """
    if speed <= 0:
        raise ValueError("speed must be positive")
    r = bpy.context.scene.render
    fps = fps or r.fps / r.fps_base
    count = int(track.duration / speed * fps + 1e-6) + 1
    frames = [frame_start + i for i in range(count)]
    rows, last = [], None
    for i in range(count):
        q = track(track.t[0] + i / fps * speed)
        # slerp may return the other sign; a flip between keys would spin the object
        if last and sum(a * b for a, b in zip(last, q)) < 0:
            q = tuple(-c for c in q)
        rows.append(q)
        last = q
    obj.rotation_mode = "QUATERNION"
    write_curves(obj, "rotation_quaternion", frames, rows)
    return frames[-1]
