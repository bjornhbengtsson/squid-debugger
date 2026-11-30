"""The HUD's "Propose for selection" and "Route board" buttons (design/ROUTING_HITL.md section 22).

Propose: the HUD sends {"cmd":"propose","parts":["R6","U6"]}. The nets of those parts are looked up in the board's
pads, and the routes Freerouting already produced for them are written as proposals:
  - auto-routed classes come from route_session/fr/out.ses      (python tools/route/ses.py run)
  - hand-routed classes come from route_session/fr/suggest.ses  (python tools/route/ses.py suggest); the card marks
    them "suggestion only" through their net class, as before
  - GND is skipped (planes; ground vias come from gndvias.py), and so is a net with fewer than two pads
  - a net that is not in the result file, or a missing result file, is named in the message. Nothing is invented.
  - a net that already has free copper on the board (accepted or drawn by hand) is skipped and named
  - a route is marked STALE on the card (still proposed; Auto does not accept it) when copper was ADDED since the
    run within clearance + widths + 0.25 mm of THAT net's route, leaving out copper that is the same run's route for
    its net (an accepted neighbour). Per net since Nov 29 (HITL 23a); before, any copper change made every route
    stale. The copper is compared by content (fr/out.copper.json, written by ses.py run, against
    copper_snapshot.json), so accepting and then undoing a route does not make a result stale. Results without that
    file: file times, whole board.
Pending proposals are replaced, as `ses.py take` does.

Route board: {"cmd":"route"} starts `ses.py run` as a separate process, so the orchestrator's 1 s loop keeps going.
One run at a time. poll_route() reports when it has finished.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge  # noqa: E402
import guide  # noqa: E402

STALE = "STALE: routed before the last copper change"
STALE_NEAR = "STALE: copper added near it since routing ({})"
MAX_PARTS = 4
_route: dict = {"proc": None, "t0": 0.0}


def nets_of_parts(board: dict, parts: list[str]) -> tuple[list[str], list[str]]:
    """(nets to propose, notes about what was skipped). Order follows the parts and their pads."""
    pins = guide.pins_of(board)
    pads = board.get("pads") or {}
    nets, notes = [], []
    for des in parts[:MAX_PARTS]:
        if des not in pins:
            notes.append(f"{des}: not on the board")
            continue
        for _, net in pins[des]:
            if net in nets or net == "GND":
                continue
            if len([p for p in pads.get(net, []) if p.get("des")]) < 2:
                continue                                  # one pad: nothing to route
            nets.append(net)
    return nets, notes


def _routed_around(ses_path: Path) -> dict | None:
    """The free copper a result was routed around, or None when the result has no record of it."""
    path = ses_path.with_name(ses_path.stem + ".copper.json")
    try:
        return json.loads(path.read_text(encoding="utf-8"))["copper"]
    except (OSError, ValueError, KeyError, TypeError):
        return None


STALE_MARGIN_MM = 0.25    # extra room on top of the clearance (class widening, Freerouting's own spacing)
SAME_POINT_MILS = 0.5     # an added track end this close to the result's own route counts as that route


def _shape(key) -> tuple[str, tuple, float, bool] | None:
    """(layer, segment or rect, half width, is_rect) of a free-copper key (bridge.free_copper form)."""
    k = tuple(key)
    if k[0] == "T":
        return k[1], k[2:6], k[6] / 2, False
    if k[0] == "V":
        return "Multi Layer", (k[1], k[2], k[1], k[2]), k[3] / 2, False
    if k[0] == "A":                                       # an arc: its whole circle, a little strict
        xc, yc, r = k[2], k[3], k[4]
        return k[1], (xc - r, yc - r, xc + r, yc + r), k[7] / 2, True
    if len(k) == 6:                                       # region / polygon: its box
        return k[1], k[2:6], 0.0, True
    return None


def _route_shapes(route: dict) -> list[tuple[str, tuple, float]]:
    out = [(t["l"], (t["x1"], t["y1"], t["x2"], t["y2"]), t["w"] / 2) for t in route.get("tracks") or []]
    out += [("Multi Layer", (v["x"], v["y"], v["x"], v["y"]), v["d"] / 2) for v in route.get("vias") or []]
    return out


def _is_from_result(net: str, key, result: dict) -> bool:
    """Added copper that IS this result's route for its net (an accepted neighbour from the same Freerouting run).
    Freerouting routed all nets of a run together, so that copper was already accounted for. Width is not compared:
    proposal.apply_class_widths may have widened it."""
    route = result.get(net) or {}
    k = tuple(key)
    if k[0] == "V":
        return any(abs(v["x"] - k[1]) <= SAME_POINT_MILS and abs(v["y"] - k[2]) <= SAME_POINT_MILS
                   for v in route.get("vias") or [])
    if k[0] != "T":
        return False
    segs = [(t["x1"], t["y1"], t["x2"], t["y2"]) for t in route.get("tracks") or [] if t["l"] == k[1]]
    pts = ((k[2], k[3]), (k[4], k[5]), ((k[2] + k[4]) / 2, (k[3] + k[5]) / 2))
    return bool(segs) and all(min(bridge._pt_seg(px, py, *s) for s in segs) <= SAME_POINT_MILS for px, py in pts)


def stale_near(net: str, before: dict, copper_now: dict, result: dict, constraints: dict) -> list[str]:
    """Nets whose copper was ADDED since the run, near this net's route (within clearance + both half widths +
    STALE_MARGIN_MM), leaving out copper that is the same run's route for that net. Removed copper does not make a
    route wrong (it only leaves more room) and is not counted. Bjorn chose per-net STALE on Nov 29 (HITL 23a): with
    the whole-board rule, Auto stopped after its first accept."""
    reach = (float((constraints.get("fab") or {}).get("clearance_preferred", 0.15)) + STALE_MARGIN_MM) / bridge.MIL
    mine = _route_shapes(result.get(net) or {})
    near = []
    for other in sorted(set(copper_now)):
        if other == net:
            continue
        old = {tuple(k) for k in before.get(other, [])}
        for key in copper_now.get(other, []):
            if tuple(key) in old or _is_from_result(other, key, result):
                continue
            shape = _shape(key)
            if shape is None:
                continue
            layer, geo, half, rect = shape
            for mlayer, seg, mhalf in mine:
                if not bridge._same_layer(layer, mlayer):
                    continue
                dist = bridge.seg_rect_dist(seg, geo) if rect else bridge.seg_seg_dist(seg, geo)
                if dist - half - mhalf < reach:
                    near.append(other or "no-net copper")
                    break
            if near and near[-1] == (other or "no-net copper"):
                break
    return near


def is_stale(ses_path: Path, session: Path, copper_now: dict | None, net: str | None = None,
             result: dict | None = None, constraints: dict | None = None) -> str | None:
    """None when the result can still be used as routed, else the STALE text for the card.
    With `net` and `result`: per net (stale_near). Without them, or for a result without a record of the copper it
    was routed around: any copper change makes it stale (file times for the oldest results)."""
    before = _routed_around(ses_path)
    if before is not None:
        if net is not None and result is not None:
            near = stale_near(net, before, copper_now or {}, result, constraints or {})
            return STALE_NEAR.format(", ".join(near[:3])) if near else None
        return STALE if bridge.diff_copper(before, copper_now or {}) else None
    return STALE if ses_path.stat().st_mtime < _last_copper_change(session) else None


def _last_copper_change(session: Path) -> float:
    times = [p.stat().st_mtime for p in (session / "copper_snapshot.json", session / "accepted.json") if p.exists()]
    return max(times) if times else 0.0


def propose(parts: list[str], session: Path, board: dict, constraints: dict, net_class: dict[str, str],
            pad_nets: list[str] | None = None) -> str:
    """Write proposals for the nets of `parts`, or, when pads were selected, for exactly the nets of those pads
    (`pad_nets`; Bjorn, Nov 30: "select a pad and route just that one"). Returns the one-line message for the HUD."""
    import ses                                            # ses imports copilot: import here, not at module load
    if pad_nets:
        nets, notes = [], []
        for net in pad_nets:
            if net == "GND":
                notes.append("GND: ground pads join the planes through a via - python tools/route/gndvias.py")
            elif net and net not in nets:
                nets.append(net)
        parts = ["pad " + "/".join(pad_nets[:3])]
    elif not parts:
        return "propose: select a part or a pad first"
    else:
        nets, notes = nets_of_parts(board, parts)
    pairs = ses.pairs_of(constraints)
    for net in list(nets):                                # a differential pair is proposed together
        if pairs.get(net) and pairs[net] not in nets:
            nets.append(pairs[net])
    classes = constraints.get("net_classes") or {}
    files = {False: session / "fr" / "out.ses", True: session / "fr" / "suggest.ses"}
    hints = {False: "run ses.py run", True: "run ses.py suggest"}
    loaded: dict[bool, dict | None] = {}
    copper_now = bridge.load_snapshot(session)
    routes, sources, skipped = {}, {}, list(notes)
    for net in nets:
        if (copper_now or {}).get(net):
            skipped.append(f"{net}: already has copper on the board")
            continue
        hand = str((classes.get(net_class.get(net, "")) or {}).get("route_mode", "")).startswith("hand")
        if hand not in loaded:
            path = files[hand]
            try:
                loaded[hand] = ses.read_session(path.read_text(encoding="utf-8", errors="replace")) if path.exists() else None
            except (ValueError, OSError):
                loaded[hand] = None
        result = loaded[hand]
        if result is None or not (result.get(net) or {}).get("tracks"):
            skipped.append(f"{net}: no Freerouting result - {hints[hand]}")
            continue
        routes[net] = result[net]
        stale = is_stale(files[hand], session, copper_now, net, result, constraints)
        sources[net] = "freerouting, " + stale if stale else "freerouting"
    for net in routes:                                    # a pair is one proposal: stale when either half is
        if pairs.get(net) in routes and sources[pairs[net]] != "freerouting":
            sources[net] = sources[pairs[net]] if sources[net] == "freerouting" else sources[net]
    names = [n for n in nets if n in routes]
    if not names:
        return "propose " + ", ".join(parts) + ": nothing to propose" + ("; " + "; ".join(skipped[:4]) if skipped else "")
    ids = ses.write_proposals(routes, names, session, pairs, sources)
    text = f"proposed {len(ids)} for {', '.join(parts[:MAX_PARTS])}: " + ", ".join(names[:6]) + (f" (+{len(names) - 6} more)" if len(names) > 6 else "")
    if skipped:
        text += "; skipped " + "; ".join(skipped[:3]) + (f" (+{len(skipped) - 3} more)" if len(skipped) > 3 else "")
    return text


# ---------------------------------------------------------------- Route board: Freerouting in the background
def start_route(session: Path, command: list[str] | None = None) -> str:
    if _route["proc"] is not None and _route["proc"].poll() is None:
        return f"already routing ({time.time() - _route['t0']:.0f} s so far)"
    if command is None:
        if not (session / "DebugBoard.dsn").exists():
            return "route: no DebugBoard.dsn - in Altium use File > Export > Specctra Design"
        command = [sys.executable, str(Path(__file__).resolve().parent / "ses.py"), "run"]
    (session / "fr").mkdir(parents=True, exist_ok=True)
    log = open(session / "fr" / "route_button.log", "w", encoding="utf-8")
    _route.update(proc=subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT), t0=time.time(), log=log)
    return "routing... (Freerouting; the HUD keeps running)"


def poll_route(session: Path) -> str | None:
    """Message when a background run has just finished, else None."""
    proc = _route["proc"]
    if proc is None or proc.poll() is None:
        return None
    import ses
    took = time.time() - _route["t0"]
    _route["proc"] = None
    try:
        _route["log"].close()
    except (KeyError, OSError):
        pass
    if proc.returncode != 0:
        return f"Freerouting run FAILED (exit code {proc.returncode}) after {took:.0f} s: see fr/route_button.log"
    path = session / "fr" / "out.ses"
    try:
        nets = ses.read_session(path.read_text(encoding="utf-8", errors="replace"))
        routed = len([n for n, r in nets.items() if r["tracks"]])
    except (OSError, ValueError):
        return f"Freerouting finished in {took:.0f} s but fr/out.ses could not be read"
    return f"Freerouting done in {took:.0f} s, {routed} nets routed: select a part and press Propose"
