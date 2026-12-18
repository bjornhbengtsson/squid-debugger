"""Stage 9c (Dec 18, third run): the 0.6 mm +3V3_USB feed into L1-2. Its last piece was taken off as a dangling stub
by mistake in stage 9; it comes back here, ending on the 0.3 mm track inside the pad so that Altium counts it.
Run: python tools/route/specs/stage9c_usb_feed.py [--dry]"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common
from plan import Plan

p = Plan("P-903", "Stage 9c: 0.6 mm +3V3_USB feed into L1-2")
common.poly(p, "+3V3_USB", "T", [(590, 3690), (640, 3740), (640, 3795)], 0.6)
p.finish(write="--dry" not in sys.argv)
print("review:", p.review.get("status"), p.review.get("problems"))
