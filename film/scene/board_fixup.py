"""Run after board_prep.py. Fixes two things the Altium converter leaves out:
  1. silkscreen text (designators, rail labels, title): taken from the fab Gerbers
  2. U6 MCP2515: the PcbDoc only has a plain block, so a simple SOIC-18W is built here
Also prints how well the converted copper matches the fab Gerbers.

  pip install gerbonara cairosvg
  python board_fixup.py ../../fab/DebugBoard boards/DBG
"""
import pickle
import sys
from pathlib import Path

import cairosvg
import cv2
import numpy as np
from gerbonara import GerberFile

fab, folder = sys.argv[1], Path(sys.argv[2])
data = pickle.loads((folder / "board.pkl").read_bytes())
W, H = data["size"]
(x0, y0), (x1, y1) = GerberFile.open(fab + ".GKO").bounding_box()
cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
box = ((cx - W / 2, cy - H / 2), (cx + W / 2, cy + H / 2))
for side, copper, silk in (("top", "GTL", "GTO"), ("bot", "GBL", "GBO")):
    path = str(folder / f"{side}_masks.png")
    mask = cv2.imread(path)
    h, w = mask.shape[:2]

    def raster(ext):
        svg = str(GerberFile.open(f"{fab}.{ext}").to_svg(force_bounds=box, fg="white", bg="black"))
        png = cairosvg.svg2png(bytestring=svg.encode(), output_width=w, output_height=h, background_color="black")
        return cv2.imdecode(np.frombuffer(png, np.uint8), 0)

    a, b = mask[:, :, 2] > 127, raster(copper) > 127
    print(f"{side}: converted copper overlaps the Gerber {100 * (a & b).sum() / (a | b).sum():.1f} %")
    mask[:, :, 0] = raster(silk)                # OpenCV order: silk is the blue channel
    cv2.imwrite(path, mask)


def box_mesh(lo, hi):
    v = np.array([(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], float)
    t = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    return v, t


def join(boxes):
    verts, tris = [], []
    for v, t in boxes:
        n = sum(map(len, verts))
        verts.append(v)
        tris += [tuple(i + n for i in f) for f in t]
    return np.vstack(verts), np.array(tris)


body = box_mesh((-5.78, -3.75, 0.15), (5.78, 3.75, 2.45))
body[0][[1, 3, 5, 7]] *= (0.985, 0.965, 1)      # slight draft on the moulding
leads = []
for i in range(9):
    x = (i - 4) * 1.27
    for s in (-1, 1):
        for (ya, za), (yb, zb) in (((3.6, 1.15), (4.35, 1.4)), ((4.1, 0.05), (4.4, 1.4)), ((4.1, 0.0), (5.15, 0.25))):
            leads.append(box_mesh((x - 0.21, min(s * ya, s * yb), za), (x + 0.21, max(s * ya, s * yb), zb)))
n = 24
ring = [(-4.9 + 0.5 * np.cos(a), -2.8 + 0.5 * np.sin(a), 2.46) for a in np.linspace(0, 2 * np.pi, n, endpoint=False)]
dot = np.array([(-4.9, -2.8, 2.46), *ring]), np.array([(0, i + 1, (i + 1) % n + 1) for i in range(n)])
for part in data["parts"]:
    if part["ref"] == "U6":
        part["meshes"] = [((0.07, 0.07, 0.075), *join([body])), ((0.78, 0.78, 0.8), *join(leads)), ((0.3, 0.3, 0.3), *dot)]
(folder / "board.pkl").write_bytes(pickle.dumps(data))
