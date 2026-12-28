# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Bjorn Bengtsson
"""Operators and the Flightkit tab in the 3D viewport sidebar."""
import math

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty
from bpy_extras.io_utils import ImportHelper
from mathutils import Vector

from . import attitude, explode, playback, scene
from .tiers import TIERS

TIER_ITEMS = [(k, k.capitalize(), f"{t.about} ({t.width}x{t.height}, {t.samples} samples)")
              for k, t in TIERS.items()]


def selection_centre(context):
    """Middle and radius of the selected meshes, or the 3D cursor and 1."""
    objects = [o for o in context.selected_objects if o.type not in {"CAMERA", "LIGHT"}]
    try:
        lo, hi = explode.bounds(objects)
    except ValueError:
        return context.scene.cursor.location.copy(), 1.0
    return (lo + hi) / 2, max((hi - lo).length / 2, 1e-3)


class FLIGHTKIT_OT_apply_tier(bpy.types.Operator):
    """Set render resolution, samples and the clay override"""
    bl_idname = "flightkit.apply_tier"
    bl_label = "Apply Quality Tier"
    bl_options = {"REGISTER", "UNDO"}

    tier: EnumProperty(name="Tier", items=TIER_ITEMS)

    @classmethod
    def description(cls, _context, properties):
        return TIERS[properties.tier].about

    def execute(self, context):
        scene.apply_tier(self.tier, context.scene, view_layer=context.view_layer)
        return {"FINISHED"}


class FLIGHTKIT_OT_add_area(bpy.types.Operator):
    """Add an area light facing the selected meshes, or the 3D cursor"""
    bl_idname = "flightkit.add_area"
    bl_label = "Add Aimed Area Light"
    bl_options = {"REGISTER", "UNDO"}

    azimuth: FloatProperty(name="Azimuth", subtype="ANGLE", default=math.radians(-45))
    elevation: FloatProperty(name="Elevation", subtype="ANGLE", default=math.radians(45),
                             min=-math.pi / 2, max=math.pi / 2)
    distance: FloatProperty(name="Distance", description="In multiples of the selection radius", default=3, min=0.1)
    size: FloatProperty(name="Size", description="In multiples of the selection radius", default=1.5, min=0.01)
    strip: FloatProperty(name="Strip", description="Height divided by width", default=1, min=0.01)
    power: FloatProperty(name="Power", unit="POWER", default=100, min=0)

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT"

    def execute(self, context):
        centre, radius = selection_centre(context)
        c = math.cos(self.elevation)
        way = Vector((c * math.cos(self.azimuth), c * math.sin(self.azimuth), math.sin(self.elevation)))
        size = self.size * radius
        scene.area("Area", centre + way * self.distance * radius, centre, size, self.power, size * self.strip)
        return {"FINISHED"}


class FLIGHTKIT_OT_aim_camera(bpy.types.Operator):
    """Turn the scene camera toward the selected meshes, or the 3D cursor, and focus there"""
    bl_idname = "flightkit.aim_camera"
    bl_label = "Aim Camera"
    bl_options = {"REGISTER", "UNDO"}

    roll: FloatProperty(name="Roll", subtype="ANGLE")

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and context.scene.camera is not None

    def execute(self, context):
        cam = context.scene.camera
        centre, _ = selection_centre(context)
        loc = cam.matrix_world.translation.copy()
        try:
            scene.aim(cam, loc, centre, roll=self.roll)
        except ValueError:
            self.report({"ERROR"}, "The camera is at the target")
            return {"CANCELLED"}
        cam.data.dof.focus_distance = (centre - loc).length
        return {"FINISHED"}


