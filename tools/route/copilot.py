"""Router copilot orchestrator - READ-ONLY stub (design/ROUTING_HITL.md, build steps 1 and 7).

Reads   tools/altium/pcb_dump.txt, design/routing_constraints.yaml, reference/parts.yaml
Writes  route_session/state.json   full session state (atomic: .tmp, then rename)
        route_session/state.hud    the same state as flat key=value lines for the Altium HUD
        route_session/parts.hud    designator|part|use|datasheet|layout_url|layout_label|notes
        route_session/log.jsonl    every command received from the HUD and every ownership event
        route_session/apply.hud    the copper the HUD's Accept button creates (pending proposal only)
Reads   route_session/commands.jsonl  (appended by the HUD: accept, reject; pause, mode, ask are only logged)
        route_session/board_dump.json (written by the HUD's bridge dump: copper + Altium's ratsnest)
Writes  route_session/owners.json, copper_snapshot.json  (nets locked because their copper was edited by hand)

The two .hud files exist because DelphiScript has no JSON or YAML parser. They are derived views;
state.json stays the source of truth.

    python tools/route/copilot.py            write once and exit
    python tools/route/copilot.py --watch    rewrite every second (heartbeat), pick up commands

It routes nothing and never touches the board file.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge  # noqa: E402
import guide  # noqa: E402
import ask as ask_mod  # noqa: E402
import flow as flow_mod  # noqa: E402
import propose as propose_mod  # noqa: E402
import proposal  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DUMP = ROOT / "tools" / "altium" / "pcb_dump.txt"
CONSTRAINTS = ROOT / "design" / "routing_constraints.yaml"
PARTS = ROOT / "reference" / "parts.yaml"
SESSION = ROOT / "route_session"

OWNER_STATES = ("LOCKED", "PROPOSED", "RELEASED", "UNASSIGNED")
MODES = ("manual", "assist", "auto")
DEFAULT_MODE = "assist"            # ROUTING_HITL.md section 2
HUD_HEADER = "# router copilot HUD view v1 - derived from state.json, do not edit"
BAR_CELLS = 40


# ---------------------------------------------------------------- board dump
def parse_dump(path: Path) -> dict:
    """pcb_dump.txt (written by DumpV1) -> {'components': {des: {...}}, 'pads': {net: [pad, ...]},
    'obstacles': [every pad, also those without a net, with its net name]}."""
    components: dict[str, dict] = {}
    pads: dict[str, list] = defaultdict(list)
    obstacles = []
    for line in path.read_text(encoding="latin-1").splitlines():
        f = line.split("|")
        if f[0] == "C" and len(f) >= 4:
            components.setdefault(f[1], {}).update(footprint=f[2], layer=f[3])
        elif f[0] == "B" and len(f) >= 5:
            components.setdefault(f[1], {}).update(lib_ref=f[3], comment=f[4])
        elif f[0] == "P" and len(f) >= 12:
            box = tuple(float(v) for v in f[7:11])            # left, bottom, right, top (mils)
            pad = {"des": f[1], "pad": f[2], "layer": f[3], "box": box}
            obstacles.append(dict(pad, net=f[11]))
            if f[11]:
                pads[f[11]].append(pad)
    return {"components": components, "pads": dict(pads), "obstacles": obstacles}


def _touch(a: dict, b: dict) -> bool:
    """Two same-net pads that overlap on a shared layer are already joined (via-in-pad stubs, split thermal pads)."""
    if a["layer"] != b["layer"] and "Multi Layer" not in (a["layer"], b["layer"]):
        return False
    A, B = a["box"], b["box"]
    return A[0] <= B[2] and B[0] <= A[2] and A[1] <= B[3] and B[1] <= A[3]


def connections_per_net(pads: dict) -> dict[str, int]:
    """Connections a net needs = (groups of pads not already touching) - 1. Sum = Altium's ratsnest count."""
    out = {}
    for net, ps in pads.items():
        parent = list(range(len(ps)))

        def find(i: int) -> int:
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        for i in range(len(ps)):
            for j in range(i):
                if _touch(ps[i], ps[j]):
                    parent[find(i)] = find(j)
        out[net] = len({find(i) for i in range(len(ps))}) - 1
    return out


# ---------------------------------------------------------------- constraints
def net_classes(constraints: dict, board_nets: list[str]) -> dict[str, str]:
    """net -> class name. Nets not listed anywhere fall into the class whose nets == 'default'."""
    out, default = {}, "SIGNAL"
    for name, cls in (constraints.get("net_classes") or {}).items():
        nets = cls.get("nets")
        if nets == "default":
            default = name
            continue
        for n in list(nets or []) + list(cls.get("diff_pair") or []):
            out[n] = name
    return {n: out.get(n, default) for n in board_nets}


