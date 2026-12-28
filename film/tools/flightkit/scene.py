# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2025 Sun Devil Rocketry, 2026 Bjorn Bengtsson
"""Scene helpers: materials, area lights, camera aim and render settings."""
import bpy
from mathutils import Matrix, Vector

from .tiers import TIERS


def material(name, color, rough=0.45, metal=0.0, emit=0.0, alpha=1.0):
    """Principled material. Reuses and updates the material of that name."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if not m.node_tree:
        m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Emission Color"].default_value = (*color, 1)
    p.inputs["Emission Strength"].default_value = emit
    p.inputs["Alpha"].default_value = alpha
    return m


def look_at(loc, target, up=(0, 0, 1), roll=0.0):
    """World matrix at loc with -Z toward target and +Y toward up.

    roll is in radians, about the view axis. If the view runs along up, +Y or +X
    is used instead, so looking straight down has a defined orientation.
    """
    loc, target = Vector(loc), Vector(target)
    forward = target - loc
    if forward.length < 1e-9:
        raise ValueError("look_at: location and target are the same point")
    forward.normalize()
    for u in (up, (0, 1, 0), (1, 0, 0)):
        right = forward.cross(Vector(u).normalized())
        if right.length > 1e-4:
            break
    right.normalize()
    rot = Matrix((right, right.cross(forward), -forward)).transposed().to_4x4()
    return Matrix.Translation(loc) @ rot @ Matrix.Rotation(roll, 4, "Z")


def aim(obj, loc, target, up=(0, 0, 1), roll=0.0):
    obj.matrix_world = look_at(loc, target, up, roll)


def area(name, loc, target, size, power, size_y=None, color=(1, 1, 1), collection=None):
    """Area light at loc, facing target. size_y makes it a strip."""
    d = bpy.data.lights.new(name, "AREA")
    d.energy, d.size, d.color = power, size, color
    if size_y:
        d.shape, d.size_y = "RECTANGLE", size_y
    o = bpy.data.objects.new(name, d)
    (collection or bpy.context.collection).objects.link(o)
    aim(o, loc, target)
    return o


def camera(loc, target, lens=50, fstop=None, up=(0, 0, 1), roll=0.0, scene=None):
    """Pose the scene camera, creating it if needed. fstop focuses on target."""
    scene = scene or bpy.context.scene
    cam = scene.camera
    if cam is None:
        cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
        scene.collection.objects.link(cam)
        scene.camera = cam
    d = cam.data
    d.lens = lens
    d.dof.use_dof = fstop is not None
    if fstop is not None:
        d.dof.aperture_fstop = fstop
        d.dof.focus_distance = (Vector(target) - Vector(loc)).length
    aim(cam, loc, target, up, roll)
    return cam


def use_gpu():
    """Turn on the first Cycles GPU backend with a device. Returns its name or None."""
    addon = bpy.context.preferences.addons.get("cycles")
    if addon is None:
        return None
    prefs = addon.preferences
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
        except TypeError:  # not built for this platform
            continue
        prefs.refresh_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            return kind
    prefs.compute_device_type = "NONE"
    return None


def apply_tier(name, scene=None, engine=None, view_layer=None):
    """Set resolution, samples and, for grey, a clay override on one view layer."""
    scene = scene or bpy.context.scene
    tier = TIERS[name]
    r = scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = tier.width, tier.height, 100
    if engine:
        r.engine = {"cycles": "CYCLES", "eevee": "BLENDER_EEVEE"}[engine]
    scene.cycles.samples = tier.samples
    scene.cycles.use_denoising = True
    scene.eevee.taa_render_samples = tier.samples
    layer = view_layer or scene.view_layers[0]
    current = layer.material_override
    if tier.clay:
        layer.material_override = material("flightkit clay", (0.35, 0.35, 0.35), 0.8)
    elif current and current.name.startswith("flightkit clay"):
        layer.material_override = None
    return tier


def new_scene(tier="grey", engine="cycles", fps=30, background=(0, 0, 0)):
    """Replace the open file with an empty scene, ready to render."""
    # not read_factory_settings: that would also switch off the user's addons
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
    scene = bpy.context.scene
    apply_tier(tier, scene, engine)
    scene.render.fps = fps
    scene.render.use_persistent_data = True
    scene.cycles.max_bounces = 6
    if engine == "cycles":
        scene.cycles.device = "GPU" if use_gpu() else "CPU"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    world = bpy.data.worlds.new("world")
    scene.world = world
    if not world.node_tree:
        world.use_nodes = True
    # flat ambient in grey, so framing stays readable
    color = (0.25, 0.25, 0.25) if TIERS[tier].clay else background
    world.node_tree.nodes["Background"].inputs[0].default_value = (*color, 1)
    return scene
