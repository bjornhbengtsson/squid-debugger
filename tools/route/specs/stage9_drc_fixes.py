"""Stage 9 (Dec 18, third run): copper fixes after the first full design rule check.

Taken off the board first (route_session/remove_tracks.txt, RunRemoveTracks): one of each pair of vias whose holes were
closer than 10 mil, five TPS2121 in-pad vias with nothing on the bottom, one dangling +3V3_USB stub, and the four
0.45 / 0.20 mm vias of stage 7c (7.87 mil hole < the 8 mil rule, 4.9 mil ring < 5 mil).
Put back here: the four small vias as 18.02 / 8.00 mil (0.458 / 0.203 mm), the joints of the removed twins, the U16
thermal pad link and a longer NetC21_2 entry into L1-1.
Run: python tools/route/specs/stage9_drc_fixes.py [--dry]"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common
from plan import Plan

p = Plan("P-901", "Stage 9: DRC fixes (hole spacing, small vias, U16 thermal pad, L1-1 entry)")
SMALL = [(379.96, 1830.0), (380.0, 1960.0), (2150.0, 2370.0), (545.0, 1975.0)]
p.router.add(vias=[{"n": "GND", "x": x, "y": y, "d": 18.02, "h": 8.0} for x, y in SMALL])
common.poly(p, "GND", "T", [(2020, 700), (2005.72, 714.28), (2001.57, 714.28)], 0.25)     # U8 pin stub to the 0.8 mm via
common.poly(p, "GND", "T", [(315, 700), (300.34, 714.66), (300.34, 716.1)], 0.25)        # U7, mirror image
common.poly(p, "GND", "B", [(1830, 1170), (1800, 1200), (1790, 1200)], 0.3)          # U16 thermal pad to the pin 1 via
common.poly(p, "NetC21_2", "T", [(475, 4000), (475, 3860)], 0.8)       # SW node: track to the middle of pad L1-1
p.finish(write="--dry" not in sys.argv)
print("review:", p.review.get("status"), p.review.get("problems"))
