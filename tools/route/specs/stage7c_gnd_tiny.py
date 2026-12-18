"""Stage 7c (Dec 18, third run): the last five GND pads, each shut in on both layers. One 0.45 / 0.20 mm via each
(the fab minimum in routing_constraints.yaml), placed by hand in the only free spot. C2-2 (top) and R28-2 (bottom)
share one via; R22-2 (top) shares its via with R21-2 (bottom).
Run: python tools/route/specs/stage7c_gnd_tiny.py [--dry]"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common
from plan import Plan

p = Plan("P-703", "Stage 7c: last five GND pads, 0.45/0.20 mm vias by hand")
TINY = [(380.0, 1830.0),      # U3-12, between the +3V3_TGT and OV2_3V3 bottom tracks
        (380.0, 1960.0),      # C30-2, same slot further down
        (2150.0, 2370.0),     # C2-2 (top) + R28-2 (bottom)
        (545.0, 1975.0)]      # R22-2 (top, by a stub) + R21-2 (bottom)
p.router.add(vias=[{"n": "GND", "x": x, "y": y, "d": 17.72, "h": 7.87} for x, y in TINY])
common.poly(p, "GND", "T", [(358, 1960), (380, 1960)], 0.25)
common.poly(p, "GND", "T", [(520, 1975), (545, 1975)], 0.25)
p.finish(write="--dry" not in sys.argv)
print("review:", p.review.get("status"), p.review.get("problems"))
