"""Squid Debugger design review: what the board does, traced through its real copper.

  python film.py storyboard && python panels.py storyboard      (bpy wheel; or blender -b -P film.py -- storyboard)

World: 1 unit = 1 cm, debugger still at the origin, USB end +Y, component side +Z. Text lives in content.py.
"""
import json
import math
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHARED = ROOT.parent / "film"                       # tools and board data of the assembly film
sys.path[:0] = [str(SHARED / "tools"), str(Path(__file__).parent)]

import bpy  # noqa: E402
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import content  # noqa: E402
from flightkit import board as boards  # noqa: E402
from flightkit import scene  # noqa: E402
from flightkit.curves import Keys, ramp  # noqa: E402
from flightkit.take import Beat, Take  # noqa: E402

SHOWCASE = ROOT.parents[1] / "squidsat-showcase/film/scene/bd"      # clone of bjornhbengtsson/squidsat-showcase
INK = {"amber": (1.0, 0.36, 0.05), "ice": (0.16, 0.5, 1.0), "red": (1.0, 0.03, 0.015)}
BUS = {"OBC2": (17.0, -20), "EPS05": (0.6, -20), "DANT": (-16.2, -20), "BACK": (9.0, -35), "CONN": (-8.0, -35)}
PLUG = {"OBC2": "P1", "EPS05": "P3", "DANT": "P1", "BACK": "J5", "CONN": "J3"}

CAMERA = {
    "inputs": "front, wide", "bus": "pulls back to six boards", "port": "front, at the port", "tvs": "follows the jack",
    "efuse": "rolls to the back", "aux": "back, slides down", "usb": "rolls to the front", "mux": "slides down the 5 V rail",
    "ovp": "rises to all four muxes", "rail": "holds, drifts", "dip": "slides to the switch",
    "pico": "slides up to the Pico", "adc": "drifts", "can": "slides down to the CAN pair", "led": "drifts",
    "stack": "drops low as the layers part", "live": "rises, comes to rest",
}
take = Take(ROOT, beats=[Beat(n, d, a, "as in the assembly film", (0.7,)) for n, d, a, _ in content.OPENING] + [Beat(s["id"], content.seconds(s), s["title"].capitalize() + ". " + s["line"], CAMERA[s["id"]], (0.7,))
                         for s in content.SHOTS])
SPAN = take.spans
START = SPAN["inputs"][0]
ANCHORS = {}
CIRCUITS = {s["id"] for s in content.SHOTS if s.get("schematic")}
OVERRIDE = {}                                       # held.py sets these to render one light at a time
FPS = 24
LAST = content.SHOTS[-1]["id"]
BRIGHT = {"stack": 1.1, "bus": 0.5, "live": 0.5}     # how strongly the rig lights a section, else 0.46


def hold(shot):
    """Seconds between which the camera and lights stand still; only current, LEDs and text change."""
    a, z = SPAN[shot]
    return a + {"inputs": 1.65, "bus": 1.25, "stack": 2.7, "live": 1.7}.get(shot, 0.95), (z if shot == LAST else z - 0.7)


def current(shot, t):
    """How far each layer's light has run, in mm, and how bright it is."""
    a, z = SPAN[shot]
    if shot in CIRCUITS:                            # these follow schematic.py; frames rendered in Blender show them unlit
        return (0.0, 0.0), (0.0, 0.0)
    x, late = t - a, 0.7 if shot == "inputs" else 0.0
    level = ramp(x, 0.8 + late, 1.6 + late) * (1 - ramp(t, z - 0.5, z)) if shot != "live" else ramp(x, 0.6, 2.0) * (1 - ramp(t, z - 0.9, z))
    return (max(x - 0.9 - late, 0) * 45, 0.95 * level), (max(x - 1.6 - late, 0) * 45, 1.25 * level)


def leds_on(shot, t):
    level = current(shot, t)[0][1] / 0.95
    blink = {"D1": 1.0, "D2": float(int(t * 7) % 3 != 0), "D3": float(int(t * 7 + 1) % 3 != 0)}
    return {k: level * v if shot not in CIRCUITS and (shot == "led" or (shot == "usb" and k == "D1")) else 0.0 for k, v in blink.items()}


