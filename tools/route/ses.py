"""Freerouting result (.ses, Specctra session) -> copilot proposals (design/ROUTING_HITL.md section 16).

Freerouting routes a Specctra .dsn exported from Altium (File > Export > Specctra Design) and writes a .ses file.
This module reads the routed nets out of the .ses and writes them as route_session/proposals/P-nnn.json, the same
format tools/route/proposal.py documents. Nothing here touches the board: a proposal becomes copper only through
the HUD's Accept button, after the copilot's own checks.

Coordinates: the .ses repeats the .dsn resolution, e.g. (resolution mil 10000) = 10000 units per mil, absolute
Altium coordinates. Proposals use mils relative to the board origin (proposal.ORIGIN_MILS).

    python tools/route/ses.py list  [file.ses]            one line per routed net: length, vias, layers
    python tools/route/ses.py take  NET [NET ...]         write one proposal per net (replaces pending proposals)
    python tools/route/ses.py run   [passes]              run Freerouting on route_session/DebugBoard.dsn (auto classes)
    python tools/route/ses.py suggest [passes]            also route the hand-routed classes, as suggestions only

The Freerouting CLI is not part of the repository. `run` looks for it in the folder named by the environment
variable FREEROUTING_CLI, else in ../route_tools/freerouting-cli-*/freerouting-cli.exe beside the repository.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge  # noqa: E402
import copilot as cp  # noqa: E402
import proposal  # noqa: E402
import yaml  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SESSION = ROOT / "route_session"
DSN = SESSION / "DebugBoard.dsn"
SES = SESSION / "fr" / "out.ses"
SUGGEST = SESSION / "fr" / "suggest.ses"        # every net except GND routed: suggestions for the hand-routed classes
LAYERS = {"TopLayer": "Top Layer", "BottomLayer": "Bottom Layer"}      # Altium's DSN names -> dump names
VIA_HOLE_MILS = 9.84            # hole of the board's own via style (0.25 mm); the .ses gives only the pad diameter
UNIT_SCALE = {"mil": 1.0, "inch": 1000.0, "mm": 1 / 0.0254, "um": 1 / 25.4}


# ---------------------------------------------------------------- s-expressions
def parse_sexpr(text: str) -> list:
    """Nested lists of strings. Double-quoted atoms keep their spaces; no escapes are needed for Specctra files."""
    out: list = []
    stack = [out]
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch == "(":
            new: list = []
            stack[-1].append(new)
            stack.append(new)
            i += 1
        elif ch == ")":
            if len(stack) == 1:
                raise ValueError("unbalanced ')' in the session file")
            stack.pop()
            i += 1
        elif ch == '"':
            j = text.index('"', i + 1)
            stack[-1].append(text[i + 1:j])
            i = j + 1
        elif ch.isspace():
            i += 1
        else:
            j = i
            while j < n and not text[j].isspace() and text[j] not in "()":
                j += 1
            stack[-1].append(text[i:j])
            i = j
    if len(stack) != 1:
        raise ValueError("unbalanced '(' in the session file")
    return out


def _find(node: list, name: str) -> list | None:
    """First child list that starts with `name`, searched depth-first."""
    for child in node:
        if isinstance(child, list) and child:
            if child[0] == name:
                return child
            hit = _find(child, name)
            if hit is not None:
                return hit
    return None


def _children(node: list, name: str) -> list[list]:
    return [c for c in node if isinstance(c, list) and c and c[0] == name]


# ---------------------------------------------------------------- reading a session
def read_session(text: str, origin: tuple[float, float] = proposal.ORIGIN_MILS) -> dict[str, dict]:
    """{net: {'tracks': [...], 'vias': [...]}} in proposal units (mils, board frame). Layers other than Top and
    Bottom are kept under their Specctra name so the review rejects them instead of hiding them."""
    tree = parse_sexpr(text)
    routes = _find(tree, "routes")
    if routes is None:
        raise ValueError("no (routes ...) block: this is not a routed session file")
    res = _find(routes, "resolution") or _find(tree, "resolution")
    if res is None or res[1] not in UNIT_SCALE:
        raise ValueError(f"unknown resolution in the session file: {res}")
    per_mil = float(res[2]) / UNIT_SCALE[res[1]]

    def xy(a: str, b: str) -> tuple[float, float]:
        return round(float(a) / per_mil - origin[0], 2), round(float(b) / per_mil - origin[1], 2)

    via_dia: dict[str, float] = {}
    for ps in _children(_find(routes, "library_out") or [], "padstack"):
        circle = _find(ps, "circle")
        if circle is not None:
            via_dia[ps[1]] = round(float(circle[2]) / per_mil, 2)

    nets: dict[str, dict] = {}
    for net in _children(_find(routes, "network_out") or [], "net"):
        name = net[1]
        tracks, vias = [], []
        for wire in _children(net, "wire"):
            path = _find(wire, "path")
            if path is None:
                continue
            layer = LAYERS.get(path[1], path[1])
            width = round(float(path[2]) / per_mil, 2)
            pts = [xy(path[k], path[k + 1]) for k in range(3, len(path) - 1, 2)]
            for a, b in zip(pts, pts[1:]):
                if a != b:
                    tracks.append({"n": name, "l": layer, "x1": a[0], "y1": a[1], "x2": b[0], "y2": b[1], "w": width})
        for via in _children(net, "via"):
            x, y = xy(via[2], via[3])
            vias.append({"n": name, "x": x, "y": y, "d": via_dia.get(via[1], 23.62), "h": VIA_HOLE_MILS})
        if tracks or vias:
            nets[name] = {"tracks": tracks, "vias": vias}
    return nets


def net_summary(route: dict) -> dict:
    length = sum(math.hypot(t["x2"] - t["x1"], t["y2"] - t["y1"]) for t in route["tracks"]) * 0.0254
    return {"length_mm": round(length, 1), "tracks": len(route["tracks"]), "vias": len(route["vias"]),
            "layers": sorted({t["l"] for t in route["tracks"]})}


def to_proposal(pid: str, net: str, route: dict, source: str = "freerouting") -> dict:
    return {"id": pid, "source": source, "note": f"{net} as routed by Freerouting; checked by the copilot before Accept",
            "tracks": route["tracks"], "vias": route["vias"]}


def pairs_of(constraints: dict) -> dict[str, str]:
    """net -> its differential-pair partner, from every class with a diff_pair."""
    out = {}
    for cls in (constraints.get("net_classes") or {}).values():
        pair = cls.get("diff_pair")
        if pair and len(pair) == 2:
            out[pair[0]], out[pair[1]] = pair[1], pair[0]
    return out


def write_proposals(nets: dict[str, dict], names: list[str], session: Path = SESSION,
                    pairs: dict[str, str] | None = None, sources: dict[str, str] | None = None) -> list[str]:
    """One proposal file per named net, replacing the pending ones (accepted/ and rejected/ are left alone).
    A net of a differential pair brings its partner into the SAME proposal: the pair is judged and accepted as one."""
    pairs = pairs or {}
    done, groups = set(), []
    for name in names:
        if name in done:
            continue
        group = [name] + ([pairs[name]] if pairs.get(name) in nets else [])
        done.update(group)
        groups.append(group)
    missing = [n for n in names if n not in nets]
    if missing:
        raise KeyError("not routed in the session file: " + ", ".join(missing))
    folder = session / "proposals"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.json"):
        old.unlink()
    written = []
    for k, group in enumerate(groups, start=1):
        pid = f"P-{k:03d}"
        route = {"tracks": [o for n in group for o in nets[n]["tracks"]], "vias": [o for n in group for o in nets[n]["vias"]]}
        (folder / f"{pid}.json").write_text(json.dumps(to_proposal(pid, " + ".join(group), route, (sources or {}).get(group[0], "freerouting")), indent=1) + "\n", encoding="utf-8")
        written.append(pid)
    return written


# ---------------------------------------------------------------- the rules Freerouting gets
def dsn_nets(text: str) -> list[str]:
    """Net names of the (network ...) section of an Altium-exported .dsn, in file order."""
    start = text.index("(network")
    end = text.index("(wiring", start) if "(wiring" in text[start:] else len(text)
    names = []
    for line in text[start:end].splitlines():
        s = line.strip()
        if s.startswith("(net "):
            names.append(s[5:].strip().strip('"'))
    return names


def patch_dsn(text: str, constraints: dict) -> tuple[str, dict]:
    """The exported .dsn has one width and one clearance for every net. This writes the researched rules into it:
    the board-wide clearance becomes fab.clearance_preferred, and every net class of routing_constraints.yaml
    becomes a Specctra (class NAME nets... (rule (width W))) so Freerouting draws each net at its class width
    and can be told to leave whole classes alone (freerouting.ignore_net_classes).
    Returns (new text, {class: {'nets': n, 'width_mm': w}}). Units follow the file: mils."""
    if "(class " in text:
        raise ValueError("the .dsn already has net classes: export it again from Altium before patching")
    nets = dsn_nets(text)
    classes = cp.net_classes(constraints, nets)
    clearance = float((constraints.get("fab") or {}).get("clearance_preferred") or 0.15) / bridge.MIL
    head, sep, tail = text.partition("(clearance ")
    if not sep:
        raise ValueError("no (clearance ...) rule in the .dsn")
    old, _, rest = tail.partition(")")
    text = f"{head}(clearance {clearance:.4f}){rest}"
    blocks, summary = [], {}
    for cls in (constraints.get("net_classes") or {}):
        members = [n for n in nets if classes[n] == cls]
        if not members:
            continue
        full, _ = proposal.class_width_mm(constraints, cls)
        lines = ["        (class " + cls]
        lines += ["                " + " ".join(members[i:i + 8]) for i in range(0, len(members), 8)]
        if full:
            lines.append(f"            (rule (width {full / bridge.MIL:.4f}))")
        lines.append("        )")
        blocks.append("\n".join(lines) + "\n")
        summary[cls] = {"nets": len(members), "width_mm": full}
    cut = text.index("    (wiring") if "    (wiring" in text else text.rindex(")")
    close = text.rindex(")", 0, cut)                      # the ')' that ends (network ...)
    text = text[:close].rstrip(" ") + "".join(blocks) + "    " + text[close:]
    summary["_clearance_mil"] = {"old": old.strip(), "new": round(clearance, 4)}
    keep = []                                              # zones the router must stay out of, on both signal layers
    ox, oy = proposal.ORIGIN_MILS
    for name in (constraints.get("freerouting") or {}).get("keepout_zones") or []:
        rect = ((constraints.get("zones") or {}).get(name) or {}).get("rect_mils")
        if rect:
            for layer in LAYERS:
                keep.append(f"        (keepout {name}_{layer} (rect {layer} {rect[0] + ox:.4f} {rect[1] + oy:.4f} "
                            f"{rect[2] + ox:.4f} {rect[3] + oy:.4f}))")
    if keep:
        at = text.index("        (via")                   # inside (structure ...), before the via list
        text = text[:at] + chr(10).join(keep) + chr(10) + text[at:]
    summary["_keepouts"] = len(keep)
    # No vias on SMD pads (Bjorn, Nov 30: "prefer not on pads but very close"). Freerouting reads
    # (control (via_at_smd on|off)) inside (structure ...) (io/specctra/parser/Structure.java, readControlScope).
    via_at_smd = "on" if (constraints.get("freerouting") or {}).get("via_at_smd") else "off"
    if "(via_at_smd " in text:
        head, sep, rest = text.partition("(via_at_smd ")
        text = head + sep + via_at_smd + rest[rest.index(")"):]
    else:
        at = text.find("        (via")
        line = f"        (control (via_at_smd {via_at_smd}))" + chr(10)
        if at < 0:                                         # no via list: put it straight after "(structure"
            at = text.index("(structure") + len("(structure")
            line = chr(10) + line.rstrip(chr(10)) + " "
        text = text[:at] + line + text[at:]
    summary["_via_at_smd"] = via_at_smd
    # Found Nov 30: with only the control scope off, Freerouting still put a via on SMD pad SW1-3. In Freerouting the
    # permission belongs to each via type (viaInfo.attachSmdAllowed, from the padstack's (attach on|off)); the
    # control scope only sets the default. So every via padstack named in (structure (via ...)) gets (attach off) too.
    text, n = _set_via_attach(text, via_at_smd)
    summary["_via_padstacks"] = n
    return text, summary


def _block_end(text: str, start: int) -> int:
    """Index of the ')' that closes the '(' at text[start]."""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return i
    raise ValueError("unbalanced parentheses in the .dsn")


def _set_via_attach(text: str, value: str) -> tuple[str, int]:
    """(attach value) in every via padstack listed in (structure (via ...)). Returns (text, padstacks changed)."""
    import re
    m = re.search(r"\(via\s+([^()]+)\)", text)
    if not m:
        return text, 0
    names = [t.strip('"') for t in re.findall(r'"[^"]*"|\S+', m.group(1))]
    changed = 0
    for name in names:
        for pat in (f'(padstack "{name}"', f"(padstack {name} ", f"(padstack {name}\n"):
            at = text.find(pat)
            if at >= 0:
                break
        if at < 0:
            continue
        end = _block_end(text, at)
        body = text[at:end]
        if "(attach " in body:
            body = re.sub(r"\(attach\s+\w+\)", f"(attach {value})", body)
        else:
            body = body + f" (attach {value})"
        text = text[:at] + body + text[end:]
        changed += 1
    return text, changed


# ---------------------------------------------------------------- running Freerouting
def find_cli() -> Path | None:
    env = os.environ.get("FREEROUTING_CLI")
    folders = [Path(env)] if env else sorted((ROOT.parent / "route_tools").glob("freerouting-cli-*"), reverse=True)
    for folder in folders:
        for name in ("freerouting-cli.exe", "freerouting-cli"):
            if (folder / name).exists():
                return folder / name
    return None


def copper_file(ses_path: Path) -> Path:
    """The free copper a .ses result was routed around (written by run_freerouting next to it)."""
    return ses_path.with_name(ses_path.stem + ".copper.json")


def run_freerouting(dsn: Path = DSN, ses: Path = SES, passes: int = 20, constraints_path: Path = cp.CONSTRAINTS,
                    suggest: bool = False) -> dict:
    """Patch the exported .dsn with the class rules, run Freerouting on the patched copy, return what was done.
    Classes in freerouting.ignore_net_classes (hand-routed nets, GND) are not routed at all.
    suggest=True: only GND is left alone and the keep-out zones are dropped, so the hand-routed classes get a
    suggested route too (written to suggest.ses). Those proposals are marked as suggestions in the HUD."""
    cli = find_cli()
    if cli is None:
        raise FileNotFoundError("Freerouting CLI not found (set FREEROUTING_CLI or unpack it into ../route_tools/)")
    if not dsn.exists():
        raise FileNotFoundError(f"{dsn} not found: in Altium use File > Export > Specctra Design")
    constraints = yaml.safe_load(constraints_path.read_text(encoding="utf-8")) or {}
    if suggest:
        ses = SUGGEST if ses == SES else ses
        constraints = dict(constraints, freerouting=dict(constraints.get("freerouting") or {}, keepout_zones=[],
                                                         ignore_net_classes=["GND"]))
    patched, summary = patch_dsn(dsn.read_text(encoding="utf-8", errors="replace"), constraints)
    ses.parent.mkdir(parents=True, exist_ok=True)
    work = ses.parent / ("in_suggest.dsn" if suggest else "in.dsn")
    work.write_text(patched, encoding="utf-8")
    ignore = ",".join((constraints.get("freerouting") or {}).get("ignore_net_classes") or ["GND"])
    # The board's free copper as the copilot last saw it: what this result was routed around. propose.py compares
    # it with the copper at Propose time to mark a result STALE (content, not file times: an undo rewrites files).
    snap = bridge.load_snapshot(ses.parent.parent)
    copper_now = json.dumps({"copper": snap if snap is not None else {}})
    # Freerouting writes to a side file that replaces the old result only when the run succeeded, so the previous
    # result stays usable (and Propose keeps working) while a run is going on, or after a failed run.
    part = ses.with_name(ses.stem + "_new" + ses.suffix)
    cmd = [str(cli), "-de", str(work), "-do", str(part), f"--router.autorouter.max_passes={passes}",
           f"--router.autorouter.ignore_net_classes={ignore}"]
    # Found Nov 29 (Altium run, HITL 22c): even with (via_at_smd off) and (attach off) Freerouting 2.6.0 logged "The
    # board's own vias decide: router.autorouter.via_in_pad = true" (the fixed thermal vias in the TPS2121 pads) and
    # put a via on SMD pad SW1-3. Setting the options explicitly stops it deciding from the board. Tried on this board
    # (optimizer off): via_in_pad=false alone 10 new vias in SMD pads; + via_touching_pad=false 1 (CAN_RST at the end
    # of U6-17); + fanout.strategy=direct_first 0, and 42 vias instead of 68, still 48 nets routed.
    if summary.get("_via_at_smd") == "on":
        cmd += ["--router.autorouter.via_in_pad=true"]
    else:
        cmd += ["--router.autorouter.via_in_pad=false", "--router.autorouter.via_touching_pad=false",
                "--router.fanout.strategy=direct_first"]
    with open(ses.with_suffix(".log"), "w", encoding="utf-8") as log:
        code = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=ses.parent).returncode
    if code == 0 and part.exists():
        os.replace(part, ses)
        cp.write_atomic(copper_file(ses), copper_now + "\n")
    return {"exit_code": code, "ignored": ignore, "classes": summary, "log": str(ses.with_suffix(".log"))}


# ---------------------------------------------------------------- command line
def main(argv: list[str]) -> None:
    cmd = argv[1] if len(argv) > 1 else "list"
    if cmd in ("run", "suggest"):
        r = run_freerouting(passes=int(argv[2]) if len(argv) > 2 else 20, suggest=(cmd == "suggest"))
        for cls, s in r["classes"].items():
            if not cls.startswith("_"):
                print(f"  class {cls:13s} {s['nets']:3d} nets  {s['width_mm']:.2f} mm" + ("   (left alone)" if cls in r["ignored"].split(",") else ""))
        print(f"clearance {r['classes']['_clearance_mil']}; Freerouting exit code {r['exit_code']}; log: {r['log']}")
        return
    if cmd == "list":
        path = Path(argv[2]) if len(argv) > 2 else SES
        nets = read_session(path.read_text(encoding="utf-8", errors="replace"))
        for name in sorted(nets):
            s = net_summary(nets[name])
            print(f"{name:16s} {s['length_mm']:7.1f} mm  {s['tracks']:3d} tracks  {s['vias']:2d} vias  {'+'.join(x.split()[0] for x in s['layers'])}")
        print(f"{len(nets)} routed nets")
        return
    if cmd == "take":
        nets = read_session(SES.read_text(encoding="utf-8", errors="replace")) if SES.exists() else {}
        if SUGGEST.exists():                               # hand-routed classes: only the suggestion run has them
            extra = read_session(SUGGEST.read_text(encoding="utf-8", errors="replace"))
            nets.update({n: r for n, r in extra.items() if n not in nets or not nets[n]["tracks"]})
        constraints = yaml.safe_load(cp.CONSTRAINTS.read_text(encoding="utf-8")) or {}
        ids = write_proposals(nets, argv[2:], pairs=pairs_of(constraints))
        print("wrote " + ", ".join(ids) + " for " + ", ".join(argv[2:]))
        return
    print(__doc__)


if __name__ == "__main__":
    main(sys.argv)
