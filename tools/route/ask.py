"""Build step 6 of design/ROUTING_HITL.md: Ask and Add rule, answered by Claude.

Ask:      the HUD sends {"cmd":"ask","text":..., "parts":[selection]}. Claude gets the question with the routing
          rules, the research notes, the current proposal and its review, the parts and datasheet notes in play,
          and recent log lines. The answer goes to the HUD (answer_text) and to route_session/answers/A-nnn.txt.
Add rule: {"cmd":"rule","text":"keep ADC traces 3 mm from L1"}. Claude turns the sentence into a small list of
          checked operations with a new requirement ID (REQ-RT-nnn). Nothing changes until the engineer presses
          Approve: then it is appended to design/routing_requirements.yaml (in git, reviewable), the constraints
          version goes up, and every open proposal is reviewed again against the new rules on the next tick.
          Discard drops the draft.

Only these operations exist, so a rule can never do more than the engineer can read on the card:
  class_set         {class, key, value}  key one of CLASS_KEYS (numbers)
  class_avoid_zone  {class, zone}
  zone_add          {zone, rect_mils [x1, y1, x2, y2], rule}
  net_to_class      {net, class}
  note              {text}               recorded only (a rule the checks cannot test yet)

The calls run on a background thread, so the HUD and the 1 s loop keep going. Model: Claude Opus 5.5 with the
server-side refusal fallback. Credentials: ANTHROPIC_API_KEY, else ~/.squid/anthropic_key.txt (KEY_FILE), else a profile from `ant auth login`.
"""
from __future__ import annotations

import copy
import datetime as dt
import json
import re
import threading
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
REQUIREMENTS = ROOT / "design" / "routing_requirements.yaml"
RESEARCH = ROOT / "design" / "ROUTING_RESEARCH.md"
MODEL = "claude-opus-5-5"
CLASS_KEYS = ("width", "width_min_at_pins", "max_length_mm", "max_vias", "gap", "max_uncoupled_mm")
OPS = ("class_set", "class_avoid_zone", "zone_add", "net_to_class", "note")

SYSTEM = """You are the routing copilot for a 4-layer PCB (61 x 110 mm, Top / GND plane / GND plane / Bottom), \
working beside the engineer who owns every decision. You answer questions about routing this board.
- Base every answer on the material given: the routing rules (routing_constraints.yaml plus approved \
requirements), the research notes (ROUTING_RESEARCH.md, cite as "RES 4.2" etc.), the current proposal and its \
review, the parts and datasheet notes, and the log. Name the rule or section you used.
- When the material does not settle a question, say so plainly and say what would settle it (a measurement, a \
datasheet section, a test). Do not invent part data, page numbers or rules.
- Keep answers short: the answer first, then at most a few lines of reasoning. Plain text, no Markdown tables.
- You cannot change the board. Suggest what the engineer could do in the HUD (Lock, Release, Reject, Route board, \
Add rule) when it helps.
Units: board coordinates are mils in the dump frame; widths and clearances are millimetres in the rules."""

RULE_SYSTEM = """You turn an engineer's routing requirement, written in plain words, into operations on the \
board's routing rules. Use only the operations in the schema and only class, zone and net names that exist in the \
rules given. Choose the smallest set of operations that captures the requirement. When part of it cannot be \
expressed with these operations, add a "note" operation saying what is not checked automatically. If the \
sentence is not a routing requirement, return no operations and explain in "summary"."""

RULE_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "operations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "op": {"type": "string", "enum": list(OPS)},
                    "class": {"type": "string"},
                    "key": {"type": "string"},
                    "value": {"type": "number"},
                    "zone": {"type": "string"},
                    "rect_mils": {"type": "array", "items": {"type": "number"}},
                    "rule": {"type": "string"},
                    "net": {"type": "string"},
                    "text": {"type": "string"},
                },
                "required": ["op"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["summary", "operations"],
    "additionalProperties": False,
}


# ---------------------------------------------------------------- requirements overlay (design/routing_requirements.yaml)
def load_requirements(path: Path | None = None) -> dict:
    path = path or REQUIREMENTS
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except OSError:
        data = {}
    data.setdefault("version", 0)
    data.setdefault("requirements", [])
    return data