def listed_nets(constraints: dict) -> set[str]:
    out = set()
    for cls in (constraints.get("net_classes") or {}).values():
        if isinstance(cls.get("nets"), list):
            out.update(cls["nets"])
        out.update(cls.get("diff_pair") or [])
    return out


# ---------------------------------------------------------------- parts
def parts_by_designator(parts_yaml: dict) -> dict[str, dict]:
    """parts.yaml -> {designator: entry}. layout_url carries #page=N only when layout_page is set."""
    out = {}
    for part, p in (parts_yaml.get("parts") or {}).items():
        url = p.get("datasheet") or ""
        page = p.get("layout_page")
        entry = {
            "part": part,
            "use": p.get("use") or "",
            "datasheet": url,
            "revision": p.get("revision") or "",
            "layout_page": page,
            "layout_url": (f"{url}#page={page}" if page else url) if url else "",
            "layout_label": (f"Layout p.{page}" if page else "Layout (search)") if url else "",
            "notes": list(p.get("notes") or []),
            "notes_ref": p.get("notes_ref") or "",
        }
        for des in p.get("designators") or []:
            out[des] = entry
    return out


def lookup_part(des: str, index: dict[str, dict], components: dict[str, dict] | None = None) -> dict:
    """Entry for one designator. A part without a parts.yaml entry gets its board comment and no datasheet."""
    if des in index:
        return dict(index[des], designator=des, has_datasheet=bool(index[des]["datasheet"]))
    c = (components or {}).get(des, {})
    return {"designator": des, "part": c.get("comment") or c.get("lib_ref") or "?", "use": "", "datasheet": "",
            "revision": "", "layout_page": None, "layout_url": "", "layout_label": "", "notes": [],
            "notes_ref": "", "has_datasheet": False}


def duplicate_designators(parts_yaml: dict) -> list[str]:
    seen = Counter(d for p in (parts_yaml.get("parts") or {}).values() for d in p.get("designators") or [])
    return sorted(d for d, n in seen.items() if n > 1)


# ---------------------------------------------------------------- state
def build_checks(board: dict, constraints: dict, parts_yaml: dict, progress: dict,
                 dump: dict | None = None, net_class: dict[str, str] | None = None) -> list[dict]:
    """status: ok | warn | fail | na (na = not evaluated). `dump` = bridge dump (board_dump.json) or None."""
    checks = []

    def add(cid, status, text):
        checks.append({"id": cid, "status": status, "text": text})

    un = progress["unrouted"]
    add("HF-UNROUTED", "fail" if un else "ok", f"unrouted_connections > 0: {un} unrouted")
    add("HF-DRC", "na", "drc_violations: not evaluated (run the Altium DRC)")
    if dump is None:
        for cid, rule in (("HF-WIDTH", "power_class_width_violations"), ("HF-ZONE", "copper_in_zone_violations")):
            add(cid, "na", f"{rule}: not evaluated (no bridge dump yet)")
    else:
        add("HF-WIDTH", *bridge.width_check(dump, constraints))
        add("HF-ZONE", *bridge.zone_check(dump, constraints, net_class or {}))
        planes = bridge.plane_check(dump)
        if planes:
            add("GR-PLANES", *planes)
        loose = len(bridge.free_copper(dump).get("", []))
        if loose:
            add("BR-NONET", "warn", f"{loose} copper primitives without a net")
        info = bridge.summary(dump)
        if info["errors"]:
            add("BR-ERRORS", "warn", f"bridge dump skipped: {info['errors'].strip()}")
        if info["unrouted"] is None:
            add("BR-CONN", "warn", "bridge dump has no ratsnest count: routed cannot be computed")
        if info["board"] and info["board"].lower() != "debugboard.pcbdoc":
            add("BR-BOARD", "warn", f"bridge dump is from {info['board']}, not DebugBoard.PcbDoc")

    missing = sorted(listed_nets(constraints) - set(board["pads"]))
    add("CS-NETS", "warn" if missing else "ok",
        "constraint nets not on the board: " + ", ".join(missing) if missing else "all constraint nets exist on the board")

    index = parts_by_designator(parts_yaml)
    ghost = sorted(set(index) - set(board["components"]))
    add("PT-DES", "warn" if ghost else "ok",
        "parts.yaml designators not on the board: " + ", ".join(ghost) if ghost else "all parts.yaml designators are on the board")
    dup = duplicate_designators(parts_yaml)
    if dup:
        add("PT-DUP", "warn", "designators listed under two parts: " + ", ".join(dup))
    unverified = sorted({e["part"] for e in index.values() if e["datasheet"] and not e["layout_page"]})
    add("PT-PAGE", "warn" if unverified else "ok",
        f"layout page not verified for {len(unverified)} part types (link opens page 1)" if unverified
        else "every datasheet has a verified layout page")
    return checks


