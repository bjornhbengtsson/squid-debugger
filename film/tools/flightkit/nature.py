# SPDX-License-Identifier: GPL-3.0-or-later
"""Landscapes to put real hardware in: desert, dunes and Mars. One unit is a metre.

    land = nature.landscape("desert", seed=3, flat=12)      # flat: radius of level ground at the origin
    nature.sky("desert", elevation=12, rotation=60)
    rocket.location.z = land.height_at(0, 0)

Everything is generated from the seed, so a film renders the same ground every time. For a real place, pass
heights: a square array of metres, such as elevation data read with another tool.
No mountains, trees, grass or water. Up close, add photographed textures (Poly Haven is CC0).
"""
import math
from typing import NamedTuple

import bpy
import numpy as np
from mathutils import Vector, noise


class Look(NamedTuple):
    relief: float           # metres from lowest to highest
    erosion: int            # passes
    low: tuple              # linear RGB: flat ground
    high: tuple             # the same ground, patches
    steep: tuple            # exposed rock
    rocks: int
    ripples: float          # strength of wind ripples
    haze: tuple
    haze_km: float          # distance at which haze hides about two thirds
    strata: float = 0.0     # strength of colour bands in cliffs


LOOKS = {
    "desert": Look(45, 14, (0.36, 0.22, 0.125), (0.27, 0.155, 0.085), (0.20, 0.095, 0.05), 2600, 0.0,
                   (0.62, 0.55, 0.50), 2.4, 1.0),
    "dunes": Look(26, 0, (0.55, 0.30, 0.13), (0.48, 0.25, 0.10), (0.50, 0.26, 0.11), 0, 1.0,
                  (0.70, 0.60, 0.50), 2.0),
    "mars": Look(34, 8, (0.30, 0.115, 0.05), (0.22, 0.08, 0.036), (0.13, 0.052, 0.03), 4200, 0.35,
                 (0.55, 0.33, 0.20), 0.9, 0.6),
}


# ---- height fields: numpy only
def _smooth(t):
    return t * t * t * (t * (t * 6 - 15) + 10)


def _perlin(x, y, rng):
    """Gradient noise, about -0.7 to 0.7, at the given coordinates."""
    angle = rng.random((256, 256)) * 2 * np.pi
    xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - xi, y - yi

    def corner(i, j):
        a = angle[(xi + i) & 255, (yi + j) & 255]
        return np.cos(a) * (fx - i) + np.sin(a) * (fy - j)
    u, v = _smooth(fx), _smooth(fy)
    low = corner(0, 0) + u * (corner(1, 0) - corner(0, 0))
    high = corner(0, 1) + u * (corner(1, 1) - corner(0, 1))
    return low + v * (high - low)


def _fbm(x, y, rng, octaves=8, ridged=False):
    total, weight = np.zeros_like(x), 1.0
    for i in range(octaves):
        n = _perlin(x * 2 ** i, y * 2 ** i, rng)
        total += weight * ((1 - 2.4 * np.abs(n)) ** 2 if ridged else n)
        weight *= 0.48
    return total


def _unit(h):
    return (h - h.min()) / max(float(np.ptp(h)), 1e-9)