def link_on(shot, i, t):
    """Cables light one after another, and go dark before the camera leaves."""
    if shot != "bus":
        return 0.0
    a, z = SPAN[shot]
    return ramp(t - a, 1.25 + 0.7 * i, 2.05 + 0.7 * i) * (1 - ramp(t, z - 1.2, z - 0.75))


def layer_on(n, t):
    """The stack: once it is open and labelled, each copper layer is lit in turn, then all rest."""
    x = t - SPAN["stack"][0] - 4.0 - 1.4 * (n - 1)
    return ramp(x, 0, 0.4) * (1 - ramp(x, 1.3, 1.8))


def bright(t):
    names = list(SPAN)
    i = next(k for k, s in enumerate(names) if t <= SPAN[s][1])
    level = lambda k: BRIGHT.get(names[min(max(k, 0), len(names) - 1)], 0.46)  # noqa: E731
    a, z = SPAN[names[i]]
    into = a + 0.95
    if t < into and names[i] != "inputs":
        return level(i - 1) + (level(i) - level(i - 1)) * ramp(t, a - 0.7, into)
    if i + 1 == len(names):
        return level(i)
    return level(i) + (level(i + 1) - level(i)) * ramp(t, z - 0.7, z + 0.95)


class Paths:
    """Current on one shot's path. Two layers, amber and a second ink, each a map of distance from the source."""
    SPACING, HEAD, TAIL = 75.0, 5.0, 20.0

    def __init__(self, board):
        self.layers = {"a": [], "b": []}
        for side, mat in zip(("top", "bot"), board.pcb.data.materials[:2]):
            t = mat.node_tree
            N, L = t.nodes, t.links
            bsdf = next(n for n in N if n.type == "BSDF_PRINCIPLED")
            bsdf.inputs["Coat Roughness"].default_value = 0.3

            def m(op, a, b=None, clamp=False):
                n = N.new("ShaderNodeMath")
                n.operation, n.use_clamp = op, clamp
                for i, v in enumerate((a, b)):
                    if isinstance(v, (int, float)):
                        n.inputs[i].default_value = v
                    elif v is not None:
                        L.new(v, n.inputs[i])
                return n.outputs[0]
            total = None
            for name in ("a", "b"):
                img, far, front, level, flat, ink = (N.new(f"ShaderNode{k}") for k in ("TexImage", "TexImage", "Value", "Value", "Value", "RGB"))
                img.interpolation = far.interpolation = "Closest"
                near = m("GREATER_THAN", img.outputs[0], 0.0005)
                # copper on the far side shows through, dimmer, so a path never seems to stop at a via
                through = m("MULTIPLY", m("GREATER_THAN", far.outputs[0], 0.0005), m("SUBTRACT", 1.0, near))
                raw = m("ADD", img.outputs[0], m("MULTIPLY", far.outputs[0], through))
                mm = m("SUBTRACT", m("MULTIPLY", raw, 655.35), 1.0)
                on = m("ADD", near, m("MULTIPLY", through, 0.22))
                behind = m("SUBTRACT", front.outputs[0], mm)
                u = m("FLOORED_MODULO", behind, self.SPACING)
                pulse = m("MULTIPLY", m("SMOOTH_MIN", m("DIVIDE", u, self.HEAD), 1.0), m("EXPONENT", m("DIVIDE", u, -self.TAIL)))
                run = m("MULTIPLY", m("ADD", m("MULTIPLY", pulse, 2.4), 0.55), m("DIVIDE", behind, 10.0, clamp=True))
                run = m("ADD", m("MULTIPLY", run, m("SUBTRACT", 1.0, flat.outputs[0])), flat.outputs[0])
                power = m("MULTIPLY", run, m("MULTIPLY", on, level.outputs[0]))
                scaled = N.new("ShaderNodeVectorMath")
                scaled.operation = "SCALE"
                L.new(ink.outputs[0], scaled.inputs[0])
                L.new(power, scaled.inputs["Scale"])
                if total is None:
                    total = scaled.outputs[0]
                else:
                    add = N.new("ShaderNodeVectorMath")
                    L.new(total, add.inputs[0])
                    L.new(scaled.outputs[0], add.inputs[1])
                    total = add.outputs[0]
                self.layers[name].append((side, img, far, front.outputs[0], level.outputs[0], ink.outputs[0], flat.outputs[0]))
            for s in ("Emission Color", "Emission Strength"):
                for k in list(bsdf.inputs[s].links):
                    L.remove(k)
            L.new(total, bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = 1

    def set(self, shot, layer, mm, level, ink):
        if layer in OVERRIDE:
            level = OVERRIDE[layer]
        for side, img, far, front, lev, color, flat in self.layers[layer]:
            flat.default_value = float(layer in OVERRIDE)
            file, other = (Path(__file__).parent / "boards" / f"{shot}_{layer}_{k}.png" for k in (side, {"top": "bot", "bot": "top"}[side]))
            show = file.exists() and level > 0.002
            lev.default_value = level if show else 0
            if show:
                for node, f in ((img, file), (far, other)):
                    node.image = bpy.data.images.load(str(f), check_existing=True)
                    node.image.colorspace_settings.name = "Non-Color"
                front.default_value, color.default_value = mm, (*INK[ink], 1)


def drain(keep=0.12):
    for m in bpy.data.materials:
        if not m.name.startswith("part "):
            continue
        p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        r, g, b, _ = p.inputs["Base Color"].default_value
        v = 0.3 * r + 0.59 * g + 0.11 * b
        gold = r > 0.35 and g > 0.2 and b < 0.45 * r and g > 0.4 * r
        metal = gold or v > 0.42
        p.inputs["Base Color"].default_value = (*((0.75, 0.5, 0.2) if gold else tuple(0.6 * (v + (c - v) * keep) for c in (r, g, b))), 1)
        p.inputs["Metallic"].default_value, p.inputs["Roughness"].default_value = float(metal), 0.28 if metal else 0.42


def glow(name, ink, strength=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    e, o = m.node_tree.nodes.new("ShaderNodeEmission"), m.node_tree.nodes.new("ShaderNodeOutputMaterial")
    e.inputs[0].default_value, e.inputs[1].default_value = (*ink, 1), strength
    m.node_tree.links.new(e.outputs[0], o.inputs[0])
    return m, e.inputs[1]


@take.scene
def build(look):
    dark = (0.008, 0.010, 0.012)
    dbg = boards.add_board(SHARED / "scene/boards/DBG", mask=dark, glow=(INK["amber"],) * 2)
    paths = Paths(dbg)
    bpy.context.view_layer.update()
    rest = {r: [o.matrix_world.copy() for o in objs] for r, objs in dbg.parts.items()}
    box = {}
    for ref, objs in dbg.parts.items():
        pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
        box[ref] = [Vector([f(p[i] for p in pts) for i in range(3)]) for f in (min, max)]
    centre = {r: (lo + hi) / 2 for r, (lo, hi) in box.items()}
    under = {r for r in centre if centre[r].z < 0 and r[:2] != "TP"}

    # ---- satellite boards, each linked from the debugger to its own debug or bus connector
    fleet, links = {}, []
    plugs = json.loads((Path(__file__).parent / "plugs.json").read_text())
    for name, (x, y) in BUS.items():
        before = set(bpy.data.objects)
        b = boards.add_board(SHOWCASE / name, mask=dark, glow=(INK["amber"],) * 2)
        b.current(0, 0)
        new = [o for o in bpy.data.objects if o not in before]
        for o in new:
            if o.parent is None:
                o.matrix_world = Matrix.Translation((x, y, 0)) @ o.matrix_world
        px, py = plugs[name]
        fleet[name] = new, Vector((x, y, 0)), Vector((x + px, y + py, 0.5))
    drain()
    for name, (_, _, end) in fleet.items():
        start = Vector((0, -5.6, 0.45))
        cu = bpy.data.curves.new(f"link {name}", "CURVE")
        cu.dimensions, cu.bevel_depth, cu.resolution_u = "3D", 0.05, 40
        sp = cu.splines.new("BEZIER")
        sp.bezier_points.add(1)
        for p, co, h in zip(sp.bezier_points, (start, end), (Vector((0, -7, 2.5)), Vector((-7, 14, 2.5)) if name == "BACK" else Vector((0, 8, 2.5)))):
            p.co, p.handle_right, p.handle_left = co, co + h, co + h
        mat, power = glow(f"link {name}", INK["ice"], 1.5)
        cu.materials.append(mat)
        ob = bpy.data.objects.new(f"link {name}", cu)
        bpy.context.collection.objects.link(ob)
        links.append((ob, power))

    # ---- the four copper layers for the exploded view
    sheets, lit = [], []
    size = [v / 10 for v in dbg_size()]
    for n in range(1, 5):
        w, h = size[0] / 2, size[1] / 2
        me = bpy.data.meshes.new(f"L{n}")
        me.from_pydata([(-w, -h, 0), (w, -h, 0), (w, h, 0), (-w, h, 0)], [], [(0, 1, 2, 3)])
        uv = me.uv_layers.new()
        for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
            uv.data[i].uv = c
        mat = bpy.data.materials.new(f"L{n}")
        mat.use_nodes = True
        N, L = mat.node_tree.nodes, mat.node_tree.links
        bsdf, img, mix = N["Principled BSDF"], N.new("ShaderNodeTexImage"), N.new("ShaderNodeMix")
        img.image = bpy.data.images.load(str(Path(__file__).parent / f"boards/L{n}.png"))
        img.image.colorspace_settings.name = "Non-Color"
        img.image.alpha_mode = "CHANNEL_PACKED"
        mix.data_type = "RGBA"
        mix.inputs[6].default_value = (0.010, 0.014, 0.016, 1)
        mix.inputs[7].default_value = (0.62, 0.30, 0.12, 1) if n in (1, 4) else (0.34, 0.19, 0.10, 1)
        L.new(img.outputs[0], mix.inputs[0])
        L.new(mix.outputs[2], bsdf.inputs["Base Color"])
        L.new(img.outputs[0], bsdf.inputs["Metallic"])
        L.new(img.outputs[1], bsdf.inputs["Alpha"])
        L.new(mix.outputs[2], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 0
        lit.append(bsdf.inputs["Emission Strength"])
        bsdf.inputs["Roughness"].default_value = 0.38
        me.materials.append(mat)
        ob = bpy.data.objects.new(f"L{n}", me)
        bpy.context.collection.objects.link(ob)
        sheets.append(ob)

    # ---- position 2 of the DIP switch: the red slider over pin 2
    dip = dbg.parts["SW1"][0]
    faces = [p for p in dip.data.polygons if dip.data.materials[p.material_index].name.startswith("part (1.0, 0.0")]
    spin = dip.matrix_world.to_3x3()
    slider = {v for p in faces for v in p.vertices if abs((dip.matrix_world @ dip.data.vertices[v].co).x + 0.127) < 0.06}
    slider = [(dip.data.vertices[v], dip.data.vertices[v].co.copy()) for v in slider]
    assert slider, "slider 2 not found"
    ys = [(spin @ c).y for _, c in slider]
    travel = spin.inverted() @ Vector((0, 0.17 - max(ys), 0))

    # ---- LEDs
    leds = {}
    for ref in ("D1", "D2", "D3"):
        c, top = centre[ref], box[ref][1].z
        me = bpy.data.meshes.new(ref + " lens")
        me.from_pydata([(c.x + a * .075, c.y + b * .06, top + .006) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [], [(0, 1, 2, 3)])
        mat, power = glow(ref + " lens", (1.0, 0.03, 0.015), 0)
        me.materials.append(mat)
        ob = bpy.data.objects.new(ref + " lens", me)
        lamp = bpy.data.objects.new(ref + " lamp", bpy.data.lights.new(ref, "POINT"))
        lamp.data.color, lamp.data.shadow_soft_size, lamp.location = (1, 0.03, 0.01), 0.08, (c.x, c.y, top + 0.35)
        for x in (ob, lamp):
            bpy.context.collection.objects.link(x)
        leds[ref] = ob, lamp, power

    # ---- light. The rig turns with the camera's azimuth, so every view is lit from behind and above
    A = scene.area
    rig = {"key": ((7, 6, 10), 7, 1, 1500), "rim": (-8, 5, 3, 1.2, 9, 380), "fill": ((-13, 3, 8), 9, 1, 900)}
    key = A("key", (0, 0, 10), (0, 0, 0), 7, 1)
    fill = A("fill", (0, 0, 8), (0, 0, 0), 9, 1)
    rim = A("rim", (0, 0, 3), (0, 0, 0), 1.2, 1, 9)
    far_key = A("fleet key", (10, -30, 26), (0, -22, 0), 26, 1)
    far_fill = A("fleet fill", (-36, -14, 24), (0, -18, 0), 22, 1)
    del rig

    def mean(*refs):
        return sum((centre[r] for r in refs), Vector()) / len(refs)

    # ---- camera: aim, azimuth, elevation, distance, how far the subject sits right of centre, focus stop
    F, K = 270, 90                                                              # upright for front and back lettering
    views = {
        "inputs": ((0, 0.2, 0), F, 60, 29, .17), "bus": ((-3.4, -13.5, 0), 180, 60, 116, 0.0),
        "port": ((0, -3.3, 0), F, 56, 19, .18), "tvs": ((0.5, 1.7, 0), F, 60, 17, .18),
        "efuse": ((0.9, 1.5, 0), K, -118, 18, .17), "aux": ((0.2, -0.9, 0), F, 64, 24, .18),
        "usb": ((0.4, 3.0, 0), F, 62, 20, .18), "mux": ((0.6, 1.6, 0), F, 62, 18, .18),
        "ovp": ((0, -0.9, 0), F, 64, 24, .18),
        "rail": ((0, -0.4, 0), F, 62, 27, .17), "dip": ((0.2, -2.7, 0), F, 58, 18, .18),
        "pico": ((0, 1.0, 0), F, 62, 25, .17), "adc": ((0, -1.0, 0), F, 62, 24, .18),
        "can": ((0, -1.6, 0), F, 60, 21, .18), "led": ((0, 2.2, 0), F, 60, 20, .18),
        "stack": ((0, 0, 0.4), 205, 22, 41, .22), "live": ((0, 0.0, 0), 192, 42, 27, .18),
    }
    keys, turn = [(START, (0, 0, 0.2, -12, 40, 19.2, 0))], -12      # exactly where the assembly film leaves the camera
    for s, (aim, az, el, dist, shift) in ((s["id"], views[s["id"]]) for s in content.SHOTS):
        turn = turn + (az - turn + 180) % 360 - 180                             # take the short way round
        still = (*aim, turn, el, dist, shift)
        keys += [(hold(s)[0] - (1.8 if s == "stack" else 0.8 if s == "live" else 0.35 if s == "bus" else 0.05), still), (hold(s)[1], still)]
    path = Keys(keys)
    second = {"inputs": "ice", "port": "ice", "aux": "ice", "usb": "red", "mux": "ice", "led": "ice"}

    def pose(t):
        t = max(t, START)                       # earlier frames come from the assembly film
        now = next(s for s, (a, z) in SPAN.items() if t <= z)
        a, z = SPAN[now]
        x = t - a
        tx, ty, tz, az, el, dist, shift = path(t)
        up = 1 if math.sin(math.radians(el)) > 0 else -1

        # current: the wave starts once the camera has settled, then keeps rolling
        (mm_a, level_a), (mm_b, level_b) = current(now, t)
        paths.set(now, "a", mm_a, level_a, "red" if now == "led" else "amber")
        paths.set(now, "b", mm_b, level_b, second.get(now, "ice"))

        # exploded stack
        k = ramp(t, SPAN["stack"][0] + 0.2, SPAN["stack"][0] + 2.6) * (1 - ramp(t, SPAN["live"][0] - 0.2, SPAN["live"][0] + 1.6))
        dbg.pcb.hide_render = k > 0.002
        for ob, layer in zip(sheets, (1.6, 0.5, -0.6, -1.7)):
            ob.location.z, ob.hide_render = layer * (0.05 + 1.25 * k), k <= 0.002
        for ref, objs in dbg.parts.items():
            lift = (-1 if ref in under else 1) * (4.0 if ref not in under else 3.3) * k
            for ob, m in zip(objs, rest[ref]):
                ob.matrix_world = Matrix.Translation((0, 0, lift)) @ m
                ob.hide_render = k > 0.6 and ref[:2] == "TP"         # the jacks run through every layer and would hide them

        # satellite boards
        f = ramp(t, SPAN["bus"][0], SPAN["bus"][0] + 1.2) * (1 - ramp(t, SPAN["port"][0] - 0.2, SPAN["port"][0] + 0.8))
        for objs, _, _ in fleet.values():
            for o in objs:
                o.hide_render = f <= 0.002
        for i, (ob, power) in enumerate(links):
            on = OVERRIDE["links"][i] if "links" in OVERRIDE else f * link_on(now, i, t)
            ob.hide_render, power.default_value = on < 0.01, 2.2 * on

        for n, power in enumerate(lit, 1):
            power.default_value = 1.6 * (float(OVERRIDE["layer"] == n) if "layer" in OVERRIDE else layer_on(n, t) if now == "stack" else 0)
        thrown = OVERRIDE.get("lever", 1 - ramp(t, SPAN["dip"][1] + 0.1, SPAN["dip"][1] + 0.7) if t > SPAN["dip"][0] + 7 else 0)
        for v, home in slider:
            v.co = home + travel * thrown
        dip.data.update()

        # LEDs: fault steady, TX and RX blink in turn
        for ref, on in (OVERRIDE.get("leds") or leds_on(now, t)).items():
            ob, lamp, power = leds[ref]
            ob.hide_render = lamp.hide_render = on < 0.01
            power.default_value, lamp.data.energy = 14 * on, 0.5 * on

        # light
        r = math.radians(az)
        def place(right, depth, height):                                        # noqa: E306
            e_right, e_in = Vector((-math.sin(r), math.cos(r), 0)), Vector((-math.cos(r), -math.sin(r), 0)) * (1 if abs(el) < 90 else -1)
            return e_right * right + e_in * depth + Vector((0, 0, height * up)) + Vector((tx, ty, 0)) * (1 - f)
        dim = bright(t)
        dim += (1.0 - dim) * (1 - ramp(t, START, START + 1.6))      # the opening is lit fully; settle into the review
        dim *= 1 if OVERRIDE else 1 - ramp(t, take.seconds - 0.8, take.seconds - 0.05)
        for lamp, spot, watts in ((key, (5, 8, 10), 1500), (rim, (6, 8, 3), 320), (fill, (-4, -12, 9), 1000)):
            scene.aim(lamp, place(*spot), (tx * (1 - f), ty * (1 - f), 0))
            lamp.data.energy = watts * dim
        far_key.data.energy, far_fill.data.energy = 9000 * f, 5000 * f
        for lamp in (far_key, far_fill):
            lamp.hide_render = f < 0.01

        # camera
        e, target = math.radians(el), Vector((tx, ty, tz))
        ca, sa, ce, se = math.cos(r), math.sin(r), math.cos(e), math.sin(e)
        scene.camera(target + dist * Vector((ce * ca, ce * sa, se)), target, 50, 5.6, up=(-se * ca, -se * sa, ce))
        cam = bpy.context.scene.camera
        cam.data.shift_x, cam.data.clip_start = -shift, 0.05

        # where each label points, for panels.py
        bpy.context.view_layer.update()
        shot = next(s for s in content.SHOTS if s["id"] == now)
        spots = {ref: (*centre[ref].xy, box[ref][0 if ref in under else 1].z) for ref, *_ in shot["tags"]}
        if now == "bus":
            spots = {n: (c.x - (3.2 if n == "BACK" else 5.4), c.y, 0) for n, (_, c, _) in fleet.items()} | {"DBG": (-3.6, 0, 0)}
        if now == "stack":
            spots = {f"L{i}": (-3.0, 5.3, ob.location.z) for i, ob in enumerate(sheets, 1)}
        ANCHORS[f"{t:.3f}"] = {"shot": now, "x": round(x, 3), "spots": {
            n: [round(v, 5) for v in world_to_camera_view(bpy.context.scene, cam, Vector(p))[:2]] for n, p in spots.items()}}
    return pose


def dbg_size():
    import pickle
    return pickle.loads((SHARED / "scene/boards/DBG/board.pkl").read_bytes())["size"]


if __name__ == "__main__":
    take.main()
    if "storyboard" in sys.argv:                # the opening's frames are the assembly film's own
        for i, (*_, n) in enumerate(content.OPENING, 1):
            shutil.copy(SHARED / f"storyboard/{n:02d}.jpg", ROOT / f"storyboard/{i:02d}.jpg")
    if ANCHORS:
        old = ROOT / "anchors.json"
        ANCHORS = (json.loads(old.read_text()) if old.exists() else {}) | ANCHORS
        old.write_text(json.dumps(ANCHORS))