def build_state(board: dict, constraints: dict, parts_yaml: dict, *, mode: str = DEFAULT_MODE, heartbeat: int = 0,
                messages: list[str] | None = None, now: dt.datetime | None = None,
                dump: dict | None = None, owner_records: dict[str, dict] | None = None,
                proposals: list[dict] | None = None) -> dict:
    """`dump` = bridge dump or None. `owner_records` = owners.json content ({net: {'state': ...}}).
    `proposals` = proposal.load_proposals(); a net of a pending proposal shows as PROPOSED."""
    per_net = connections_per_net(board["pads"])
    total = sum(per_net.values())
    info = bridge.summary(dump) if dump else None
    if info and info["unrouted"] is not None:
        # Altium's own ratsnest: one line per connection still open. Total stays the pad-based count.
        unrouted = min(info["unrouted"], total)
        progress = {"routed": total - unrouted, "total": total, "unrouted": unrouted,
                    "source": f"bridge dump {info['seq']}: Altium ratsnest lines"}
    else:
        progress = {"routed": 0, "total": total, "unrouted": total,
                    "source": "pads only (no bridge dump with a ratsnest count yet), so routed is 0 by definition"}
    classes = net_classes(constraints, sorted(board["pads"]))
    owners = {net: (owner_records or {}).get(net, {}).get("state", "UNASSIGNED") for net in sorted(board["pads"])}
    for p in proposals or []:                      # researched class widths first: shown, checked and accepted as such
        if not p.get("error"):
            proposal.apply_class_widths(p, constraints, classes)
    reviews = [proposal.review(p, set(board["pads"]), owners, constraints, classes, board.get("obstacles"), dump)
               for p in proposals or []]
    batch = proposal.select_batch([p for p in proposals or [] if not p.get("error")], reviews, constraints, classes)
    for r in reviews:
        if r["status"] == "pending":
            for net in r["nets"]:
                owners[net] = "PROPOSED"           # shown only: owners.json keeps the engineer's decisions
    counts = {s: 0 for s in OWNER_STATES}
    counts.update(Counter(owners.values()))
    return {
        "schema": 1,
        "updated": (now or dt.datetime.now()).isoformat(timespec="seconds"),
        "heartbeat": heartbeat,
        "mode": mode,
        "paused": False,
        "batch": None,
        "progress": progress,
        "owner_counts": counts,
        "owners": owners,
        "net_class": classes,
        "batch": {"ids": batch["ids"], "tracks": batch["tracks"], "vias": batch["vias"], "left_out": batch["left_out"],
                  "text": proposal.batch_text(batch)},
        "proposals": reviews,
        "bridge": info,
        "checks": build_checks(board, constraints, parts_yaml, progress, dump, classes),
        "messages": list(messages or []),
        "constraints_version": constraints.get("version", 0),
        "components": len(board["components"]),
    }


# ---------------------------------------------------------------- writers
HUD_LOCK = ".hudlock"        # route_session/<name>.hudlock exists while a .hud file is being replaced (see below)