def erode(h, cell, passes):
    """Cut valleys where water collects, then let slopes steeper than about 40 degrees slump."""
    h, n = h.astype(float).copy(), h.shape[0]
    step = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
    dist = np.array([math.hypot(*s) for s in step]) * cell
    index = np.arange(n * n).reshape(n, n)
    for _ in range(passes):
        padded = np.pad(h, 1, constant_values=np.inf)
        around = np.stack([padded[1 + i:n + 1 + i, 1 + j:n + 1 + j] for i, j in step])
        lowest = around.min(0)
        pit = (h <= lowest)
        pit[[0, -1]] = pit[:, [0, -1]] = False
        h[pit] = lowest[pit] + 1e-3 * cell                                   # fill, so water keeps moving
        drop = (h - around) / dist[:, None, None]
        way = drop.argmax(0)
        slope = np.maximum(np.take_along_axis(drop, way[None], 0)[0], 0)
        di, dj = np.array(step).T
        to = (np.clip(index // n + di[way], 0, n - 1) * n + np.clip(index % n + dj[way], 0, n - 1)).ravel()
        water, target, flat = [1.0] * (n * n), to.tolist(), slope.ravel() > 0
        for i in np.argsort(-h, axis=None).tolist():                         # highest first
            if flat[i]:
                water[target[i]] += water[i]
        cut = 0.10 * cell * np.sqrt(np.array(water).reshape(n, n)) * slope
        h -= np.minimum(cut, 0.45 * slope * cell)
        for axis in (0, 1):                                                  # slumping moves ground, never makes it
            d = np.diff(h, axis=axis)
            move = np.sign(d) * np.maximum(np.abs(d) - 0.84 * cell, 0) * 0.25
            a, b = [slice(None)] * 2, [slice(None)] * 2
            a[axis], b[axis] = slice(0, -1), slice(1, None)
            h[tuple(a)] += move
            h[tuple(b)] -= move
    return h


def heights(kind, size=600.0, res=512, seed=1, relief=None, flat=0.0):
    """A res by res array of heights in metres, first axis x. The origin is at height 0."""
    look = LOOKS[kind]
    relief = look.relief if relief is None else relief
    rng = np.random.default_rng(seed)
    axis = np.linspace(-size / 2, size / 2, res)
    x, y = np.meshgrid(axis, axis, indexing="ij")
    r = np.hypot(x, y) / (size / 2)
    offset = rng.random(2) * 90 + 10
    u, v = x / 300 + offset[0], y / 300 + offset[1]
    wx, wy = _fbm(u, v, rng, 4), _fbm(u + 7, v + 3, rng, 4)
    if kind == "dunes":
        # long windward back, short slip face, crests bent by the warp
        phase = (x / 85 + 2.2 * wx + 0.35 * wy) % 1.0
        profile = np.where(phase < 0.74, _smooth(phase / 0.74), 1 - _smooth((phase - 0.74) / 0.26))
        h = profile * (0.35 + 0.65 * _unit(_fbm(u * 1.4, v * 1.4, rng, 3))) + 0.9 * _unit(_fbm(u * 0.6, v * 0.6, rng, 2))
    else:
        # plain in the middle, buttes and ridges toward the edge
        plain = 0.10 * _fbm(u * 2, v * 2, rng, 7)
        far = _unit(_fbm(u * 1.5 + 0.4 * wx, v * 1.5 + 0.4 * wy, rng, 7))
        butte = _smooth(np.clip((far - 0.50) / 0.13, 0, 1)) * (0.7 + 0.5 * far)
        h = plain + butte * _smooth(np.clip((r - 0.32) / 0.4, 0, 1))
    h = _unit(h) * relief
    if look.erosion:
        h = _unit(erode(h, size / (res - 1), look.erosion)) * relief
        # erosion leaves cliffs smooth; break them up in proportion to how steep they are
        steep = np.clip(np.hypot(*np.gradient(h, size / (res - 1))) - 0.25, 0, 1.2)
        h += steep * 0.030 * relief ** 0.5 * 5 * _fbm(u * 14, v * 14, rng, 5, ridged=True)
    middle = h[res // 2 - 1:res // 2 + 1, res // 2 - 1:res // 2 + 1].mean()
    h -= middle
    if flat:
        h *= _smooth(np.clip((np.hypot(x, y) - flat) / (2.5 * flat), 0, 1))
    return h


# ---- Blender
class Land:
    """obj: the ground. rocks: the scatter object, or None."""

    def __init__(self, obj, rocks, h, size):
        self.obj, self.rocks, self.heights, self.size = obj, rocks, h, size

    def height_at(self, x, y):
        """Height of the rendered ground, in metres, before obj is moved."""
        n = self.heights.shape[0]
        a, b = [min(max((c / self.size + 0.5) * (n - 1), 0), n - 1.000001) for c in (x, y)]
        i, j, s, t = int(a), int(b), a % 1, b % 1
        h = self.heights
        return float((h[i, j] * (1 - s) + h[i + 1, j] * s) * (1 - t) + (h[i, j + 1] * (1 - s) + h[i + 1, j + 1] * s) * t)


def _tree(owner):
    if not owner.node_tree:
        owner.use_nodes = True
    owner.node_tree.nodes.clear()
    return owner.node_tree


def _ground_material(name, look, rock=False):
    mat = bpy.data.materials.new(name)
    t = _tree(mat)
    new, link = t.nodes.new, t.links.new

    def noise_at(scale, detail=8.0, stretch=None):
        n = new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, detail
        source = coord.outputs["Object"]
        if stretch:
            m = new("ShaderNodeMapping")
            m.inputs["Scale"].default_value = stretch
            link(source, m.inputs[0])
            source = m.outputs[0]
        link(source, n.inputs["Vector"])
        return n.outputs[0]

    def ramp(value, a, b, to0=0.0, to1=1.0):
        n = new("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP"
        link(value, n.inputs[0])
        for i, x in enumerate((a, b, to0, to1), 1):
            n.inputs[i].default_value = x
        return n.outputs[0]

    def mix(f, a, b, kind="MIX"):
        n = new("ShaderNodeMix")
        n.data_type, n.blend_type = "RGBA", kind
        for value, s in ((f, 0), (a, 6), (b, 7)):
            if isinstance(value, bpy.types.NodeSocket):
                link(value, n.inputs[s])
            else:
                n.inputs[s].default_value = (*value, 1) if isinstance(value, tuple) else value
        return n.outputs[2]

    def maths(op, a, b):
        n = new("ShaderNodeMath")
        n.operation = op
        for value, s in ((a, 0), (b, 1)):
            if isinstance(value, bpy.types.NodeSocket):
                link(value, n.inputs[s])
            else:
                n.inputs[s].default_value = value
        return n.outputs[0]

    coord, geo = new("ShaderNodeTexCoord"), new("ShaderNodeNewGeometry")
    split = new("ShaderNodeSeparateXYZ")
    link(geo.outputs["Normal"], split.inputs[0])
    if rock:
        color = mix(ramp(noise_at(1.7), 0.35, 0.65), look.steep, tuple(1.5 * c for c in look.steep))
        color = mix(ramp(split.outputs[2], 0.55, 0.95, 0, 0.55), color, look.low)     # dust settles on top
    else:
        color = mix(ramp(noise_at(0.035), 0.4, 0.62), look.low, look.high)
        rough = noise_at(0.9)
        color = mix(ramp(rough, 0.3, 0.75, 0, 0.45), color, tuple(0.55 * c for c in look.high))
        cliff = look.steep
        if look.strata:
            bands = noise_at(1.0, 4.0, (0.012, 0.012, 0.55))
            cliff = mix(ramp(bands, 0.42, 0.58, 0, look.strata), look.steep, tuple(2.0 * c for c in look.steep))
            cliff = mix(ramp(noise_at(1.0, 2.0, (0.02, 0.02, 1.6)), 0.55, 0.66, 0, 0.7 * look.strata), cliff,
                        tuple(0.5 * c for c in look.steep))
        slope = maths("ADD", split.outputs[2], maths("MULTIPLY", maths("SUBTRACT", noise_at(0.12), 0.5), 0.25))
        cliff = mix(ramp(noise_at(0.25, 10.0), 0.42, 0.6, 0, 0.6), cliff, tuple(0.45 * c for c in look.steep))
        color = mix(ramp(slope, 0.72, 0.88, 1, 0), color, cliff)

    bsdf = new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.92
    link(color, bsdf.inputs["Base Color"])
    grain = maths("ADD", noise_at(3.0, 12.0), maths("MULTIPLY", noise_at(0.35), 2.0))
    if look.ripples and not rock:
        wave = new("ShaderNodeTexWave")
        for key, x in (("Scale", 1.1), ("Distortion", 9.0), ("Detail", 3.0), ("Detail Scale", 0.22)):
            wave.inputs[key].default_value = x
        link(coord.outputs["Object"], wave.inputs["Vector"])
        patchy = maths("MULTIPLY", wave.outputs[1], ramp(noise_at(0.05, 3.0), 0.35, 0.62, 0.15, 1.0))
        grain = maths("ADD", maths("MULTIPLY", grain, 0.25), maths("MULTIPLY", patchy, look.ripples * 0.7))
    bump = new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.7, 0.05 if rock else 0.12
    link(grain, bump.inputs["Height"])
    link(bump.outputs[0], bsdf.inputs["Normal"])

    # Haze by camera distance: much cheaper than a volume, and free of noise.
    view, path = new("ShaderNodeCameraData"), new("ShaderNodeLightPath")
    fog = maths("SUBTRACT", 1.0, maths("POWER", math.e, maths("DIVIDE", view.outputs["View Distance"], -1000 * look.haze_km)))
    glow, blend, out = new("ShaderNodeEmission"), new("ShaderNodeMixShader"), new("ShaderNodeOutputMaterial")
    glow.name = "haze"
    glow.inputs[0].default_value = (*look.haze, 1)
    link(maths("MULTIPLY", fog, path.outputs["Is Camera Ray"]), blend.inputs[0])
    link(bsdf.outputs[0], blend.inputs[1])
    link(glow.outputs[0], blend.inputs[2])
    link(blend.outputs[0], out.inputs[0])
    return mat


def _rock(name, seed, mat, detail=4):
    """A boulder: a sphere cut by random planes, then roughened."""
    rng = np.random.default_rng(seed)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=detail, radius=1)
    obj = bpy.context.object
    obj.name = name
    planes = [(Vector(rng.normal(size=3)).normalized(), rng.uniform(0.55, 0.85)) for _ in range(11)]
    shift, squash = Vector(rng.uniform(-50, 50, 3)), Vector(rng.uniform((0.8, 0.65, 0.5), (1.2, 1.0, 0.8)))
    for v in obj.data.vertices:
        p = v.co.normalized()
        for normal, d in planes:
            over = p.dot(normal) - d
            if over > 0:
                p = p - normal * over * 0.92
        p *= 1 + 0.10 * noise.fractal(p * 1.6 + shift, 0.9, 2.0, 6)
        v.co = Vector(a * b for a, b in zip(p, squash))
    obj.data.materials.append(mat)
    obj.data.shade_smooth()
    obj.data.set_sharp_from_angle(angle=0.6)
    return obj


def _scatter(name, land, count, seed, mat, collection, clear):
    """Rocks as instances: thousands cost little more memory than six."""
    rng = np.random.default_rng(seed + 1000)
    kinds = bpy.data.collections.new(f"{name} kinds")
    for i in range(6):
        rock = _rock(f"{name} {i}", seed * 10 + i, mat)
        for c in list(rock.users_collection):
            c.objects.unlink(rock)
        kinds.objects.link(rock)
    # clumped, and denser near the origin, where the camera usually is
    clumps = rng.normal(0, land.size * 0.2, (max(count // 25, 1), 2))
    xy = clumps[rng.integers(len(clumps), size=count)] + rng.normal(0, land.size * 0.035, (count, 2))
    scale = np.minimum(0.07 * (1 + rng.pareto(1.7, count)), 2.6)
    keep = (np.abs(xy).max(1) < land.size * 0.49) & (np.hypot(*xy.T) > clear + scale)
    xy, scale = xy[keep], scale[keep]
    points = [(x, y, land.height_at(x, y) + 0.12 * s) for (x, y), s in zip(xy.tolist(), scale.tolist())]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], [])
    mesh.attributes.new("size", "FLOAT", "POINT").data.foreach_set("value", scale.astype(np.float32))
    turn = np.column_stack([rng.normal(0, 0.25, (len(xy), 2)), rng.uniform(0, 2 * np.pi, len(xy))])
    mesh.attributes.new("turn", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", turn.astype(np.float32).ravel())
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)

    tree = bpy.data.node_groups.new(name, "GeometryNodeTree")
    tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    new, link = tree.nodes.new, tree.links.new
    inp, out, put, info = (new(k) for k in ("NodeGroupInput", "NodeGroupOutput", "GeometryNodeInstanceOnPoints",
                                            "GeometryNodeCollectionInfo"))
    info.inputs[0].default_value = kinds
    info.inputs["Separate Children"].default_value = info.inputs["Reset Children"].default_value = True
    put.inputs["Pick Instance"].default_value = True
    link(inp.outputs[0], put.inputs["Points"])
    link(info.outputs[0], put.inputs["Instance"])
    for key, kind, socket in (("size", "FLOAT", "Scale"), ("turn", "FLOAT_VECTOR", "Rotation")):
        read = new("GeometryNodeInputNamedAttribute")
        read.data_type = kind
        read.inputs[0].default_value = key
        link(read.outputs[0], put.inputs[socket])
    link(put.outputs[0], out.inputs[0])
    obj.modifiers.new("Rocks", "NODES").node_group = tree
    return obj


def _far_ground(kind, h, size):
    """A coarse skirt from the edge out to 30 km, so the ground meets the sky at a real horizon."""
    n = h.shape[0]
    i = np.arange(0, n - 1)
    zero, last = np.zeros(n - 1, int), np.full(n - 1, n - 1)
    ex = np.concatenate([i, last, last - i, zero])
    ey = np.concatenate([zero, i, last, last - i])
    x, y, z = (ex / (n - 1) - 0.5) * size, (ey / (n - 1) - 0.5) * size, h[ex, ey]
    low, verts, m = float(np.percentile(z, 25)), [], len(ex)
    for grow, keep in ((1, 1), (1.15, 0.8), (1.6, 0.35), (2.5, 0.0), (12, 0.0), (60000 / size, 0.0)):
        verts.append(np.stack([x * grow, y * grow, low + (z - low) * keep], -1))
    a = np.arange(m)
    b = (a + 1) % m
    faces = [np.stack([k * m + b, k * m + a, (k + 1) * m + a, (k + 1) * m + b], -1) for k in range(5)]
    mesh = bpy.data.meshes.new(f"{kind} far")
    mesh.from_pydata(np.concatenate(verts).tolist(), [], np.concatenate(faces).tolist())
    mesh.shade_smooth()
    return mesh


def landscape(kind="desert", size=600.0, res=512, seed=1, relief=None, flat=0.0, rocks=None, height_map=None):
    """Build the ground. flat keeps that radius level and free of rocks, for a pad or a vehicle.

    height_map: a square array of heights in metres to use instead, first axis x. rocks: how many, or 0.
    """
    if kind not in LOOKS:
        raise ValueError(f"no landscape {kind!r}; there are {', '.join(LOOKS)}")
    look = LOOKS[kind]
    h = heights(kind, size, res, seed, relief, flat) if height_map is None else np.asarray(height_map, float)
    if h.ndim != 2 or h.shape[0] != h.shape[1] or h.shape[0] < 2:
        raise ValueError("height_map must be a square 2D array")
    n = h.shape[0]
    axis = np.linspace(-size / 2, size / 2, n)
    x, y = np.meshgrid(axis, axis, indexing="ij")
    i = np.arange(n * n).reshape(n, n)
    faces = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
    mesh = bpy.data.meshes.new(kind)
    mesh.vertices.add(n * n)
    mesh.vertices.foreach_set("co", np.stack([x, y, h], -1).astype(np.float32).ravel())
    mesh.loops.add(faces.size)
    mesh.loops.foreach_set("vertex_index", faces.astype(np.int32).ravel())
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set("loop_start", np.arange(0, faces.size, 4, dtype=np.int32))
    mesh.update(calc_edges=True)
    mesh.shade_smooth()
    scene = bpy.context.scene
    if scene.camera is None:
        scene.camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
        scene.collection.objects.link(scene.camera)
    scene.camera.data.clip_end = 60000          # the default hides the horizon
    collection = bpy.data.collections.new(f"nature {kind}")
    bpy.context.scene.collection.children.link(collection)
    ground = bpy.data.objects.new(kind, mesh)
    collection.objects.link(ground)
    far = bpy.data.objects.new(f"{kind} far", _far_ground(kind, h, size))
    collection.objects.link(far)
    far.parent = ground
    far.data.materials.append(_ground_material(f"{kind} ground", look))
    mesh.materials.append(far.data.materials[0])
    land = Land(ground, None, h, size)
    count = look.rocks if rocks is None else rocks
    if count:
        mat = _ground_material(f"{kind} rock", look, rock=True)
        land.rocks = _scatter(f"{kind} rocks", land, count, seed, mat, collection, flat)
        land.rocks.parent = ground
    return land


def sky(kind="desert", elevation=15.0, rotation=0.0, strength=0.12):
    """Daylight from the sun's height and heading, in degrees. Mars gets a dusty sky and a small sun."""
    look = LOOKS[kind]
    world = bpy.context.scene.world or bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    t = _tree(world)
    back, out = t.nodes.new("ShaderNodeBackground"), t.nodes.new("ShaderNodeOutputWorld")
    t.links.new(back.outputs[0], out.inputs[0])
    if kind == "mars":
        back.inputs[0].default_value, back.inputs[1].default_value = (*look.haze, 1), 0.75
        data = bpy.data.lights.new("sun", "SUN")
        data.energy, data.angle, data.color = 2.6, math.radians(0.35), (1.0, 0.86, 0.72)
        sun = bpy.data.objects.new("sun", data)
        bpy.context.scene.collection.objects.link(sun)
        e, a = math.radians(elevation), math.radians(rotation)
        toward = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
        sun.rotation_euler = toward.to_track_quat("Z", "Y").to_euler()
        return world
    node = t.nodes.new("ShaderNodeTexSky")
    node.sky_type = "MULTIPLE_SCATTERING"
    node.sun_elevation, node.sun_rotation = math.radians(elevation), math.radians(rotation)
    node.aerosol_density = 1.6
    t.links.new(node.outputs[0], back.inputs[0])
    back.inputs[1].default_value = strength
    return world
