"""Squid Debugger Assembly. One take, no cuts, in the style of the Mahony Maiden Flight film.
Stages and approvals: BLENDER_FILM_WORKFLOW.md in the blender-portfolio repo.

  blender -b -P film.py -- storyboard            (or: python film.py storyboard, with the bpy wheel)
  storyboard --only 3 9 | looks --only 2 5 | stills --only 9 | motion | final --test | final | events | check

World: the board lies still at the origin, 1 unit = 1 cm, long side on Y, component side +Z.
Only the camera travels. It rolls once around the board: logo, back, name, front, current, and back to the mantis.
"""
import json
import math
import sys
from pathlib import Path

FILM = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FILM / "tools"))

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from flightkit import board as boards  # noqa: E402
from flightkit import scene  # noqa: E402
from flightkit.curves import Keys, ease, ramp  # noqa: E402
from flightkit.take import Beat, Event, Take  # noqa: E402

AMBER, GOLD = (1.0, 0.36, 0.05), (1.0, 0.62, 0.24)

# The one timing table. Beats are lengths in seconds: change one and everything after it moves.
take = Take(FILM, beats=[
    Beat("logo", 2.8, "Black. One strip of light walks across the SDSL logo on the bare back of the board",
         "Macro, barely drifting", (0.6,)),
    Beat("back", 4.4, "Pull back to the mantis. The 79 back parts come down in layers and seat",
         "Pulls away", (0.4, 0.8)),
    Beat("name", 3.2, "Light passes over 'Squid Debugger V1' and the two names",
         "Pushes in on the text", (0.35, 0.65)),
    Beat("flip", 2.2, "Around the edge of the board to the bare front", "Rolls around the long edge", (0.5,)),
    Beat("front", 5.0, "78 front parts land: passives, chips, connectors, the five banana jacks, the Pico last",
         "Low, slow drift", (0.2, 0.45, 0.62, 0.95)),
    Beat("current", 5.2, "The light drops. Slow pulses of current roll through the copper from USB to the debug port",
         "Rises slowly over the board", (0.35, 0.6, 0.9)),
    Beat("mantis", 4.6, "The board rolls over, current still moving. Light rakes along the mantis, then fades out",
         "Completes the roll, comes to rest", (0.25, 0.55, 0.8)),
], events=[
    Event("first back part seats", "back", 1.8), Event("last back part seats", "back", 3.1),
    Event("light on the name", "name", 1.2), Event("board edge-on", "flip", 1.1),
    Event("first front part seats", "front", 0.8), Event("jacks seat", "front", 3.2), Event("Pico seats", "front", 4.3),
    Event("current starts", "current", 0.6), Event("fade out", "mantis", 4.0),
], looks=("mono", "green"))
S = {k: a for k, (a, _) in take.spans.items()}


def drain(name_part, keep):
    """The Mahony look: keep each part's value, take out most of its hue. Golds stay gold."""
    for m in bpy.data.materials:
        if not m.name.startswith(name_part):
            continue
        p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        r, g, b, _ = p.inputs["Base Color"].default_value
        v = 0.3 * r + 0.59 * g + 0.11 * b
        gold = r > 0.35 and g > 0.2 and b < 0.45 * r and g > 0.4 * r
        color = (0.75, 0.5, 0.2) if gold else tuple(0.6 * (v + (c - v) * keep) for c in (r, g, b))
        metal = gold or v > 0.42
        p.inputs["Base Color"].default_value = (*color, 1)
        p.inputs["Metallic"].default_value = float(metal)
        p.inputs["Roughness"].default_value = 0.28 if metal else 0.42


