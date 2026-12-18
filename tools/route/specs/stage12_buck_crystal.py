"""Stages 1 and 2 again, after the placement fix of Dec 18 (U13 and C18 turned 180, C21 between U13 and L1,
Y1 turned to 0): buck SW / BST and both crystal nets, all on top, no via.
Run: python tools/route/specs/stage12_buck_crystal.py [--dry] [--out DIR]"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from plan import Plan

p = Plan("P-102", "Buck SW / BST (AP63203 layout figure) and crystal nets CAN_OSC_1 / CAN_OSC_2, top, no via")
# SW: pin 5 -> C21-2 (boot cap) -> L1-1, as little copper as possible. BST: pin 6 -> C21-1.
p.leg("NetC21_1", "U13-6", "C21-1", w=0.5, neck=0.5, layers="T")
p.leg("NetC21_2", "U13-5", "C21-2", w=0.8, neck=0.5, layers="T")
p.leg("NetC21_2", "C21-2", "L1-1", w=0.8, neck=0.5, layers="T")
# crystal: MCP2515 OSC pins -> crystal pad -> load cap
p.leg("CAN_OSC_1", "U6-8", "Y1-3", w=0.2, layers="T")
p.leg("CAN_OSC_1", "C8-2", "Y1-3", w=0.2, layers="T")
p.leg("CAN_OSC_2", "U6-7", "Y1-1", w=0.2, layers="T")
p.leg("CAN_OSC_2", "C7-2", "Y1-1", w=0.2, layers="T")
scratch = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else None
p.finish(render=[(300, 3650, 900, 4331, "s1_buck", "top", 1.4), (1200, 1400, 1750, 1950, "s2_xtal", "top", 1.6)],
         write="--dry" not in sys.argv, scratch=scratch)
print("review:", p.review.get("status"), p.review.get("problems"), p.review.get("warnings"))
