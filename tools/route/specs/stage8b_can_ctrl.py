"""Stage 8b (Dec 18, third run): the four signal nets Freerouting did not bring home cleanly, and what had to move
for them.

CAN_S   Freerouting's first route (kept here as numbers), pad exit at U2-8 redrawn: its neck came out 0.13 mm
        from U2-7 at class width.
CAN_TX  Freerouting, second run, as is.
CAN_RX  Freerouting, second run; its last piece ran across the unused pads U6-3 / U6-4 (CLKOUT, TX0RTS): the run
        along the pad ends is moved 0.6 mm south of them.
ST_3V3  U3 pin 9 is the corner pin of the upper row. Its only way out is north between R22-1 and R22-2, then west
        above R22-1 / C30. Two things stood there and were taken off the board first (RunRemoveTracks):
        the +3V3_PSU tap to R20-1 (via 475,2020) and the +3V3_AUX link to R17-2 (via 269,2005). ST_3V3 is drawn
        by hand, then both are routed again round it.
Run: python tools/route/specs/stage8b_can_ctrl.py [--dry] [--out DIR]"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common
import ses
import waypoints
from plan import Plan

p = Plan("P-812", "Stage 8b: CAN_S, CAN_TX, CAN_RX, ST_3V3; +3V3_PSU tap to R20-1 and +3V3_AUX to R17-2 again")
common.keepouts(p, jack_ring=0)
BIG = dict(max_expand=12000000)

# ---- CAN_S (Freerouting run 1)
CAN_S_T = [(725.4, 1629.7, 725.4, 1893.6), (725.4, 1893.6, 654.9, 1964.1), (654.9, 1964.1, 654.9, 2084.2),
           (654.9, 2084.2, 755.3, 2184.6), (755.3, 2184.6, 755.3, 3072.1), (755.3, 3072.1, 829.9, 3146.7),
           (829.9, 3146.7, 881.5, 3146.7), (881.5, 3146.7, 890.5, 3155.7), (890.5, 3155.7, 890.5, 3393.3),
           (850.8, 3393.3, 890.5, 3393.3), (692.0, 1392.9, 755.9, 1329.0), (755.9, 1329.0, 755.9, 1065.0), (755.9, 1065.0, 755.9, 1035.2),
           (801.0, 911.5, 801.0, 1012.5), (801.0, 1012.5, 778.3, 1035.2), (778.3, 1035.2, 755.9, 1035.2),
           (780.5, 862.7, 780.5, 891.0), (780.5, 891.0, 801.0, 911.5)]
CAN_S_B = [(725.4, 1629.7, 877.4, 1477.7), (877.4, 1477.7, 903.4, 1477.7), (903.4, 1477.7, 909.4, 1471.7),
           (909.4, 1471.7, 909.4, 1408.9), (909.4, 1408.9, 899.6, 1399.1), (899.6, 1399.1, 698.2, 1399.1),
           (698.2, 1399.1, 692.0, 1392.9)]
for layer, rows in (("Top Layer", CAN_S_T), ("Bottom Layer", CAN_S_B)):
    p.router.add(tracks=[{"n": "CAN_S", "l": layer, "x1": a, "y1": b, "x2": c, "y2": d, "w": 7.88} for a, b, c, d in rows])
p.router.add(vias=[{"n": "CAN_S", "x": 691.98, "y": 1392.93, "d": 20.48, "h": 9.84},
                   {"n": "CAN_S", "x": 725.35, "y": 1629.72, "d": 20.48, "h": 9.84}])

# ---- PICO_MCU_RESET ran through the ground north of C30 in a V (71,1839 - 335,2115 - 109,2340): five tracks
# are taken off the board (RunRemoveTracks) and the two ends joined again further down
import json, os
if "PICO_MCU_RESET" in os.environ.get("ROUTE_PLAN_WITHOUT", ""):      # what-if: all of the net but the V stays
    raw = json.loads((p.session / "board_dump.json").read_text(encoding="utf-8-sig"))
    V = [t for t in raw["tracks"] if t["n"] == "PICO_MCU_RESET"]
    keep = [t for t in V if not (t["l"].startswith("Top") and 1830 < min(t["y1"], t["y2"]) and max(t["y1"], t["y2"]) < 2345
                                 and max(t["x1"], t["x2"]) > 120)]
    print("MCU_RESET what-if: kept", len(keep), "of", len(V), "tracks")
    p.router.add(tracks=keep, vias=[v for v in raw["vias"] if v["n"] == "PICO_MCU_RESET"])

# ---- CAN_TX (Freerouting run 2), CAN_RX (finder: Freerouting ran it across the unused pads U6-3 / U6-4)
routes = ses.read_session(ses.SES.read_text(encoding="utf-8", errors="replace"))
r = routes["CAN_TX"]
for o in r["tracks"] + r["vias"]:
    o["n"] = "CAN_TX"
p.router.add(tracks=r["tracks"], vias=r["vias"])

# ---- hand copper round U3: ST_3V3, the +3V3_PSU tap, +3V3_AUX to R17-2
p.vias([("ST_3V3", 255.0, 1905.0, "0.6/0.3"), ("+3V3_PSU", 482.0, 2032.0, "0.6/0.3"), ("+3V3_AUX", 262.0, 2040.0, "0.6/0.3")])
common.poly(p, "ST_3V3", "B", [(255, 1860), (255, 1905)], 0.2)
common.poly(p, "ST_3V3", "T", [(443, 1829), (443, 1880), (480, 1917), (480, 2000), (470, 2010), (270, 2010),
                               (270, 1920), (255, 1905)], 0.2)
common.poly(p, "+3V3_PSU", "B", [(480, 1875), (455, 1900), (455, 2005), (482, 2032)], 0.5)
common.poly(p, "+3V3_AUX", "B", [(262, 1985), (262, 2040)], 0.3)
common.poly(p, "+3V3_AUX", "T", [(262, 2040), (272, 2030), (336.56, 2030), (381.82, 2075.26)], 0.3)
MCU_A, MCU_B = (71.48, 1838.97, "T"), (109.15, 2340.32, "T")
STEPS = {"M": lambda: p.leg("PICO_MCU_RESET", MCU_A, MCU_B, w=0.2, via="default", **BIG),
         "P": lambda: p.leg("+3V3_PSU", (482.0, 2032.0, "T"), (135.0, 2360.0, "T"), w=0.5, neck=0.5, via="default", **BIG),
         "S": lambda: (p.leg("ST_3V3", "R17-1", "net", w=0.2, via="default", **BIG),
                       p.leg("ST_3V3", "R56-1", "net", w=0.2, via="default", **BIG))}
STEPS["R"] = lambda: p.leg("CAN_RX", "U2-4", "U6-2", w=0.2, via="default", **BIG)
for step in os.environ.get("ROUTE_8B_ORDER", "RSMP"):       # this order is the one in which every leg finds a way
    STEPS[step]()
scratch = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else None
p.finish(render=[(640, 640, 1100, 1100, "s8b_u2", "both", 2.4), (100, 1780, 620, 2200, "s8b_st", "both", 2.2)],
         write="--dry" not in sys.argv, scratch=scratch)
print("review:", p.review.get("status"), p.review.get("problems"))