def write_atomic(path: Path, text: str, *, encoding: str = "utf-8", retries: int = 25) -> None:
    """Write beside `path`, then rename over it, so a reader never sees a half-written file.
    Unchanged content is not rewritten (found Nov 30: the HUD reads state.hud every second, and a read that met the
    rename failed with EFOpenError; with copilot_hud.pas open in Altium's editor the script debugger then stopped
    behind a hidden dialog and Altium later crashed). For .hud files a lock file marks the replace, and the HUD skips
    its read while it exists."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = text.encode("utf-8-sig" if encoding == "utf-8-sig" else encoding)
    try:
        if path.read_bytes() == data:
            return
    except OSError:
        pass
    lock = path.with_name(path.name + HUD_LOCK) if path.suffix == ".hud" else None
    if lock:
        lock.write_bytes(b"")
    try:
        _replace(path, text, encoding, retries)
    finally:
        if lock:
            try:
                lock.unlink()
            except OSError:
                pass


def _replace(path: Path, text: str, encoding: str, retries: int) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding=encoding, newline="") as fh:
        fh.write(text)
    for _ in range(retries):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:                  # Windows: the HUD has the file open this instant
            time.sleep(0.02)
    raise PermissionError(f"could not replace {path}: still open in another program")


def write_state(state: dict, session: Path = SESSION) -> Path:
    path = session / "state.json"
    write_atomic(path, json.dumps(state, indent=1) + "\n")
    return path


def _flat(text) -> str:
    return " ".join(str(text).replace("|", "/").split())


def hud_state_text(state: dict) -> str:
    p, c = state["progress"], state["owner_counts"]
    pct = 100.0 * p["routed"] / p["total"] if p["total"] else 0.0
    cells = round(BAR_CELLS * pct / 100)
    lines = [
        HUD_HEADER,
        f"mode={state['mode']}",
        f"paused={'yes' if state['paused'] else 'no'}",
        f"heartbeat={state['heartbeat']}",
        f"updated={state['updated']}",
        f"progress_text={p['routed']} / {p['total']} connections routed ({pct:.1f} %)",
        f"progress_bar=[{'#' * cells}{'.' * (BAR_CELLS - cells)}]",
        f"owners_text=locked {c['LOCKED']}   released {c['RELEASED']}   pending {c['PROPOSED']}   unassigned {c['UNASSIGNED']}",
    ]
    lines.append(f"auto_ok={'yes' if state.get('auto_ok') else 'no'}")
    lines.append(f"answer_id={state.get('answer_id', '')}")
    lines.append(f"rule_pending={'yes' if state.get('rule_pending') else 'no'}")
    lines.append(f"asking={'yes' if state.get('asking') else 'no'}")
    lines.append(f"current_key={_flat(state.get('current_key', ''))}")
    props = state.get("proposals") or []
    card = proposal.card_text(props[0]) if props else "none"
    if len(props) > 1:
        n, of = state.get("proposal_pos") or (1, len(props))
        card = f"[{n} of {of}, < > to step]  " + card
    lines.append(f"proposal_text={_flat(card)}")
    b = state.get("batch") or {}
    lines.append(f"batch_text={_flat(b.get('text', 'batch: none'))}")
    lines.append(f"batch_count={len(b.get('ids') or [])}")
    lines += [f"check={ch['status'].upper()}|{_flat(ch['text'])}" for ch in state["checks"]]
    lines += [f"message={_flat(m)}" for m in state["messages"][-3:]]
    return "\r\n".join(lines) + "\r\n"


def hud_parts_text(board: dict, parts_yaml: dict, constraints: dict | None = None,
                   sheets: dict | None = None) -> str:
    """One line per designator: des|part|use|datasheet|layout_url|layout_label|notes|schematic_picture|sheet_label.
    With `constraints`, the notes start with the routing guidance for the part's nets (guide.guidance): its
    schematic sheet, special roles (decoupling capacitor, differential pair, crystal ...) and the researched rule."""
    index = parts_by_designator(parts_yaml)
    classes = net_classes(constraints, sorted(board.get("pads") or {})) if constraints else {}
    pins = guide.pins_of(board) if constraints else {}
    sheets = sheets if sheets is not None else (guide.sheet_index() if constraints else {})
    lines = [HUD_HEADER]
    for des in sorted(set(board["components"]) | set(index)):
        e = lookup_part(des, index, board["components"])
        sheet = sheets.get(des)
        notes = list(e["notes"])
        if constraints:
            notes = guide.guidance(des, pins.get(des, []), classes, constraints, sheet) + notes
        fields = [des, e["part"], e["use"], e["datasheet"], e["layout_url"], e["layout_label"], " ; ".join(notes),
                  guide.sheet_picture(sheet), f"Sheet {sheet[0]}" if sheet else ""]
        lines.append("|".join(_flat(f) for f in fields))
    return "\r\n".join(lines) + "\r\n"


def write_hud_views(state: dict, board: dict, parts_yaml: dict, session: Path = SESSION,
                    constraints: dict | None = None) -> None:
    # utf-8-sig: Delphi's TStringList.LoadFromFile needs the BOM to read non-ASCII (Würth, µ) correctly.
    write_atomic(session / "state.hud", hud_state_text(state), encoding="utf-8-sig")
    write_atomic(session / "parts.hud", hud_parts_text(board, parts_yaml, constraints), encoding="utf-8-sig")


# ---------------------------------------------------------------- commands (HUD -> orchestrator)
def read_commands(session: Path, seen: int) -> tuple[list[dict], int]:
    """Lines of commands.jsonl after the first `seen` ones. A line that is not JSON is kept as {'cmd': 'invalid'}."""
    path = session / "commands.jsonl"
    if not path.exists():
        return [], 0
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")     # DelphiScript saves in the Windows ANSI code page
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if len(lines) < seen:                                  # file was cleared: start again
        seen = 0
    out = []
    for ln in lines[seen:]:
        try:
            cmd = json.loads(ln)
            if not isinstance(cmd, dict):
                raise ValueError
        except ValueError:
            cmd = {"cmd": "invalid", "raw": ln}
        out.append(cmd)
    return out, len(lines)


def fresh_commands(commands: list[dict], session: Path) -> list[dict]:
    """Commands not yet in log.jsonl (same id, timestamp and content). After a restart the line counter starts at 0
    and commands.jsonl is read from the top again; old commands must not be replayed."""
    done = set()
    log_path = session / "log.jsonl"
    if log_path.exists():
        for ln in log_path.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.dumps(json.loads(ln)["command"], sort_keys=True))
            except (ValueError, KeyError, TypeError):
                pass
    return [c for c in commands if json.dumps(c, sort_keys=True) not in done]


def load_accepted(session: Path) -> dict[str, dict]:
    """accepted.json: {net: {'keys': [...], 'lock': bool, 'ids': [...]}} = copper that came from an Accept."""
    path = session / "accepted.json"
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


def _file_proposal(pid: str, session: Path, folder: str) -> None:
    src = session / "proposals" / f"{pid}.json"
    dest = session / "proposals" / folder
    dest.mkdir(parents=True, exist_ok=True)
    n = len(list(dest.glob(f"{pid}*.json")))
    os.replace(src, dest / (f"{pid}.json" if n == 0 else f"{pid}_{n + 1}.json"))


def _record_accept(pid: str, lock: bool, session: Path) -> str:
    """Record one proposal's copper as accepted (accepted.json) and file it under accepted/. '' = done, else why not."""
    if not pid or not (session / "proposals" / f"{pid}.json").exists():
        return f"no proposal {pid or '(no id)'}"
    prop = next((p for p in proposal.load_proposals(session) if p["id"] == pid and not p.get("error")), None)
    if prop is None:
        return f"proposal {pid} could not be read"
    try:                                               # the HUD created the copper at the class widths (apply.hud)
        constraints = load_inputs()[1]
        proposal.apply_class_widths(prop, constraints, net_classes(constraints, prop["nets"]))
    except (OSError, ValueError, KeyError):
        pass
    accepted = load_accepted(session)
    for net, keys in proposal.copper_keys(prop).items():
        rec = accepted.setdefault(net, {"keys": [], "lock": False, "ids": []})
        rec["keys"] += [list(k) for k in keys]
        rec["lock"] = bool(lock) or bool(rec.get("lock"))
        rec["ids"].append(pid)
    write_atomic(session / "accepted.json", json.dumps(accepted) + "\n")
    _file_proposal(pid, session, "accepted")
    return ""