def save_requirements(data: dict, path: Path | None = None) -> None:
    path = path or REQUIREMENTS
    head = ("# Routing requirements added through the copilot's Add rule (design/ROUTING_HITL.md section 24).\n"
            "# Each one was drafted by Claude from the engineer's sentence and approved by the engineer.\n"
            "# They are applied on top of routing_constraints.yaml. Edit or delete by hand if needed.\n")
    path.write_text(head + yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")


def validate_ops(ops: list[dict], constraints: dict, board_nets) -> list[str]:
    """Problems with a list of operations; [] when every one can be applied."""
    classes = constraints.get("net_classes") or {}
    zones = set(constraints.get("zones") or {}) | {o.get("zone") for o in ops if o.get("op") == "zone_add"}
    problems = []
    for i, o in enumerate(ops, start=1):
        op = o.get("op")
        if op not in OPS:
            problems.append(f"op {i}: unknown operation {op!r}")
        elif op == "class_set":
            if o.get("class") not in classes:
                problems.append(f"op {i}: no net class {o.get('class')!r}")
            if o.get("key") not in CLASS_KEYS:
                problems.append(f"op {i}: key {o.get('key')!r} cannot be set (allowed: {', '.join(CLASS_KEYS)})")
            if not isinstance(o.get("value"), (int, float)) or o["value"] < 0:
                problems.append(f"op {i}: value must be a number >= 0")
        elif op == "class_avoid_zone":
            if o.get("class") not in classes:
                problems.append(f"op {i}: no net class {o.get('class')!r}")
            if o.get("zone") not in zones:
                problems.append(f"op {i}: no zone {o.get('zone')!r}")
        elif op == "zone_add":
            r = o.get("rect_mils")
            if not o.get("zone") or not re.fullmatch(r"[a-z0-9_]+", str(o["zone"])):
                problems.append(f"op {i}: zone name must be lower_case_with_underscores")
            if not (isinstance(r, list) and len(r) == 4 and r[0] < r[2] and r[1] < r[3]):
                problems.append(f"op {i}: rect_mils must be [x1, y1, x2, y2] with x1 < x2 and y1 < y2")
        elif op == "net_to_class":
            if o.get("net") not in board_nets:
                problems.append(f"op {i}: no net {o.get('net')!r} on the board")
            if o.get("class") not in classes:
                problems.append(f"op {i}: no net class {o.get('class')!r}")
        elif op == "note" and not o.get("text"):
            problems.append(f"op {i}: a note needs text")
    return problems


def apply_ops(constraints: dict, ops: list[dict]) -> dict:
    """A copy of the constraints with the operations applied (ops already validated)."""
    c = copy.deepcopy(constraints)
    classes = c.setdefault("net_classes", {})
    zones = c.setdefault("zones", {})
    for o in ops:
        op = o["op"]
        if op == "class_set":
            classes[o["class"]][o["key"]] = o["value"]
        elif op == "class_avoid_zone":
            avoid = classes[o["class"]].setdefault("avoid_zones", [])
            if o["zone"] not in avoid:
                avoid.append(o["zone"])
        elif op == "zone_add":
            zones[o["zone"]] = {"rect_mils": [float(v) for v in o["rect_mils"]], "rule": o.get("rule", "")}
        elif op == "net_to_class":
            for cls in classes.values():
                if isinstance(cls.get("nets"), list) and o["net"] in cls["nets"]:
                    cls["nets"].remove(o["net"])
            target = classes[o["class"]]
            if isinstance(target.get("nets"), list):
                target["nets"].append(o["net"])
        elif op == "note":
            c.setdefault("global_rules", []).append(o["text"])
    return c


def merged_constraints(constraints: dict, requirements: dict | None = None) -> dict:
    """routing_constraints.yaml with every approved requirement applied in order; adds 'version'."""
    req = requirements if requirements is not None else load_requirements()
    c = constraints
    for r in req.get("requirements") or []:
        if r.get("approved"):
            c = apply_ops(c, r.get("operations") or [])
    c = dict(c)
    c["version"] = req.get("version", 0)
    return c


def next_req_id(requirements: dict) -> str:
    nums = [int(m.group(1)) for r in requirements.get("requirements") or []
            if (m := re.fullmatch(r"REQ-RT-(\d+)", str(r.get("id", ""))))]
    return f"REQ-RT-{max(nums, default=0) + 1:03d}"


def describe_ops(ops: list[dict]) -> str:
    out = []
    for o in ops:
        if o["op"] == "class_set":
            out.append(f"{o['class']}.{o['key']} = {o['value']:g}")
        elif o["op"] == "class_avoid_zone":
            out.append(f"{o['class']} avoids {o['zone']}")
        elif o["op"] == "zone_add":
            out.append(f"new zone {o['zone']} {[round(v) for v in o['rect_mils']]}")
        elif o["op"] == "net_to_class":
            out.append(f"{o['net']} -> {o['class']}")
        elif o["op"] == "note":
            out.append(f"note: {o['text']}")
    return "; ".join(out)


# ---------------------------------------------------------------- context for Claude
def build_context(session: Path, state: dict | None, constraints: dict, parts_yaml: dict, parts: list[str],
                  log_lines: int = 30) -> list[dict]:
    """Content blocks for the user turn. Stable material first (cached), then the volatile board state."""
    stable = ("ROUTING RULES (routing_constraints.yaml with approved requirements applied):\n"
              + yaml.safe_dump(constraints, sort_keys=False, allow_unicode=True)
              + "\n\nRESEARCH NOTES (design/ROUTING_RESEARCH.md):\n"
              + (RESEARCH.read_text(encoding="utf-8") if RESEARCH.exists() else "(missing)"))
    import copilot as cp
    import proposal as pr
    index = cp.parts_by_designator(parts_yaml)
    st = state or {}
    props = st.get("proposals") or []
    current = props[0] if props else None
    nets = set(current["nets"]) if current else set()
    p = st.get("progress") or {}
    lines = [f"Board: {p.get('routed', '?')} of {p.get('total', '?')} connections routed; mode {st.get('mode', '?')}"
             f"{' (paused)' if st.get('paused') else ''}; owners {st.get('owner_counts', {})}."]
    if current:
        lines.append("Current proposal: " + pr.card_text(current))
        lines.append("Its checks: " + "; ".join(f"{c['id']} {c['status']}: {c['text']}" for c in current.get("checks") or []))
        full = next((q for q in pr.load_proposals(session) if q["id"] == current["id"]), None)
        if full:
            lines.append("Its geometry (mils, board frame): " + json.dumps({"tracks": full["tracks"][:120], "vias": full["vias"][:40]}))
    else:
        lines.append("No proposal is pending.")
    owners = st.get("owners") or {}
    for net in sorted(nets):
        lines.append(f"Net {net}: class {st.get('net_class', {}).get(net, '?')}, owner {owners.get(net, '?')}")
    shown = []
    for des in parts[:4]:
        e = cp.lookup_part(des, index)
        shown.append(f"{des}: {e['part']} ({e['use']}); datasheet {e['datasheet'] or 'none'}; layout section "
                     f"{index.get(des, {}).get('layout_section', '?')}; notes: {' / '.join(e['notes']) or 'none'}")
    if shown:
        lines.append("Selected parts:\n" + "\n".join(shown))
    log = session / "log.jsonl"
    if log.exists():
        tail = log.read_text(encoding="utf-8", errors="replace").splitlines()[-log_lines:]
        lines.append("Recent log:\n" + "\n".join(tail))
    lines.append("Recent HUD messages: " + " | ".join(st.get("messages") or []))
    return [{"type": "text", "text": stable, "cache_control": {"type": "ephemeral"}},
            {"type": "text", "text": "\n".join(lines)}]


# ---------------------------------------------------------------- calls (background thread)
KEY_FILE = Path.home() / ".squid" / "anthropic_key.txt"   # outside the repo; never committed


def key_from_file(path: Path | None = None) -> str | None:
    """The API key from KEY_FILE, for a copilot started by the HUD (it inherits Altium's environment, which
    has no ANTHROPIC_API_KEY). ANTHROPIC_API_KEY in the environment wins; None means let the SDK decide."""
    import os
    if os.environ.get("ANTHROPIC_API_KEY"):
        return None
    path = path or KEY_FILE
    try:
        key = path.read_text(encoding="utf-8-sig").strip()
    except OSError:
        return None
    return key or None


def _client():
    import anthropic
    key = key_from_file()
    return anthropic.Anthropic(api_key=key) if key else anthropic.Anthropic()


def _text(response) -> str:
    if response.stop_reason == "refusal":
        cat = getattr(getattr(response, "stop_details", None), "category", None)
        return f"(Claude declined this question{f': {cat}' if cat else ''}. Rephrase it, or ask about the board.)"
    text = "".join(b.text for b in response.content if b.type == "text").strip()
    if response.stop_reason == "max_tokens":
        text += " [answer cut off]"
    return text or "(empty answer)"


def call_claude(system: str, content: list[dict], question: str, schema: dict | None = None, client=None):
    client = client or _client()
    kwargs = {}
    if schema:
        kwargs["output_config"] = {"format": {"type": "json_schema", "schema": schema}}
    return client.beta.messages.create(
        model=MODEL, max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        system=system,
        messages=[{"role": "user", "content": content + [{"type": "text", "text": question}]}],
        **kwargs)


_jobs: dict = {"thread": None, "result": None, "kind": None, "started": 0.0}


def busy() -> bool:
    t = _jobs["thread"]
    return t is not None and t.is_alive()


def start(kind: str, text: str, session: Path, context: list[dict], constraints: dict, board_nets,
          client=None, run_async: bool = True) -> str:
    """Start an 'ask' or a 'rule' call. Returns the HUD message."""
    if not text.strip():
        return f"{kind}: type something first"
    if busy():
        return f"still answering the last {_jobs['kind']} - wait a moment"

    def work():
        try:
            if kind == "ask":
                resp = call_claude(SYSTEM, context, "QUESTION: " + text, client=client)
                _jobs["result"] = {"kind": "ask", "question": text, "answer": _text(resp)}
            else:
                resp = call_claude(RULE_SYSTEM, context, "REQUIREMENT: " + text, schema=RULE_SCHEMA, client=client)
                if resp.stop_reason == "refusal":
                    _jobs["result"] = {"kind": "rule", "text": text, "error": _text(resp)}
                    return
                data = json.loads(next(b.text for b in resp.content if b.type == "text"))
                ops = data.get("operations") or []
                _jobs["result"] = {"kind": "rule", "text": text, "summary": data.get("summary", ""), "operations": ops,
                                   "problems": validate_ops(ops, constraints, board_nets)}
        except Exception as exc:                                 # noqa: BLE001 - reported to the HUD, never raised
            name = type(exc).__name__
            hint = (f" - put the key in {KEY_FILE}, or set ANTHROPIC_API_KEY, or run `ant auth login` on this PC"
                    if "auth" in name.lower() or "api_key" in str(exc).lower() else "")
            _jobs["result"] = {"kind": kind, "error": f"{name}: {str(exc)[:200]}{hint}"}

    _jobs.update(result=None, kind=kind, started=dt.datetime.now().timestamp())
    if run_async:
        _jobs["thread"] = threading.Thread(target=work, daemon=True)
        _jobs["thread"].start()
    else:
        work()
    return "asking Claude..." if kind == "ask" else "Claude is drafting the rule..."


def poll(session: Path) -> list[str]:
    """When a call has finished: store its result and return HUD messages."""
    if busy() or _jobs["result"] is None:
        return []
    r, _jobs["result"] = _jobs["result"], None
    stamp = dt.datetime.now().isoformat(timespec="seconds")
    folder = session / "answers"
    folder.mkdir(parents=True, exist_ok=True)
    if r.get("error"):
        (folder / "last.txt").write_text(r["error"] + "\n", encoding="utf-8")
        return [f"{stamp[11:]} {r['kind']} failed: {r['error']}"]
    if r["kind"] == "ask":
        n = len(list(folder.glob("A-*.txt"))) + 1
        body = f"Q: {r['question']}\n\n{r['answer']}\n"
        (folder / f"A-{n:03d}.txt").write_text(body, encoding="utf-8")
        (folder / "last.txt").write_text(body, encoding="utf-8")
        return [f"{stamp[11:]} answer A-{n:03d} ready (shown under Notes)"]
    draft = {"text": r["text"], "summary": r["summary"], "operations": r["operations"], "problems": r["problems"],
             "drafted": stamp}
    (session / "rule_draft.json").write_text(json.dumps(draft, indent=1) + "\n", encoding="utf-8")
    body = (f"RULE DRAFT for: {r['text']}\n{r['summary']}\nOperations: {describe_ops(r['operations']) or 'none'}\n"
            + (("CANNOT APPROVE: " + "; ".join(r["problems"])) if r["problems"] else "Approve or Discard in the HUD."))
    (folder / "last.txt").write_text(body + "\n", encoding="utf-8")
    return [f"{stamp[11:]} rule draft ready" + (" - has problems, see Notes" if r["problems"] else ": Approve or Discard")]


def decide_rule(approve: bool, session: Path, requirements_path: Path | None = None) -> str:
    path = session / "rule_draft.json"
    try:
        draft = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "no rule draft to " + ("approve" if approve else "discard")
    if not approve:
        path.unlink()
        return "rule draft discarded"
    if draft.get("problems"):
        return "rule draft has problems and cannot be approved: " + "; ".join(draft["problems"])[:160]
    if not draft.get("operations"):
        return "rule draft has no operations: nothing to approve"
    req = load_requirements(requirements_path)
    rid = next_req_id(req)
    req["requirements"].append({"id": rid, "text": draft["text"], "summary": draft["summary"], "approved": True,
                                "approved_at": dt.datetime.now().isoformat(timespec="seconds"),
                                "operations": draft["operations"]})
    req["version"] = int(req.get("version", 0)) + 1
    save_requirements(req, requirements_path)
    path.unlink()
    return f"{rid} approved (rules version {req['version']}): {describe_ops(draft['operations'])} - open proposals re-checked"


def answer_text(session: Path, limit: int = 900) -> str:
    try:
        return (session / "answers" / "last.txt").read_text(encoding="utf-8")[:limit]
    except OSError:
        return ""
