# SPDX-License-Identifier: GPL-3.0-or-later
"""Real circuit boards from Altium, with copper that can light up along its nets.

    python toolkit/converters/altium/board_prep.py BOARD.PcbDoc film/scene/boards/OBC

    obc = board.add_board("film/scene/boards/OBC")
    obc.parts["U3"]               # objects by reference designator
    obc.current(mm=60, level=1)   # light has run 60 mm from each net's driving part

The light shows where nets run. It is not a circuit simulation.
From the SquidSat film (squidsat-showcase, film/scene/board_scene.py).
"""
import math
import pickle
from pathlib import Path

import bpy
from mathutils import Matrix

from .scene import material


class Board:
    """root: the empty to move. pcb: the bare board. parts: {designator: [objects]}."""

    def __init__(self, root, pcb, parts, values):
        self.root, self.pcb, self.parts, self._values = root, pcb, parts, values

    @property
    def components(self):
        return [o for objects in self.parts.values() for o in objects]

    def current(self, mm, level=1.0):
        """Set how far the light has run along every net, in mm, and how bright it is."""
        for front, brightness in self._values:
            front.outputs[0].default_value = mm
            brightness.outputs[0].default_value = level


class _Nodes:
    """Short names for building a shader tree."""

    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        if not self.mat.node_tree:
            self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.tree.nodes.clear()

    def new(self, kind):
        return self.tree.nodes.new(kind)

    def set(self, value, socket):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        elif isinstance(value, tuple):
            socket.default_value = (*value, 1)
        else:
            socket.default_value = value

    def math(self, op, a, b=None):
        n = self.new("ShaderNodeMath")
        n.operation = op
        self.set(a, n.inputs[0])
        if b is not None:
            self.set(b, n.inputs[1])
        return n.outputs[0]

    def mix(self, factor, a, b):
        n = self.new("ShaderNodeMix")
        n.data_type = "RGBA"
        for value, socket in ((factor, 0), (a, 6), (b, 7)):
            self.set(value, n.inputs[socket])
        return n.outputs[2]

    def image(self, path, interpolation="Linear"):
        n = self.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(str(path), check_existing=True)
        n.image.colorspace_settings.name = "Non-Color"
        n.interpolation = interpolation
        return n.outputs[0]

    def value(self, number):
        n = self.new("ShaderNodeValue")
        n.outputs[0].default_value = number
        return n


def _board_material(name, folder, side, mask, copper, silk, glow):
    n = _Nodes(name)
    bsdf, out = n.new("ShaderNodeBsdfPrincipled"), n.new("ShaderNodeOutputMaterial")
    split = n.new("ShaderNodeSeparateColor")
    n.set(n.image(folder / f"{side}_masks.png"), split.inputs[0])
    is_copper, no_mask, is_silk = split.outputs         # board_prep.py packs these three
    hole = n.image(folder / f"{side}_hole.png")

    plated = n.math("MULTIPLY", is_copper, no_mask)
    color = n.mix(is_copper, tuple(c * 0.45 for c in mask), mask)
    color = n.mix(plated, color, copper)
    color = n.mix(n.math("MULTIPLY", is_silk, n.math("SUBTRACT", 1, no_mask)), color, silk)
    n.set(n.mix(hole, color, (0.004, 0.004, 0.004)), bsdf.inputs["Base Color"])
    n.set(n.math("MULTIPLY", plated, n.math("SUBTRACT", 1, hole)), bsdf.inputs["Metallic"])
    bsdf.inputs["Roughness"].default_value = 0.35
    bsdf.inputs["Coat Weight"].default_value = 0.2
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.25, 0.05
    n.set(is_copper, bump.inputs["Height"])
    n.set(bump.outputs[0], bsdf.inputs["Normal"])

    # Pulses leave each net's driving part every 26 mm with an exponential tail behind them.
    distance = n.math("MULTIPLY", n.image(folder / f"{side}_dist.png", "Closest"), 65535 / 200)     # mm
    net = n.image(folder / f"{side}_net.png", "Closest")
    front, level = n.value(0.0), n.value(0.0)
    behind = n.math("SUBTRACT", front.outputs[0], distance)
    # the per-net shift keeps nets from pulsing together; it only moves pulses, never the front
    shifted = n.math("ADD", behind, n.math("MULTIPLY", net, 37.0))
    tail = n.math("EXPONENT", n.math("DIVIDE", n.math("FLOORED_MODULO", shifted, 26.0), -4.5))
    lit = n.math("MULTIPLY", n.math("GREATER_THAN", net, 0.02), n.math("GREATER_THAN", behind, 0.0))
    strength = n.math("MULTIPLY", n.math("ADD", n.math("MULTIPLY", tail, 9.0), 0.12), lit)
    n.set(n.math("MULTIPLY", strength, level.outputs[0]), bsdf.inputs["Emission Strength"])
    n.set(n.mix(tail, *glow), bsdf.inputs["Emission Color"])
    n.set(bsdf.outputs[0], out.inputs[0])
    return n.mat, (front, level)