def _mark_accepted(session: Path, nets: list[str]) -> None:
    """Assist / Auto must not propose these nets again before the dump that shows their copper (flow.mark_accepted)."""
    if not nets:
        return
    flow = flow_mod.load_flow(session)
    flow_mod.mark_accepted(flow, nets, time.time())
    flow_mod.save_flow(session, flow, write_atomic)


def _live_board(session: Path) -> tuple[dict, dict]:
    """(board with the live pads when there is a dump or a pads cache, constraints)."""
    board, constraints, _ = load_inputs()
    dump = bridge.load_dump(session)
    live = (bridge.board_from_dump(dump) if dump else None) or bridge.load_pads_cache(session)
    return (live or board), constraints


def get_current(session: Path) -> str | None:
    """The proposal the card, the ghost and Accept work on (route_session/current.txt); None = the first one."""
    try:
        return (session / "current.txt").read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def set_current(session: Path, pid: str | None) -> None:
    session.mkdir(parents=True, exist_ok=True)
    write_atomic(session / "current.txt", (pid or "") + "\n")


def order_current_first(proposals: list[dict], current: str | None) -> list[dict]:
    """The same list turned so the current proposal comes first (everything downstream uses the first one)."""
    ids = [p["id"] for p in proposals]
    i = ids.index(current) if current in ids else 0
    return proposals[i:] + proposals[:i]


