"""Build step 5 of design/ROUTING_HITL.md: who may route what (lock / release), and the Manual / Assist / Auto modes.

Owner states (section 1): UNASSIGNED (default), RELEASED (the router may route it), LOCKED (the engineer's: the router
never touches it), PROPOSED (shown only, while a proposal is pending). Hand edits lock a net automatically (bridge.py).

Modes (section 2):
  manual  proposals only when asked (Propose, or selecting a part with Auto propose on). Accept only by click.
  assist  when no proposal is pending, the copilot proposes the next RELEASED net by itself, one at a time
          (class priority first, then name), from the last Freerouting result. The engineer accepts or rejects.
  auto    as assist, and the HUD accepts the proposal itself when it is safe (`auto_ok`): pending, no warning, not
          STALE, every net RELEASED, no hand-routed class. Anything else stops and waits for the engineer.
  pause   (any mode) nothing happens by itself.

State lives in route_session/flow.json: {"mode", "paused", "skip": [nets rejected while in assist/auto]}.
Command line (appends to commands.jsonl, so copilot.py does the change; it must be running):
    python tools/route/flow.py release NET|CLASS ...      e.g. release DEBUG SIGNAL MONITOR
    python tools/route/flow.py lock    NET|CLASS ...
    python tools/route/flow.py mode    manual|assist|auto
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge  # noqa: E402

MODES = ("manual", "assist", "auto")
FLOW_DEFAULT = {"mode": "manual", "paused": False, "skip": []}


def load_flow(session: Path) -> dict:
    try:
        data = json.loads((session / "flow.json").read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("mode") in MODES:
            return {**FLOW_DEFAULT, **data}
    except (OSError, ValueError):
        pass
    return dict(FLOW_DEFAULT, skip=[])


def save_flow(session: Path, flow: dict, write) -> None:
    write(session / "flow.json", json.dumps(flow, indent=1) + "\n")


# ---------------------------------------------------------------- lock / release
def resolve_nets(cmd: dict, board: dict, constraints: dict, net_class: dict[str, str]) -> tuple[list[str], list[str]]:
    """Nets named by a lock/release command: "nets" (pads, or names), "parts" (every net of them but GND),
    "classes" (every net of the class). Unknown names are returned as notes."""
    import propose as propose_mod
    nets, notes = [], []
    for n in cmd.get("nets") or []:
        if n in board["pads"]:
            nets.append(n)
        elif n in (constraints.get("net_classes") or {}):
            nets += [m for m in sorted(board["pads"]) if net_class.get(m) == n]
        else:
            notes.append(f"{n}: no such net or class")
    if cmd.get("parts"):
        part_nets, more = propose_mod.nets_of_parts(board, [str(x) for x in cmd["parts"]])
        nets += part_nets
        notes += more
    for c in cmd.get("classes") or []:
        found = [m for m in sorted(board["pads"]) if net_class.get(m) == c]
        nets += found
        if not found:
            notes.append(f"{c}: no such class")
    out = []
    for n in nets:
        if n not in out:
            out.append(n)
    return out, notes


def set_owner(owners: dict[str, dict], nets: list[str], state: str, stamp: str) -> list[dict]:
    """LOCKED or RELEASED by the engineer. Returns log events."""
    events = []
    for net in nets:
        was = owners.get(net, {}).get("state", "UNASSIGNED")
        owners[net] = {"state": state, "reason": "locked by engineer" if state == "LOCKED" else "released by engineer",
                       "since": stamp, "last_edit": owners.get(net, {}).get("last_edit", stamp)}
        events.append({"received": stamp, "who": "engineer", "action": state.lower(), "net": net, "was": was})
    return events


# ---------------------------------------------------------------- assist / auto
def _priority(net: str, net_class: dict[str, str], constraints: dict) -> tuple:
    cls = (constraints.get("net_classes") or {}).get(net_class.get(net, ""), {})
    return (int(cls.get("priority", 9)), net)


def is_hand_class(net: str, net_class: dict[str, str], constraints: dict) -> bool:
    cls = (constraints.get("net_classes") or {}).get(net_class.get(net, ""), {})
    return str(cls.get("route_mode", "")).startswith("hand")


JUST_ACCEPTED_S = 15     # seconds a just-accepted net is not proposed again while its copper is not in a dump yet


def mark_accepted(flow: dict, nets, now: float) -> None:
    """Remember nets that were just accepted (found Nov 29 in Altium, HITL 23 c: the accept command is read in the same
    tick as the assist step, BEFORE the dump that shows the new copper, so assist proposed the accepted net again)."""
    recent = flow.setdefault("just_accepted", {})
    for n in nets:
        recent[n] = now


def recently_accepted(flow: dict, now: float) -> set[str]:
    recent = {n: t for n, t in (flow.get("just_accepted") or {}).items() if now - float(t) < JUST_ACCEPTED_S}
    flow["just_accepted"] = recent
    return set(recent)


def next_released(owners: dict[str, str], session: Path, net_class: dict[str, str], constraints: dict,
                  skip: list[str], recent: set[str] | None = None) -> list[str]:
    """RELEASED nets still to route, in the order assist proposes them. A net is left out when it already has copper
    on the board, was rejected in this flow (skip), was accepted a moment ago (recent: its copper is not in a dump
    yet), or is GND (ground vias come from gndvias.py)."""
    copper = bridge.load_snapshot(session) or {}       # the board as last dumped
    # Not accepted.json: it keeps the keys of accepts that were undone later (seen Nov 30), which would skip a net
    # that has no copper any more.
    todo = [n for n, s in owners.items()
            if s == "RELEASED" and n != "GND" and n not in skip and n not in (recent or set()) and not copper.get(n)]
    return sorted(todo, key=lambda n: _priority(n, net_class, constraints))


def assist_step(flow: dict, owners: dict[str, str], pending: int, session: Path, board: dict, constraints: dict,
                net_class: dict[str, str]) -> str | None:
    """In assist / auto, when nothing is pending: propose the next released net that has a Freerouting result.
    Returns a HUD message when something happened (or when there is nothing left), else None."""
    import propose as propose_mod
    if flow["mode"] == "manual" or flow["paused"] or pending:
        return None
    import time
    todo = next_released(owners, session, net_class, constraints, flow["skip"], recently_accepted(flow, time.time()))
    if not todo:
        return None
    tried = []
    for net in todo[:10]:
        msg = propose_mod.propose([], session, board, constraints, net_class, pad_nets=[net])
        if msg.startswith("proposed"):
            return f"{flow['mode']}: {msg} ({len(todo) - 1} released nets left)"
        tried.append(net)
        flow["skip"].append(net)                        # no result for it: do not try it every second
    return f"{flow['mode']}: no Freerouting result for {', '.join(tried)} - Route board, then they are tried again"


def auto_ok(review: dict, owners_file: dict[str, dict], net_class: dict[str, str], constraints: dict) -> bool:
    """May the HUD accept this proposal without a click (Auto mode)? Only when nothing at all is in doubt."""
    if review.get("status") != "pending" or review.get("warnings"):
        return False
    if "STALE" in str(review.get("source", "")):
        return False
    for net in review.get("nets") or []:
        if owners_file.get(net, {}).get("state") != "RELEASED" or is_hand_class(net, net_class, constraints):
            return False
    return bool(review.get("nets"))


def main(argv: list[str]) -> None:
    import copilot as cp
    if len(argv) < 2 or argv[0] not in ("release", "lock", "mode"):
        print(__doc__)
        return
    if argv[0] == "mode":
        cmd = {"cmd": "mode", "value": argv[1]}
    else:
        cmd = {"cmd": argv[0], "nets": argv[1:]}
    cmd["id"] = "CLI-" + dt.datetime.now().strftime("%H%M%S%f")
    cmd["ts"] = dt.datetime.now().isoformat(timespec="seconds")
    cp.SESSION.mkdir(exist_ok=True)
    with open(cp.SESSION / "commands.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(cmd) + "\n")
    print("sent to copilot.py (it must be running): " + json.dumps(cmd))


if __name__ == "__main__":
    main(sys.argv[1:])