class Current:
    """Slow pulses along the real copper. Replaces the fast sparks in the toolkit's board material.

    Each pulse has a soft head and a long tail. It follows every net outward from its driving part, and
    starts later toward the debug port, so the whole board moves as one wave instead of twinkling.
    """
    SPACING, HEAD, TAIL, ROLL = 85.0, 5.0, 17.0, 0.55       # mm, mm, mm, delay in mm of travel per mm of board

    def __init__(self, board):
        self.values = []
        for mat in board.pcb.data.materials[:2]:
            t = mat.node_tree
            N, L = t.nodes, t.links
            bsdf = next(n for n in N if n.type == "BSDF_PRINCIPLED")

            def image(tag):
                return next(n for n in N if n.type == "TEX_IMAGE" and tag in n.image.filepath).outputs[0]

            def m(op, a, b=None, clamp=False):
                n = N.new("ShaderNodeMath")
                n.operation, n.use_clamp = op, clamp
                for i, v in enumerate((a, b)):
                    if isinstance(v, (int, float)):
                        n.inputs[i].default_value = v
                    elif v is not None:
                        L.new(v, n.inputs[i])
                return n.outputs[0]

            front, level = N.new("ShaderNodeValue"), N.new("ShaderNodeValue")
            split, place, geo = N.new("ShaderNodeSeparateColor"), N.new("ShaderNodeSeparateXYZ"), N.new("ShaderNodeNewGeometry")
            L.new(image("_masks"), split.inputs[0])
            L.new(geo.outputs["Position"], place.inputs[0])
            along = m("MULTIPLY", image("_dist"), 65535 / 200)
            roll = m("MULTIPLY", m("SUBTRACT", 5.5, place.outputs[1]), 10 * self.ROLL)
            behind = m("SUBTRACT", m("SUBTRACT", front.outputs[0], along), roll)
            u = m("FLOORED_MODULO", behind, self.SPACING)
            head = m("SMOOTH_MIN", m("DIVIDE", u, self.HEAD), 1.0)
            pulse = m("MULTIPLY", head, m("EXPONENT", m("DIVIDE", u, -self.TAIL)))
            reached = m("DIVIDE", behind, 12.0, clamp=True)
            wired = m("MULTIPLY", split.outputs[0], m("GREATER_THAN", image("_net"), 0.02))     # routed nets, not ground
            glow = m("MULTIPLY", m("ADD", m("MULTIPLY", pulse, 2.6), 0.07), m("MULTIPLY", reached, wired))
            L.new(m("MULTIPLY", glow, level.outputs[0]), bsdf.inputs["Emission Strength"])
            mix = N.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            L.new(pulse, mix.inputs[0])
            mix.inputs[6].default_value, mix.inputs[7].default_value = (*AMBER, 1), (*GOLD, 1)
            L.new(mix.outputs[2], bsdf.inputs["Emission Color"])
            self.values.append((front.outputs[0], level.outputs[0]))

    def set(self, mm, level):
        for f, l in self.values:
            f.default_value, l.default_value = mm, level


