"""Stage 6b (Dec 18, third run): the 2.5 V reference XREF_2V5 and a new OV2_3V3, after all power is on the board.

Pin 3 (XREF) of U3 and U5 is the corner pin of the lower row, next to the IN2 power pin. The finder had taken the
ground south of pin 3 for the OV2 via of pin 4, so XREF could not leave U3. Here the two pins are broken out by
hand, side by side, and the finder does the rest. OV2_3V3 must be off the board first (remove.py --nets OV2_3V3).
Run: python tools/route/specs/stage6b_xref.py [--dry] [--out DIR]"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common
from plan import Plan

p = Plan("P-603", "Stage 6b: XREF_2V5 (reference to U3 / U5 pin 3) and OV2_3V3 again, 0.25 mm")
common.keepouts(p)
W = 0.25
BIG = dict(max_expand=12000000)
p.vias([("OV2_3V3", 401.0, 1682.0, "0.6/0.3"), ("XREF_2V5", 368.0, 1700.0, "0.6/0.3"), ("XREF_2V5", 1979.0, 2246.0, "0.6/0.3")])
# U3: pin 4 straight south to its via, pin 3 south-west to its own
common.poly(p, "OV2_3V3", "T", [(401, 1738), (401, 1682)])
common.poly(p, "XREF_2V5", "T", [(382, 1738), (382, 1714), (368, 1700)])
# U5: pin 3 south past the OV2 via, to a via south of the PR1 track on the bottom
common.poly(p, "XREF_2V5", "T", [(1979, 2376), (1979, 2246)])

p.leg("OV2_3V3", (401.0, 1682.0, "B"), "R19-1", w=W, layers="B")
p.leg("OV2_3V3", "R18-2", "net", w=W, **BIG)
p.leg("OV2_3V3", "D12-1", "net", w=W, **BIG)
p.leg("XREF_2V5", "C29-1", "U10-1", w=W)
p.leg("XREF_2V5", "R13-2", "net", w=W)
p.leg("XREF_2V5", (1979.0, 2246.0, "B"), "C29-1", w=W, **BIG)
p.leg("XREF_2V5", (368.0, 1700.0, "B"), "C29-1", w=W, **BIG)
scratch = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else None
p.finish(render=[(250, 1560, 560, 1860, "s6b_u3", "both", 3.6), (1850, 2040, 2250, 2440, "s6b_u5", "both", 2.7)],
         write="--dry" not in sys.argv, scratch=scratch)
print("review:", p.review.get("status"), p.review.get("problems"))
