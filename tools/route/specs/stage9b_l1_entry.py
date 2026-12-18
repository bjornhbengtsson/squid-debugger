"""Stage 9b (Dec 18, third run): Altium did not count tracks that end inside the L1 pads (3 x 7.5 mm) as connected.
Two short tracks to the exact pad centres.
Run: python tools/route/specs/stage9b_l1_entry.py [--dry]"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan import Plan

p = Plan("P-902", "Stage 9b: L1 pad entries to the pad centres")
T = lambda n, x1, y1, x2, y2, w: {"n": n, "l": "Top Layer", "x1": x1, "y1": y1, "x2": x2, "y2": y2, "w": w}
# Altium (probe SpikeConn, raw units) sees the L1 pads as their centre POINT only: 122292338 / 120323834, 77537740.
# A track end 0.005 mil beside it does not count. These two end on the exact unit.
p.router.add(tracks=[T("NetC21_2", 480.0, 3858.27, 473.8948, 3858.27, 31.5),
                     T("+3V3_USB", 685.0, 3858.27, 670.7452, 3858.27, 23.62)])
p.finish(write="--dry" not in sys.argv)
print("review:", p.review.get("status"), p.review.get("problems"))