def act_on(cmd: dict, session: Path) -> tuple[str, str]:
    """Carry out one HUD command. Returns (action for the log, text for the HUD).
    accept: the HUD has ALREADY put the proposal's copper on the board; here it is recorded as accepted copper
            (so the next dump does not take it for a hand edit) and the proposal file is filed under accepted/.
    accept_batch: the same for every proposal in "proposals"; one log line per proposal plus the batch line.
    reject: the proposal file is filed under rejected/.  Everything else is only logged."""
    kind = cmd.get("cmd")
    if kind == "accept_batch":
        ids = [str(i) for i in cmd.get("proposals") or []]
        nets_of = {p["id"]: p.get("nets") or [] for p in proposal.load_proposals(session) if not p.get("error")}
        done, failed = [], []
        stamp = dt.datetime.now().isoformat(timespec="seconds")
        with open(session / "log.jsonl", "a", encoding="utf-8") as fh:
            for pid in ids:
                why = _record_accept(pid, bool(cmd.get("lock")), session)
                (failed if why else done).append(pid)
                fh.write(json.dumps({"received": stamp, "who": "engineer", "action": "accept" if not why else "accept_unknown",
                                     "proposal": pid, "batch": cmd.get("id"), **({"why": why} if why else {})}) + "\n")
        _mark_accepted(session, [n for pid in done for n in nets_of.get(pid, [])])
        text = f"accepted batch of {len(done)}: " + ", ".join(done[:6]) + (f" (+{len(done) - 6} more)" if len(done) > 6 else "")
        if failed:
            text += f"; NOT recorded: {', '.join(failed)}"
        return "accept_batch", text
    if kind == "propose":                             # nets of the selected parts (or pads) -> proposals from Freerouting
        parts = [str(x) for x in cmd.get("parts") or []]
        pad_nets = [str(x) for x in cmd.get("nets") or []]
        board, constraints = _live_board(session)
        set_current(session, None)                    # new proposals: start at the first one
        return "propose", propose_mod.propose(parts, session, board, constraints,
                                              net_classes(constraints, sorted(board["pads"])), pad_nets)
    if kind in ("next", "prev"):                      # step through the pending proposals
        ids = [p["id"] for p in proposal.load_proposals(session)]
        if not ids:
            return kind, "no proposals to step through"
        cur = get_current(session)
        i = ids.index(cur) if cur in ids else 0
        i = (i + (1 if kind == "next" else -1)) % len(ids)
        set_current(session, ids[i])
        return kind, f"showing {ids[i]} ({i + 1} of {len(ids)}) - press Show ghost to draw it"
    if kind == "route":                               # "Route board": Freerouting in the background
        return "route", propose_mod.start_route(session)
    if kind == "mode":                                # build step 5: manual / assist / auto
        value = str(cmd.get("value") or "")
        if value not in flow_mod.MODES:
            return "mode_unknown", f"mode: no such mode {value!r}"
        flow = flow_mod.load_flow(session)
        flow["mode"] = value
        flow["skip"] = []                             # a new mode starts over with every released net
        flow_mod.save_flow(session, flow, write_atomic)
        return "mode", f"mode {value}" + {"manual": ": proposals only when you ask",
                                          "assist": ": proposes the released nets one by one; you accept",
                                          "auto": ": proposes AND accepts released nets that pass every check"}[value]
    if kind == "pause":
        flow = flow_mod.load_flow(session)
        flow["paused"] = not flow["paused"]
        flow_mod.save_flow(session, flow, write_atomic)
        return "pause", "PAUSED: nothing happens by itself" if flow["paused"] else "resumed"
    if kind in ("ask", "rule"):                       # build step 6: questions and new rules, answered by Claude
        board, constraints = _live_board(session)
        _, _, parts_yaml = load_inputs()
        try:
            last = json.loads((session / "state.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            last = None
        context = ask_mod.build_context(session, last, constraints, parts_yaml, [str(x) for x in cmd.get("parts") or []])
        return kind, ask_mod.start(kind, str(cmd.get("text") or ""), session, context, constraints, set(board["pads"]))
    if kind in ("rule_approve", "rule_discard"):
        return kind, ask_mod.decide_rule(kind == "rule_approve", session)
    if kind in ("lock", "release"):                   # owner decisions of the engineer (authority model, section 1)
        board, constraints = _live_board(session)
        classes = net_classes(constraints, sorted(board["pads"]))
        nets, notes = flow_mod.resolve_nets(cmd, board, constraints, classes)
        if not nets:
            return f"{kind}_none", f"{kind}: nothing to {kind}" + ("; " + "; ".join(notes[:3]) if notes else "")
        owners = bridge.load_owners(session)
        stamp = dt.datetime.now().isoformat(timespec="seconds")
        events = flow_mod.set_owner(owners, nets, "LOCKED" if kind == "lock" else "RELEASED", stamp)
        write_atomic(session / "owners.json", json.dumps(owners, indent=1, sort_keys=True) + "\n")
        if kind == "release":
            flow = flow_mod.load_flow(session)
            flow["skip"] = [n for n in flow["skip"] if n not in nets]     # released again: try it again
            flow_mod.save_flow(session, flow, write_atomic)
        with open(session / "log.jsonl", "a", encoding="utf-8") as fh:
            for ev in events:
                fh.write(json.dumps(ev) + "\n")
        shown = ", ".join(nets[:5]) + (f" (+{len(nets) - 5} more)" if len(nets) > 5 else "")
        return kind, ("LOCKED: " if kind == "lock" else "RELEASED: ") + shown + ("; " + "; ".join(notes[:2]) if notes else "")
    if kind not in ("accept", "reject"):
        detail = cmd.get("value") or cmd.get("text") or ""
        return "logged_only", f"logged: {kind or '?'} {detail}".strip() + " (not acted on yet)"
    pid = str(cmd.get("proposal") or "")              # "id" is the command's own id (H-12), added by the HUD
    if kind == "accept":
        nets = next((p["nets"] for p in proposal.load_proposals(session) if p["id"] == pid and not p.get("error")), [])
        why = _record_accept(pid, bool(cmd.get("lock")), session)
        if not why and nets:
            _mark_accepted(session, nets)
        if why:
            return ("accept_unknown" if why.startswith("no proposal") else "accept_unreadable"), f"accept: {why}"
        return ("accept_lock" if cmd.get("lock") else "accept"), f"accepted {pid}" + (" and locked" if cmd.get("lock") else "")
    if not pid or not (session / "proposals" / f"{pid}.json").exists():
        return "reject_unknown", f"reject: no proposal {pid or '(no id)'}"
    flow = flow_mod.load_flow(session)
    if flow["mode"] != "manual":                      # assist / auto: do not propose the same net again in this flow
        nets = next((p["nets"] for p in proposal.load_proposals(session) if p["id"] == pid), [])
        flow["skip"] = sorted(set(flow["skip"]) | set(nets))
        flow_mod.save_flow(session, flow, write_atomic)
    _file_proposal(pid, session, "rejected")
    why = f": {cmd['why']}" if cmd.get("why") else ""
    return "reject", f"rejected {pid}{why}"


# Commands that change something. Sent while copilot.py was not running, they are NOT carried out when it starts:
# the board and the proposals may have changed since the click (decision Bjorn, Nov 30). Ask, mode and pause are kept.
ACTION_COMMANDS = ("accept", "accept_batch", "reject", "propose", "route", "next", "prev", "lock", "release",
                   "rule_approve", "rule_discard")


def log_commands(commands: list[dict], session: Path, now: dt.datetime | None = None,
                 backlog: bool = False) -> list[str]:
    """Act on each new command and append it to log.jsonl. Returns one HUD message per command.
    A command already in log.jsonl is skipped. backlog=True (the first read after copilot.py starts): action
    commands are logged as expired instead of carried out."""
    if not commands:
        return []
    commands = fresh_commands(commands, session)
    if not commands:
        return []
    stamp = (now or dt.datetime.now()).isoformat(timespec="seconds")
    session.mkdir(parents=True, exist_ok=True)
    msgs = []
    for cmd in commands:
        if backlog and cmd.get("cmd") in ACTION_COMMANDS:
            action, text = "expired", f"ignored {cmd.get('cmd')}: sent while copilot.py was not running - click again"
        else:
            action, text = act_on(cmd, session)
        with open(session / "log.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"received": stamp, "who": "engineer", "action": action, "command": cmd}) + "\n")
        msgs.append(f"{stamp[11:]} {text}")
    return msgs


# ---------------------------------------------------------------- hand edits (bridge dump -> owners)
def track_hand_edits(dump: dict, owner_records: dict[str, dict], session: Path,
                     now: dt.datetime | None = None) -> list[str]:
    """Compare the dump's free copper with the last snapshot; lock every net that changed (HITL rule 3).
    Updates owner_records in place, rewrites owners.json and copper_snapshot.json, appends to log.jsonl.
    Returns HUD messages. Does nothing when the copper is unchanged."""
    copper = bridge.free_copper(dump)
    before = bridge.load_snapshot(session)
    if before is not None and not bridge.diff_copper(before, copper):
        return []
    stamp = (now or dt.datetime.now()).isoformat(timespec="seconds")
    events = bridge.lock_hand_edits(owner_records, before, copper, stamp, dump.get("seq"), load_accepted(session))
    write_atomic(session / "copper_snapshot.json", bridge.snapshot_text(copper, dump.get("seq")))
    if not events:
        return []
    write_atomic(session / "owners.json", json.dumps(owner_records, indent=1, sort_keys=True) + "\n")
    with open(session / "log.jsonl", "a", encoding="utf-8") as fh:
        for ev in events:
            fh.write(json.dumps(ev) + "\n")
    gone = {ev["net"] for ev in events if ev["action"] == "accepted_copper_removed" and not copper.get(ev["net"])}
    if gone:                                       # an undone Accept: forget its copper, so the same track drawn by
        accepted = load_accepted(session)          # hand later is a hand edit again (found Nov 30)
        if any(n in accepted for n in gone):
            write_atomic(session / "accepted.json", json.dumps({n: r for n, r in accepted.items() if n not in gone}) + "\n")
    out = []
    for action, label in (("accepted_copper", "accepted copper on the board"),
                          ("accepted_copper_removed", "accepted copper taken off again"), ("hand_edit_lock", "LOCKED")):
        evs = [ev for ev in events if ev["action"] == action]
        if evs:
            nets = [ev["net"] for ev in evs]
            shown = ", ".join(nets[:6]) + (f" (+{len(nets) - 6} more)" if len(nets) > 6 else "")
            out.append(f"{stamp[11:]} {label} ({evs[0]['reason']}): {shown}")
    return out


# ---------------------------------------------------------------- main
def load_inputs(dump: Path = DUMP, constraints: Path = CONSTRAINTS, parts: Path = PARTS):
    base = yaml.safe_load(constraints.read_text(encoding="utf-8")) or {}
    return (parse_dump(dump),
            ask_mod.merged_constraints(base),             # + approved requirements (design/routing_requirements.yaml)
            yaml.safe_load(parts.read_text(encoding="utf-8")) or {})


def run_once(session: Path = SESSION, heartbeat: int = 0, seen: int = 0, messages: list[str] | None = None,
             backlog: bool = False):
    commands, seen = read_commands(session, seen)
    messages = (messages or []) + log_commands(commands, session, backlog=backlog)
    board, constraints, parts_yaml = load_inputs()        # after the commands: an approved rule applies this tick
    messages += ask_mod.poll(session)
    done = propose_mod.poll_route(session)
    if done:
        messages.append(dt.datetime.now().isoformat(timespec="seconds")[11:] + " " + done)
    dump = bridge.load_dump(session)
    owner_records = bridge.load_owners(session)
    if dump:
        live = bridge.board_from_dump(dump)
        if live:                                           # full dump: keep its pads for the copper-only dumps
            write_atomic(session / "pads_cache.json", json.dumps(live) + "\n")
        board = live or bridge.load_pads_cache(session) or board
        messages += track_hand_edits(dump, owner_records, session)
    flow = flow_mod.load_flow(session)
    classes_now = net_classes(constraints, sorted(board["pads"]))
    pending = len(list((session / "proposals").glob("P-*.json"))) if (session / "proposals").exists() else 0
    owner_states = {n: r.get("state", "UNASSIGNED") for n, r in owner_records.items()}
    skip_before = list(flow["skip"])
    step = flow_mod.assist_step(flow, owner_states, pending, session, board, constraints, classes_now)
    if flow["skip"] != skip_before:
        flow_mod.save_flow(session, flow, write_atomic)
    if step and step != flow.get("last_message"):
        messages.append(dt.datetime.now().isoformat(timespec="seconds")[11:] + " " + step)
        flow["last_message"] = step
        flow_mod.save_flow(session, flow, write_atomic)
    proposals = proposal.load_proposals(session)
    state = build_state(board, constraints, parts_yaml, mode=flow["mode"], heartbeat=heartbeat, messages=messages[-10:],
                        dump=dump, owner_records=owner_records, proposals=proposals)
    state["paused"] = flow["paused"]
    if state["proposals"]:
        ids = sorted(r["id"] for r in state["proposals"])
        state["proposals"] = order_current_first(state["proposals"], get_current(session))
        state["proposal_pos"] = (ids.index(state["proposals"][0]["id"]) + 1, len(ids))
    current = state["proposals"][0]["id"] if state["proposals"] else None
    last_answer = session / "answers" / "last.txt"
    state["answer_id"] = str(last_answer.stat().st_mtime_ns) if last_answer.exists() else ""
    state["rule_pending"] = (session / "rule_draft.json").exists()
    state["asking"] = ask_mod.busy()
    state["constraints_version"] = constraints.get("version", 0)
    state["auto_ok"] = bool(state["proposals"]) and flow["mode"] == "auto" and not flow["paused"] and \
        flow_mod.auto_ok(state["proposals"][0], owner_records, classes_now, constraints)
    state["current_key"] = (current + ":" + "+".join(state["proposals"][0]["nets"])) if current else ""
    shown = next((p for p in proposals if p["id"] == current and not p.get("error")), None)
    write_atomic(session / "preview.hud", proposal.preview_text(shown))
    write_atomic(session / "apply.hud", proposal.apply_text(shown, state["proposals"][0]["status"] if shown else ""))
    in_batch = set(state["batch"]["ids"])               # proposals carry the class widths since build_state
    write_atomic(session / "apply_batch.hud", proposal.apply_batch_text(
        {"ids": state["batch"]["ids"], "proposals": [p for p in sorted(proposals, key=lambda q: q["id"]) if p["id"] in in_batch]}))
    write_state(state, session)
    write_hud_views(state, board, parts_yaml, session, constraints)
    return state, seen, messages


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--watch", action="store_true", help="keep running: heartbeat every second, log HUD commands")
    args = ap.parse_args()
    state, seen, messages = run_once(backlog=True)
    p = state["progress"]
    b = state["bridge"]
    print("bridge dump: " + (f"seq {b['seq']}, {b['tracks']} tracks, {b['vias']} vias, {b['ms']} ms" if b else "none yet"))
    print(f"state.json written: {p['routed']}/{p['total']} connections, {len(state['owners'])} nets, "
          f"{state['components']} components, checks: "
          + ", ".join(f"{k} {v}" for k, v in sorted(Counter(c['status'] for c in state['checks']).items())))
    if not args.watch:
        return
    print("watching (Ctrl+C to stop)")
    beat = 0
    last_error = ""
    try:
        while True:
            time.sleep(1)
            beat += 1
            before = len(messages)
            try:
                state, seen, messages = run_once(heartbeat=beat, seen=seen, messages=messages)
            except Exception as exc:                   # one bad tick (a file locked by Altium or an editor) must not
                text = f"{type(exc).__name__}: {exc}"  # end the orchestrator: report it and try again next second
                if text != last_error:
                    print(f"{dt.datetime.now():%H:%M:%S} tick failed, retrying: {text}")
                last_error = text
                continue
            last_error = ""
            for m in messages[before:]:
                print(m)
    except KeyboardInterrupt:
        print("stopped")


if __name__ == "__main__":
    main()
