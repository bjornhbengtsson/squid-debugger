"""Stage 1b (Dec 18, third run): the P4 breakout taps of the CAN pair. The pair runs U2 -> J1 past P4; pins 5 (CAN_L)
and 6 (CAN_H) hang on it as short stubs (a test header, 1 Mbit/s: a stub of a few mm is harmless).
Run: python tools/route/specs/stage1b_can_taps.py [--dry]"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common
from plan import Plan

p = Plan("P-104", "Stage 1b: P4 taps of CAN_L / CAN_H")
common.keepouts(p, jack_ring=0)
p.leg("CAN_L", "P4-5", "net", w=0.2, via="default", max_expand=400000)
p.leg("CAN_H", "P4-6", "net", w=0.2, via="default", max_expand=400000)
p.finish(write="--dry" not in sys.argv)
print("review:", p.review.get("status"), p.review.get("problems"))
