"""Stage 8 with Freerouting (Dec 18, third run): take the auto-class nets from route_session/fr/out.ses into ONE
proposal, checked like every other plan (width, zone, 0.15 mm clearance, connectivity).

Before: Altium File > Export > Specctra Design (existing copper goes out as "type protect"), move the .dsn to
route_session/, then `python tools/route/ses.py run`.
Run: python tools/route/specs/stage8_freerouting.py [--dry] [--id P-811] [--skip NET,NET] [--only NET,NET]"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ses
from plan import Plan

AUTO = ("POWER_LOGIC", "MONITOR", "DEBUG", "SIGNAL")


def arg(name, default=""):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


p = Plan(arg("--id", "P-811"), "Stage 8: signal nets from Freerouting, round the fixed power and sense copper")
routes = ses.read_session(ses.SES.read_text(encoding="utf-8", errors="replace"))
have = {t["n"] for t in p.dump["tracks"]}
skip = set(filter(None, arg("--skip").split(",")))
only = set(filter(None, arg("--only").split(",")))
names = [n for n in sorted(routes) if p.classes.get(n) in AUTO and n not in have and n not in skip
         and (not only or n in only) and routes[n]["tracks"]]
for n in names:
    for t in routes[n]["tracks"]:
        t["n"] = n
    for v in routes[n]["vias"]:
        v["n"] = n
    p.router.add(tracks=routes[n]["tracks"], vias=routes[n]["vias"])
print(len(names), "nets taken:", ", ".join(names))
print("auto nets not in the session file:", sorted(n for n, c in p.classes.items() if c in AUTO and n not in routes and n not in have))
p.finish(write="--dry" not in sys.argv)
print("review:", p.review.get("status"), p.review.get("problems"))
print("INCOMPLETE:", sorted(n for n, c in p.conn.items() if c["groups"] > 1))