class FLIGHTKIT_OT_bake_explode(bpy.types.Operator):
    """Key the selected parts from exploded to assembled. Replaces their location keys"""
    bl_idname = "flightkit.bake_explode"
    bl_label = "Bake Assembly"
    bl_options = {"REGISTER", "UNDO"}

    lift: FloatProperty(name="Lift", description="How far each part lifts", subtype="DISTANCE", default=2)
    axis: EnumProperty(name="Axis", items=[(a, a, "") for a in "XYZ"], default="Z")
    wave: FloatProperty(name="Wave", description="How much later the last part lands", default=0.35, min=0, max=1)
    wave_axis: EnumProperty(name="Wave Axis", items=[(a, a, "") for a in "XYZ"], default="X")
    seconds: FloatProperty(name="Seconds", default=3, min=0.1)
    reverse: BoolProperty(name="Take Apart", description="Start assembled and end exploded")

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and context.selected_objects

    def execute(self, context):
        unit = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}
        parts = [o for o in context.selected_objects if o.type not in {"CAMERA", "LIGHT"}]
        try:
            rig = explode.Exploded(parts, self.lift, unit[self.axis], self.wave, unit[self.wave_axis])
        except ValueError as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        r = context.scene.render
        count = max(round(self.seconds * r.fps / r.fps_base), 1)
        start = context.scene.frame_current
        rows = {o: [] for o in parts}
        for i in range(count + 1):
            rig.pose(i / count if self.reverse else 1 - i / count)
            for o in parts:
                rows[o].append(tuple(o.location))
        rig.pose(0)
        for o in parts:
            playback.write_curves(o, "location", [start + i for i in range(count + 1)], rows[o])
        context.scene.frame_end = max(context.scene.frame_end, start + count)
        context.scene.frame_set(start)
        return {"FINISHED"}


class FLIGHTKIT_OT_import_attitude(bpy.types.Operator, ImportHelper):
    """Key the active object's rotation from a CSV of quaternions. Replaces its rotation keys"""
    bl_idname = "flightkit.import_attitude"
    bl_label = "Import Attitude CSV"
    bl_options = {"REGISTER", "UNDO"}

    filename_ext = ".csv"
    filter_glob: StringProperty(default="*.csv", options={"HIDDEN"})
    columns: StringProperty(name="Columns", description="Header names for time, w, x, y, z",
                            default=",".join(attitude.COLUMNS))
    time_scale: FloatProperty(name="Seconds per Unit", description="0.001 if the log is in milliseconds",
                              default=1, min=1e-9, precision=6)
    world: EnumProperty(name="World", items=[("ENU", "ENU", "X east, Y north, Z up"),
                                             ("NED", "NED", "X north, Y east, Z down")])
    body: EnumProperty(name="Body", items=[("FLU", "FLU", "X forward, Y left, Z up"),
                                           ("FRD", "FRD", "X forward, Y right, Z down")])
    world_to_body: BoolProperty(name="World to Body", description="The log holds the inverse rotation")
    speed: FloatProperty(name="Speed", description="2 plays twice as fast", default=1, min=0.001)
    frame_start: IntProperty(name="Start Frame", default=1)

    @classmethod
    def poll(cls, context):
        return context.object is not None and context.mode == "OBJECT"

    def execute(self, context):
        columns = [c.strip() for c in self.columns.split(",")]
        if len(columns) != 5:
            self.report({"ERROR"}, "Columns needs five names: time, w, x, y, z")
            return {"CANCELLED"}
        try:
            track = attitude.load_csv(self.filepath, columns, self.time_scale, world=self.world,
                                      body=self.body, world_to_body=self.world_to_body)
        except (OSError, ValueError) as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        last = playback.bake_attitude(context.object, track, self.frame_start, speed=self.speed)
        context.scene.frame_end = max(context.scene.frame_end, last)
        self.report({"INFO"}, f"{len(track.t)} rows, {track.duration:.2f} s, frames {self.frame_start} to {last}")
        return {"FINISHED"}


class FLIGHTKIT_PT_main(bpy.types.Panel):
    bl_label = "Flightkit"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Flightkit"

    def draw(self, _context):
        col = self.layout.column()
        col.label(text="Quality")
        row = col.row(align=True)
        for key, label, _ in TIER_ITEMS:
            row.operator(FLIGHTKIT_OT_apply_tier.bl_idname, text=label).tier = key
        col.separator()
        col.label(text="Selection")
        col.operator(FLIGHTKIT_OT_aim_camera.bl_idname, icon="CAMERA_DATA")
        col.operator(FLIGHTKIT_OT_add_area.bl_idname, icon="LIGHT_AREA")
        col.operator(FLIGHTKIT_OT_bake_explode.bl_idname, icon="MOD_EXPLODE")
        col.separator()
        col.label(text="Active Object")
        col.operator(FLIGHTKIT_OT_import_attitude.bl_idname, icon="IMPORT")


register, unregister = bpy.utils.register_classes_factory((
    FLIGHTKIT_OT_apply_tier,
    FLIGHTKIT_OT_add_area,
    FLIGHTKIT_OT_aim_camera,
    FLIGHTKIT_OT_bake_explode,
    FLIGHTKIT_OT_import_attitude,
    FLIGHTKIT_PT_main,
))
