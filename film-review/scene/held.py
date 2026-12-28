"""Full film without a GPU. Each shot's camera stands still while you read, so that part needs one good render,
not hundreds: a base picture plus one picture per light (current a, current b, each LED, each cable), all in
linear light. The running current is then worked out per pixel from the same path maps the scene uses.

  python held.py stills          renders/held/*.exr, 1080p
  python held.py moves           renders/moves/*.png, only the frames where the camera moves
  python held.py film OPENING    joins everything with the text; OPENING = folder of assembly film frames, 24 fps
  python held.py peek OPENING 12.5 30    single finished frames, to look at
On a computer with an RTX card, use  film.py final  instead: it renders every frame.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

import cv2  # noqa: E402
import numpy as np  # noqa: E402

import content  # noqa: E402
import film  # noqa: E402
import panels  # noqa: E402
import schematic  # noqa: E402
from film import FPS, OVERRIDE, ROOT, SPAN, START, take  # noqa: E402

W, H = 1920, 1080
HELD, MOVES = ROOT / "renders/held", ROOT / "renders/moves"
SHOTS = [s["id"] for s in content.SHOTS]
COUNT = round(take.seconds * FPS)
OFF = {"a": 0.0, "b": 0.0, "layer": 0, "lever": 0, "leds": {"D1": 0, "D2": 0, "D3": 0}, "links": [0.0] * 5}


def lights(shot):
    here = Path(__file__).parent / "boards"
    out = [k for k in "ab" if (here / f"{shot}_{k}_top.png").exists()]
    links = [f"link{i}" for i in range(5)]
    return out + {"led": ["D1", "D2", "D3"], "usb": ["D1"], "bus": links, "stack": ["L1", "L2", "L3", "L4"], "dip": ["lever"]}.get(shot, [])


def held(t):
    return next((s for s in SHOTS if film.hold(s)[0] <= t <= film.hold(s)[1]), None)


def setup(w, h, samples, exr):
    import bpy
    whole = take.build("film", "motion", "cycles")
    def pose(t):  # noqa: E306
        whole(min(t / take.seconds, 1))
    r = bpy.context.scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    bpy.context.scene.cycles.samples = samples
    r.image_settings.file_format = "OPEN_EXR" if exr else "PNG"
    if exr:
        r.image_settings.color_depth = "16"
    return bpy, pose


def shoot(bpy, path):
    a = time.time()
    tmp = path.with_name(f"tmp{os.getpid()}{path.suffix}")  # several may run at once
    bpy.context.scene.render.filepath = str(tmp)
    bpy.ops.render.render(write_still=True)
    tmp.replace(path)
    print("T", path.name, round(time.time() - a, 1), flush=True)


def stills(only=(), size=(W, H), samples=28):
    HELD.mkdir(parents=True, exist_ok=True)
    bpy, pose = setup(*size, samples, True)
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    for s in only or SHOTS:
        t = film.hold(s)[1] - (3 if s == film.LAST else 0.2)
        for name in ["base", *lights(s)]:
            path = HELD / f"{s}_{name}.exr"
            if path.exists():
                continue
            OVERRIDE.update(OFF | {"leds": dict(OFF["leds"]), "links": list(OFF["links"])})
            if name in ("a", "b"):
                OVERRIDE[name] = 1.0
            elif name.startswith("link"):
                OVERRIDE["links"][int(name[4:])] = 1.0
            elif name == "lever":
                OVERRIDE["lever"] = 1
            elif name[0] == "L":
                OVERRIDE["layer"] = int(name[1])
            elif name != "base":
                OVERRIDE["leds"][name] = 1.0
            pose(t)
            if name == "base":          # where the board's corners fall, to lay the path maps over the picture
                w, h = (v / 20 for v in film.dbg_size())
                z = 0.08 if s != "efuse" else -0.08
                pts = [world_to_camera_view(bpy.context.scene, bpy.context.scene.camera, Vector((x, y, z)))[:2]
                       for x, y in ((-w, h), (w, h), (w, -h), (-w, -h))]
                np.save(HELD / f"{s}.npy", np.array([(u, 1 - v) for u, v in pts]))
                import json
                (HELD / f"{s}.json").write_text(json.dumps(film.ANCHORS[f"{t:.3f}"]))
            shoot(bpy, path)


def moves(part=0, parts=1):
    MOVES.mkdir(parents=True, exist_ok=True)
    todo = [i for i in range(COUNT) if i / FPS >= START and not held(i / FPS)]
    bpy, pose = setup(960, 540, 12, False)
    for i in todo[part::parts]:
        path = MOVES / f"{i:05d}.png"
        if not path.exists():
            pose(i / FPS)
            shoot(bpy, path)


class View:
    """Blender's own view transform, so held frames match rendered ones."""
    def __init__(self):
        import bpy
        import PyOpenColorIO as ocio
        cfg = ocio.Config.CreateFromFile(str(Path(bpy.utils.system_resource("DATAFILES")) / "colormanagement/config.ocio"))
        t = ocio.LegacyViewingPipeline()
        t.setDisplayViewTransform(ocio.DisplayViewTransform(src="Linear Rec.709", display="sRGB", view="AgX"))
        t.setLooksOverrideEnabled(True)
        t.setLooksOverride("AgX - Medium High Contrast")
        self.cpu = t.getProcessor(cfg).getDefaultCPUProcessor()

    def __call__(self, rgb):
        px = np.ascontiguousarray(rgb, np.float32).reshape(-1, 3).copy()
        self.cpu.applyRGB(px)
        return px.reshape(rgb.shape)


