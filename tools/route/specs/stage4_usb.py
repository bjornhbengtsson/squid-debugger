"""Stage 4 of design/ROUTING_RUN_PLAN.md: USB power (+VBUS, +VBUS_PROT, +3V3_USB) at 0.6 mm.
Run: python tools/route/specs/stage4_usb.py [--dry] [--out DIR]

The buck SW / BST nets are still open (stage 1). Their fallback route (specs/stage1_buck_fallback.json) is loaded as
an obstacle here, so the copper of this stage leaves that corridor free."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common
from plan import Plan

p = Plan("P-402", "Stage 4 USB power: Pico VBUS - U4 - buck U13 - 3V3 mux U3 and 5V mux U5, 0.6 mm")
common.keepouts(p)              # J1 body, 1 mm ring round the jack pads, buck fallback corridor
common.signal_pockets(p)        # way out of the TPS2121 signal pins stays free
R = p.router

W, N = 0.6, 0.3
BIG = dict(max_expand=6000000)
# +VBUS: Pico pin -> bypass cap -> U4 IN (7) and EN (1), flag pull-up, diode-OR D10
p.leg("+VBUS", "U1-VBUS", "C23-1", w=W, neck=N, **BIG)
p.leg("+VBUS", "C23-1", "U4-7", w=W, neck=N)
p.leg("+VBUS", "U4-1", "net", w=W, neck=N)
p.leg("+VBUS", "R3-2", "net", w=W, neck=N)
# +VBUS_PROT: U4 OUT (6, 8) -> C4 -> 5V mux IN2 (U5-2) and the buck input (C18, C22, U13 VIN 2/3)
p.leg("+VBUS_PROT", "U4-6", "U4-8", w=N, neck=N, layers="T")
p.leg("+VBUS_PROT", "U4-8", "C4-2", w=W, neck=N)
p.leg("+VBUS_PROT", "C18-1", "U13-3", w=W, neck=N, layers="T")
p.leg("+VBUS_PROT", "U13-2", "net", w=W, neck=N, layers="T")
p.leg("+VBUS_PROT", "C22-1", "net", w=W, neck=N, layers="T")
p.leg("+VBUS_PROT", "C4-2", "C18-1", w=W, neck=N, **BIG)
# U5-2 is walled in on Top by the +5V_TGT track: it is fed through its in-pad via from the bottom
p.leg("+VBUS_PROT", (1996.06, 2407.48, "B"), "R27-1", w=W, neck=N, layers="B")
p.leg("+VBUS_PROT", "C3-1", "R27-1", w=W, neck=N)
p.leg("+VBUS_PROT", "C4-2", "C3-1", w=W, neck=N, **BIG)
# +3V3_USB: L1 -> output caps -> FB (U13-1); long run down the left side to the 3V3 mux IN2 (U3-2)
p.leg("+3V3_USB", "L1-2", "C20-1", w=W, neck=N, layers="T")
p.leg("+3V3_USB", "C19-1", "C20-1", w=W, neck=N, layers="T")
p.leg("+3V3_USB", "U13-1", "C20-1", w=N, neck=N)     # feedback sense: no current, taken AT the output cap, not at L1
p.leg("+3V3_USB", (397.64, 1769.69, "B"), "R18-1", w=W, neck=N, layers="B")
p.leg("+3V3_USB", "C26-1", "net", w=W, neck=N)
p.leg("+3V3_USB", "C20-1", "C26-1", w=W, neck=N, **BIG)
# diode-OR for the reference supply: far from U4, low current
p.leg("+VBUS", "D10-1", "D10-2", w=N, neck=N, layers="T")
p.leg("+VBUS", "D10-1", "R3-2", w=W, neck=N, **BIG)

# PR1 divider tap of the 3V3 mux (R14-1): the stage 3 tap ran under U3 pin 2 and shut +3V3_USB in, so it was taken
# off and is routed here, after the USB input (1 A class width 1.0 mm, 0.5 mm at the pin; it carries 0.3 mA).
p.leg("+3V3_PSU", "R14-1", "net", w=1.0, neck=0.5, **BIG)

scratch = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else None
p.finish(render=[(0, 3500, 2402, 4331, "s4_top", "both", 1.2), (0, 1500, 2402, 3600, "s4_mid", "both", 0.6), (1700, 2100, 2300, 2600, "s4_u5", "both", 2.5)],
         write="--dry" not in sys.argv, scratch=scratch)
print("review:", {k: v for k, v in p.review.items() if k != "checks"})