def _part_material(rgb):
    """CAD colours are display colours. Greys and golds read as metal."""
    rgb = tuple(round(c, 2) for c in rgb)
    spread = max(rgb) - min(rgb)
    metal = (spread < 0.09 and 0.55 < max(rgb) < 0.93) or \
            (rgb[0] > 0.6 and rgb[1] > 0.45 and rgb[2] < 0.55 * rgb[0] and spread > 0.2)
    linear = tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb)
    return material(f"part {rgb}", linear, 0.28 if metal else 0.42, float(metal))


def add_board(folder, mask=(0.012, 0.012, 0.014), copper=(0.95, 0.62, 0.25), silk=(0.82, 0.82, 0.82),
              glow=((1.0, 0.42, 0.06), (1.0, 0.93, 0.8)), scale=0.1, thickness=1.6):
    """Build the board in folder, made by board_prep.py. Colours are linear RGB.

    glow is the tail colour, then the head colour. scale 0.1 makes one unit 1 cm.
    Only load folders you made yourself: board.pkl is a pickle, which can run code.
    """
    folder = Path(folder)
    with open(folder / "board.pkl", "rb") as f:
        data = pickle.load(f)
    name, s = folder.name, scale
    collection = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(collection)

    def link(obj, parent=None):
        collection.objects.link(obj)
        obj.parent = parent
        return obj

    root = link(bpy.data.objects.new(name, None))
    outline, (w, h) = [tuple(map(float, p)) for p in data["outline"]], data["size"]
    if math.dist(outline[0], outline[-1]) < 1e-6:
        outline.pop()
    n = len(outline)
    verts = [(x * s, y * s, z * s) for z in (-thickness / 2, thickness / 2) for x, y in outline]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1])) < 0:
        faces = [tuple(reversed(f)) for f in faces]     # clockwise outline: turn the faces outward
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    uv = mesh.uv_layers.new()
    for loop in mesh.loops:
        x, y, _ = verts[loop.vertex_index]
        uv.data[loop.index].uv = (x / s / w + 0.5, y / s / h + 0.5)
    values = []
    for side in ("top", "bot"):
        mat, value = _board_material(f"{name} {side}", folder, side, mask, copper, silk, glow)
        mesh.materials.append(mat)
        values.append(value)
    mesh.materials.append(material("FR4 edge", (0.10, 0.085, 0.045), 0.6))
    for i, polygon in enumerate(mesh.polygons):
        polygon.material_index = (1, 0)[i] if i < 2 else 2
    pcb = link(bpy.data.objects.new(f"{name} PCB", mesh), root)

    parts = {}
    for part in data["parts"]:
        verts, faces, index, mats = [], [], [], []
        for rgb, v, t in part["meshes"]:
            mat = _part_material(rgb)
            if mat not in mats:
                mats.append(mat)
            faces += [tuple(int(k) + len(verts) for k in tri) for tri in t]
            index += [mats.index(mat)] * len(t)
            verts += (v * s).tolist()
        mesh = bpy.data.meshes.new(part["ref"])
        mesh.from_pydata(verts, [], faces)
        for mat in mats:
            mesh.materials.append(mat)
        mesh.polygons.foreach_set("material_index", index)
        mesh.polygons.foreach_set("use_smooth", [True] * len(faces))
        mesh.update()
        mesh.set_sharp_from_angle(angle=0.5)
        obj = link(bpy.data.objects.new(f"{name} {part['ref']}", mesh), root)
        side = -1 if part["bot"] else 1
        place = Matrix.Translation((part["x"] * s, part["y"] * s, side * thickness / 2 * s))
        obj.matrix_local = place @ Matrix.Rotation(math.pi, 4, "X") if part["bot"] else place
        parts.setdefault(part["ref"], []).append(obj)
    return Board(root, pcb, parts, values)