def exr(path):
    import bpy
    im = bpy.data.images.load(str(path))
    im.colorspace_settings.name = "Non-Color"                   # the numbers as stored: linear Rec.709
    w, h = im.size
    a = np.empty(w * h * im.channels, np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(h, w, im.channels)[::-1, :, :3].copy()
    bpy.data.images.remove(im)
    return a if (w, h) == (W, H) else cv2.resize(a, (W, H), interpolation=cv2.INTER_CUBIC)


class Held:
    def __init__(self, shot, view):
        self.shot, self.view = shot, view
        self.base = exr(HELD / f"{shot}_base.exr")
        names = lights(shot)
        glow = {n: np.maximum(exr(HELD / f"{shot}_{n}.exr") - self.base, 0) for n in names if n != "lever"}
        lever = exr(HELD / f"{shot}_lever.exr") - self.base if "lever" in names else None     # the switch moved: a change, not a light
        self.still = view(self.base)
        # only pixels some light reaches are worked out each frame
        reach = sum(g.max(2) for g in glow.values()) if glow else np.zeros((H, W), np.float32)
        if lever is not None:
            lever[np.abs(lever).max(2) < 0.004] = 0
            reach = np.maximum(reach, np.abs(lever).max(2))
        self.at = np.nonzero(reach.ravel() > 0.0006)[0]
        self.lever = None if lever is None else lever.reshape(-1, 3)[self.at]
        self.base_at = self.base.reshape(-1, 3)[self.at]
        self.glow = {n: g.reshape(-1, 3)[self.at] for n, g in glow.items()}
        self.maps = {}
        here = Path(__file__).parent / "boards"
        w, h = W // 2, H // 2
        for n in (x for x in names if x in "ab"):
            top, bot = (cv2.imread(str(here / f"{shot}_{n}_{k}.png"), -1).astype(np.float32) for k in ("top", "bot"))
            if shot == "efuse":
                top, bot = bot, top
            m = np.where(top > 0, top, bot)
            corners = np.float32([(0, 0), (m.shape[1], 0), (m.shape[1], m.shape[0]), (0, m.shape[0])])
            place = cv2.getPerspectiveTransform(corners, np.float32(np.load(HELD / f"{shot}.npy") * (w, h)))
            # sample four points per pixel so thin tracks are never missed
            big = cv2.warpPerspective(m, np.diag([4.0, 4.0, 1.0]) @ place, (w * 4, h * 4), flags=cv2.INTER_NEAREST)
            big = big.reshape(h, 4, w, 4).transpose(0, 2, 1, 3).reshape(h, w, 16)
            on = big > 0
            mm = np.where(on.any(2), (big * on).max(2) / 100 - 1, 0).astype(np.float32)
            on = on.any(2).astype(np.float32)
            near = cv2.GaussianBlur(on, (0, 0), 1.6)
            q = (w // 4, h // 4)
            far = cv2.GaussianBlur(cv2.resize(on, q, interpolation=cv2.INTER_AREA), (0, 0), 7) + 1e-6
            self.maps[n] = mm, on, near, far, np.clip(near / 0.12, 0, 1), q
        self.text = [self.crop(k, im) for k, im in panels.overlay(__import__("json").loads((HELD / f"{shot}.json").read_text())).layers]

        self.circuit = None
        if shot in schematic.CIRCUITS:
            self.circuit = schematic.CIRCUITS[shot]()
            self.target = self.on_net("muxnet") if shot == "mux" else None
            self.nets = {n: self.on_net(*n.split(":")) for n in getattr(self.circuit, "NETS", ())}
            if shot == "tvs":                       # the copper between the jack and D5
                mm, on = self.maps["a"][:2]
                self.nets["near"] = np.clip(self.spread((on * (mm < 11)).astype(np.float32), "a").ravel()[self.at], 0, 1)

    @staticmethod
    def crop(kind, im):
        a = np.asarray(im)
        ys, xs = np.nonzero(a[:, :, 3])
        if not len(ys):
            return None
        box = slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1)
        a = a[box].astype(np.float32)
        return kind, box, a[:, :, :3] * (a[:, :, 3:] / 255), a[:, :, 3:] / 255

    def strength(self, n, t):
        if n in "ab":
            front, level = film.current(self.shot, t)["ab".index(n)]
            return self.pulse(n, front) * level if level > 0.002 else 0.0
        if n[0] == "L":
            return film.layer_on(int(n[1]), t)
        if n.startswith("link"):
            return film.link_on(self.shot, int(n[4:]), t)
        return film.leds_on(self.shot, t)[n]

    def pulse(self, n, front, idle=False, back=False):
        """Brightness of path n at every lit pixel. idle = live copper with no current: steady."""
        mm, on, near, far, close, q = self.maps[n]
        behind = front - mm
        if idle:
            p = np.clip(behind / 10, 0, 1) * on
        else:
            u = np.mod(front + mm if back else behind, film.Paths.SPACING)
            head = np.minimum(u / film.Paths.HEAD, 1)
            p = ((head * np.exp(-u / film.Paths.TAIL)) * 2.4 + 0.55) * np.clip(behind / 10, 0, 1) * on
        return self.spread(p.astype(np.float32), n).ravel()[self.at][:, None]

    def spread(self, p, n):
        """From path pixels to everything the path lights up."""
        _, _, near, far, close, q = self.maps[n]
        tight = cv2.GaussianBlur(p, (0, 0), 1.6) / np.maximum(near, 1e-4)
        wide = cv2.resize(cv2.GaussianBlur(cv2.resize(p, q, interpolation=cv2.INTER_AREA), (0, 0), 7) / far, (W // 2, H // 2))
        return cv2.resize(tight * close + wide * (1 - close), (W, H))

    def on_net(self, name, layer="a"):
        """1 where a path runs on one named net, 0 elsewhere, from a map of that net alone."""
        here = Path(__file__).parent / "boards"
        m = np.maximum(*(cv2.imread(str(here / f"{name}_{layer}_{k}.png"), -1) for k in ("top", "bot")))
        w, h = W // 2, H // 2
        corners = np.float32([(0, 0), (m.shape[1], 0), (m.shape[1], m.shape[0]), (0, m.shape[0])])
        place = cv2.getPerspectiveTransform(corners, np.float32(np.load(HELD / f"{self.shot}.npy") * (w, h)))
        one = cv2.warpPerspective((m > 0).astype(np.float32), place, (w, h), flags=cv2.INTER_LINEAR)
        one = cv2.dilate(one, np.ones((3, 3))) * self.maps[layer][1]
        return np.clip(self.spread(one.astype(np.float32), layer).ravel()[self.at], 0, 1)

    def frame(self, t):
        fade = 1 - film.ramp(t, take.seconds - 0.8, take.seconds - 0.05)
        out = self.still.reshape(-1, 3).copy()
        rgb = self.base_at.copy()
        if self.circuit:
            rgb += schematic.board(self.circuit, self, t - SPAN[self.shot][0])
            if self.lever is not None:
                rgb += self.lever * self.circuit.thrown(t - SPAN[self.shot][0])
        for n, g in () if self.circuit else self.glow.items():
            k = self.strength(n, t)
            if np.any(k):
                rgb += g * k
        if fade < 1:                                    # the last second fades in linear light
            full = self.base.reshape(-1, 3).copy()
            full[self.at] = rgb
            return np.clip(self.view(full * fade), 0, 1).reshape(H, W, 3) * 255
        if len(self.at):
            out[self.at] = self.view(rgb)
        return np.clip(out, 0, 1).reshape(H, W, 3) * 255

    def write(self, pic, t):
        """Text over any frame of this shot, held or moving."""
        a, z = SPAN[self.shot]
        still = film.hold(self.shot)[0]
        begin = max(a + 0.75, still - 0.4)
        out = 1 - film.ramp(t, z - 1.15, z - 0.75) if self.shot != film.LAST else 1 - film.ramp(t, z - 0.8, z - 0.05)
        if self.shot != "bus":
            pic *= 1 - SHADE * film.ramp(t, begin - 0.5, begin + 0.3) * out
        n = {"text": 0, "tag": 0}
        lines = sum(1 for x in self.text if x and x[0] == "text")
        for layer in self.text:
            if not layer:
                continue
            kind, box, color, alpha = layer
            if self.circuit:
                at = a + 0.75 + 0.16 * n[kind] if kind == "text" else a + 3.9 + 0.12 * n[kind]
            else:
                at = begin + 0.22 * n[kind] if kind == "text" else max(still + 0.1, begin + 0.22 * lines) + 0.16 * n[kind]
            if self.shot == "bus" and kind == "tag":    # each board is named as its cable arrives
                at = a + 1.6 + 0.7 * n[kind] if n[kind] < 5 else still + 0.1
            n[kind] += 1
            k = film.ramp(t, at, at + 0.45) * out
            if k > 0:
                pic[box] = pic[box] * (1 - alpha * k) + color * k
        if self.circuit and t - a > 1.3 and out > 0:
            self.circuit.draw(t - a).over(pic, out)
        return pic


SHADE = (np.asarray(panels.SCRIM).astype(np.float32) / 255)[:, :, None]


def frames(numbers, opening):
    view, now = View(), None
    load = lambda p: cv2.resize(cv2.cvtColor(cv2.imread(str(p)), cv2.COLOR_BGR2RGB), (W, H), interpolation=cv2.INTER_LANCZOS4).astype(np.float32)  # noqa: E731
    first = round(START * FPS)
    for i in numbers:
        t = i / FPS
        if i < first:
            yield load(Path(opening) / f"{i:05d}.png").astype(np.uint8)
            continue
        shot = next(s for s in SHOTS if t < SPAN[s][1] or s == SHOTS[-1])
        if now is None or now.shot != shot:
            now = Held(shot, view)
        pic = now.frame(t) if held(t) else load(MOVES / f"{i:05d}.png")
        if held(t):                                     # moving frames are softer: ease into and out of full sharpness
            a, z = film.hold(shot)
            k = min(film.ramp(t, a - 0.05, a + 0.4), 1 if shot == film.LAST else 1 - film.ramp(t, z - 0.3, z + 0.05))
            if k < 1:
                soft = cv2.resize(cv2.resize(pic, (W // 2, H // 2), interpolation=cv2.INTER_AREA), (W, H), interpolation=cv2.INTER_LANCZOS4)
                pic = soft * (1 - k) + pic * k
        if i < first + 30:                              # same pose as the last assembly frame, lit a little differently: ease that away
            if i == first:
                wide = lambda p: cv2.GaussianBlur(cv2.resize(p, (W // 8, H // 8), interpolation=cv2.INTER_AREA), (0, 0), 6) + 2  # noqa: E731
                match = cv2.resize(np.clip(wide(load(Path(opening) / f"{i:05d}.png")) / wide(pic), 0.4, 2.5), (W, H))
            pic = pic * (1 + (match - 1) * (1 - film.ramp(i, first, first + 30)))
        yield np.clip(now.write(pic, t) + 0.5, 0, 255).astype(np.uint8)


def join(opening, out=ROOT / "renders/design_review.mp4", first=0, last=COUNT):
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709",
                           "-color_trc", "bt709", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    for n, f in enumerate(frames(range(first, last), opening)):
        ff.stdin.write(f.tobytes())
        if n % 240 == 0:
            print("frame", first + n, flush=True)
    ff.stdin.close()
    assert ff.wait() == 0
    print(out)


if __name__ == "__main__":
    cmd, rest = sys.argv[1], sys.argv[2:]
    if cmd == "stills":
        stills(rest)
    elif cmd == "moves":
        moves(*map(int, rest))
    elif cmd == "film":
        join(*rest)
    elif cmd == "peek":
        out = ROOT / "renders/peek"
        out.mkdir(parents=True, exist_ok=True)
        for x in rest[1:]:
            pic = next(frames([round(float(x) * FPS)], rest[0]))
            cv2.imwrite(str(out / f"{float(x):07.2f}.jpg"), cv2.cvtColor(pic, cv2.COLOR_RGB2BGR), [1, 93])