@take.scene
def build(look):
    """Make everything once. Change only colours, light and background with look."""
    mask = {"mono": (0.008, 0.010, 0.012), "green": (0.004, 0.045, 0.016)}[look]
    dbg = boards.add_board(FILM / "scene/boards/DBG", mask=mask, glow=(AMBER, GOLD))
    drain("part ", {"mono": 0.12, "green": 0.75}[look])
    current = Current(dbg)
    for mat in dbg.pcb.data.materials[:2]:          # soften the lacquer, or lights reflect as hard shapes
        next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Coat Roughness"].default_value = 0.3

    # ---- where every part rests, and when it lands
    rest, box, land = {}, {}, {}
    bpy.context.view_layer.update()
    for ref, objs in dbg.parts.items():
        rest[ref] = [o.matrix_world.copy() for o in objs]
        pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
        box[ref] = [Vector([f(p[i] for p in pts) for i in range(3)]) for f in (min, max)]
    centre = {r: (lo + hi) / 2 for r, (lo, hi) in box.items()}
    back = {r for r, (lo, hi) in box.items() if centre[r].z < 0 and r[:2] != "TP"}
    for ref in rest:
        wave = centre[ref].y / 11 + 0.5                     # 0 at the debug port, 1 at USB
        kind = {"R": 0, "C": 0.18, "D": 0.42, "Q": 0.42, "Y": 0.5, "L": 0.6}.get(ref[0], 0.62)
        if ref in back:
            start = S["back"] + 0.7 + 1.0 * kind + 0.7 * wave
            land[ref] = (start, start + 1.1, -1)
        elif ref == "U1":
            land[ref] = (S["front"] + 2.8, S["front"] + 4.3, 1)
        elif ref[:2] == "TP":
            i = ("TP3", "TP1", "TP5", "TP2", "TP4").index(ref)
            land[ref] = (S["front"] + 2.0 + 0.13 * i, S["front"] + 3.1 + 0.13 * i, 1)
        elif ref in ("J1", "P2", "P3", "P4", "SW1"):
            start = S["front"] + 1.6 + 0.4 * wave
            land[ref] = (start, start + 1.1, 1)
        else:
            start = S["front"] - 0.3 + 1.1 * kind + 0.8 * wave
            land[ref] = (start, start + 1.1, 1)

    # every landing, for sound/score.py: seconds, side, place along and across the board, size
    (FILM / "landings.json").write_text(json.dumps([
        [ref, round(z, 3), side, round(centre[ref].y, 2), round(centre[ref].x, 2),
         round((box[ref][1] - box[ref][0]).length, 2)] for ref, (_, z, side) in sorted(land.items())]))

    # ---- lights: one set over the front, the same set under the back
    A, o = scene.area, (0, 0, 0)
    lights = {}
    for s, tag in ((1, "front"), (-1, "back")):
        lights[tag] = [(A(f"{tag} key", (-7 * s, 6 * s, 10 * s), o, 7, 1), 1500),
                       (A(f"{tag} rim", (8 * s, 5, 3 * s), o, 1.2, 1, 9), 380),
                       (A(f"{tag} fill", (13 * s, 3, 8 * s), o, 9, 1), 900)]
    sweep = A("sweep", (0, 0, -2), o, 0.35, 1, 3.4)
    read = A("read", (0, 0, -4), o, 2.0, 1)
    edge_light = A("edge", (-9, 9, 0), o, 1.0, 1, 12)          # catches the rim of the board as it turns over
    rake = A("rake", (0, 0, -2), o, 0.7, 1, 9)

    # ---- the camera: a target, and an orbit around it. azimuth, elevation (past -90 is the far side), distance
    LOGO = Vector((-1.62, 4.55, -0.08))

    NAME = Vector((0.0, -3.77, -0.08))              # "Squid Debugger V1 / Bjorn Bengtsson & Alex Jaber"
    e = take.spans
    path = Keys([                                   # elevation only ever turns one way after the name
        (0.0, (LOGO.x, LOGO.y - .1, LOGO.z, 0, -112, 4.9, 62, 2.2)),
        (S["back"] - 0.3, (LOGO.x, LOGO.y, LOGO.z, 0, -109, 4.6, 62, 2.4)),
        (S["back"] + 1.9, (0.2, 0.0, 0, 5, -124, 19.5, 50, 2.8)),
        (e["back"][1] - 0.3, (0.2, 0.0, 0, 7, -121, 18.8, 50, 2.8)),
        (S["name"] + 1.2, (*NAME, 0, -108, 8.0, 62, 2.4)),
        (e["name"][1] - 0.3, (*NAME, 0, -104, 7.3, 62, 2.4)),
        (S["flip"] + 1.1, (0, 0, 0, -4, 0, 19.5, 50, 4)),
        (e["flip"][1], (0, 0, 0, -9, 35, 19.5, 50, 2.8)),
        (S["front"] + 2.6, (0, 0, 0.3, -13, 35, 19.5, 50, 2.8)),
        (e["front"][1] - 0.2, (0, 0, 0.2, -12, 40, 19.2, 50, 2.8)),
        (e["current"][1] - 0.4, (0, 0, 0, -3, 74, 17.6, 50, 4)),
        (S["mantis"] + 1.0, (0, 0, 0, 0, 180, 19.5, 50, 4)),
        (S["mantis"] + 2.2, (0, 0, 0, 0, 257, 18.0, 50, 4)),
        (take.seconds, (0, 0, 0, 0, 262, 17.6, 50, 4)),
    ])

    def pose(t):
        """Place every part, light and the camera from t alone."""
        # parts
        for ref, objs in dbg.parts.items():
            a, z, side = land[ref]
            k = min(max((t - a) / (z - a), 0), 1)
            lift = 9.0 * (1 - ease(0.5 + k / 2)) * 2 if k < 1 else 0.0       # falls fast, seats softly
            for ob, m in zip(objs, rest[ref]):
                ob.matrix_world = Matrix.Translation((0, 0, side * lift)) @ m
                ob.hide_render = t < a

        # current: 30 mm of copper per second, until the end
        begin = S["current"] + 0.6
        run = ramp(t, S["current"] + 0.2, S["current"] + 1.6)
        over_again = ramp(t, S["mantis"] + 0.6, S["mantis"] + 2.0)
        out = 1 - ramp(t, S["mantis"] + 4.0, take.seconds - 0.1)
        current.set(max(t - begin, 0) * 30, run * (1 - 0.35 * over_again) * out)

        # light
        name = ramp(t, S["name"], S["name"] + 1.0) * (1 - ramp(t, S["flip"], S["flip"] + 0.8))
        under = ramp(t, S["back"] - 0.6, S["back"] + 1.4) * (1 - ramp(t, S["flip"] + 0.5, S["flip"] + 1.5)) * (1 - 0.72 * name)
        over = ramp(t, S["flip"] + 0.6, S["flip"] + 1.9) * (1 - ramp(t, S["mantis"] + 0.4, S["mantis"] + 1.4)) * (1 - 0.74 * run)
        final = ramp(t, S["mantis"] + 0.9, S["mantis"] + 2.2) * (1 - ramp(t, S["mantis"] + 3.7, S["mantis"] + 4.4))
        for tag, level in (("front", over), ("back", under + 0.10 * final)):
            for lamp_, watts in lights[tag]:
                lamp_.data.energy = watts * level
                lamp_.hide_render = lamp_.data.energy < 0.01
        u = min(max((t - 0.2) / 2.5, 0), 1)             # one strip walks across the logo
        y = LOGO.y - 2.4 + 3.2 * u
        logo = ramp(t, 0.2, 0.9) * (1 - ramp(t, S["back"] - 0.3, S["back"] + 1.2))
        if t < S["name"]:
            scene.aim(sweep, (LOGO.x, y, -1.5), (LOGO.x, y + 0.35, -0.08), up=(1, 0, 0))
            sweep.data.energy = 30 * logo
        else:                                       # and across the name
            y = NAME.y - 3.4 + 5.0 * min(max((t - S["name"] - 0.3) / 2.8, 0), 1)
            scene.aim(sweep, (0, y, -1.9), (0, y + 0.45, -0.08), up=(1, 0, 0))
            sweep.data.energy = 42 * name
        scene.aim(read, (LOGO.x - 2.5, LOGO.y + 2, -4.0), LOGO)
        read.data.energy = 22 * ramp(t, 0.9, 2.2) * (1 - ramp(t, S["back"] + 0.2, S["back"] + 1.6))
        v = min(max((t - S["mantis"] - 1.0) / 3.2, 0), 1)     # and one along the mantis
        y = -7.5 + 9.5 * v
        scene.aim(rake, (0, y, -4.2), (0, y + 1.6, 0), up=(1, 0, 0))
        rake.data.energy = 700 * final
        turn = ramp(t, S["flip"] + 0.1, S["flip"] + 0.8) * (1 - ramp(t, S["flip"] + 1.2, S["flip"] + 2.1))
        again = ramp(t, S["mantis"], S["mantis"] + 0.7) * (1 - ramp(t, S["mantis"] + 1.2, S["mantis"] + 2.0))
        scene.aim(edge_light, (9, 9, 0) if t < S["current"] else (-9, -4, 0), (0, 0, 0))
        edge_light.data.energy = 420 * turn + 260 * again
        for lamp_ in (sweep, read, rake, edge_light):
            lamp_.hide_render = lamp_.data.energy < 0.01

        # camera
        tx, ty, tz, az, el, dist, lens, stop = path(t)
        az, el = math.radians(az), math.radians(el)
        ca, sa, ce, se = math.cos(az), math.sin(az), math.cos(el), math.sin(el)
        target = Vector((tx, ty, tz))
        scene.camera(target + dist * Vector((ce * ca, ce * sa, se)), target, lens, stop, up=(-se * ca, -se * sa, ce))
        bpy.context.scene.camera.data.clip_start = 0.05

    return pose


if __name__ == "__main__":
    take.main()
