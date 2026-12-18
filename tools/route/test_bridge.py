"""Unit tests for tools/route/bridge.py and the hand-edit path in copilot.py (no Altium needed)."""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge  # noqa: E402
import copilot as cp  # noqa: E402

NOW = dt.datetime(2026, 11, 29, 12, 0, 0)


# Dec 18: the estimate from pcb_dump.txt is 368 since the TPS2121 stub vias left the dump (Altium itself counts 369).
TOTAL = sum(cp.connections_per_net(cp.parse_dump(cp.DUMP)["pads"]).values())


def dump_from_pcb_dump(path: Path = cp.DUMP, **extra) -> dict:
    """What BridgeDump would write for the unrouted board, built from the committed pcb_dump.txt."""
    comps, pads, vias = {}, [], []
    for line in path.read_text(encoding="latin-1").splitlines():
        f = line.split("|")
        if f[0] == "C":
            comps[f[1]] = {"d": f[1], "l": f[3], "fp": f[2], "cm": ""}
        elif f[0] == "B":
            comps[f[1]]["cm"] = f[4]
        elif f[0] == "P" and f[2] == "via":
            x1, y1, x2, y2 = (float(v) for v in f[7:11])
            vias.append({"n": f[11], "x": (x1 + x2) / 2, "y": (y1 + y2) / 2, "d": x2 - x1, "h": float(f[6]), "c": 1})
        elif f[0] == "P":
            x1, y1, x2, y2 = (float(v) for v in f[7:11])
            pads.append({"d": f[1], "p": f[2], "l": f[3], "x1": x1, "y1": y1, "x2": x2, "y2": y2, "n": f[11]})
    dump = {"schema": 1, "seq": 1, "time": "t", "board": r"C:\x\hardware\DebugBoard.PcbDoc",
            "components": list(comps.values()), "pads": pads, "tracks": [], "arcs": [], "vias": vias, "areas": [],
            "errors": "", "ms": 50, "connections": [{"n": "GND"}] * TOTAL}
    dump.update(extra)
    return dump


def track(net, x1, y1, x2, y2, w_mm=0.25, layer="Top Layer", c=0):
    return {"n": net, "l": layer, "x1": x1, "y1": y1, "x2": x2, "y2": y2, "w": w_mm / bridge.MIL, "c": c}


CONSTRAINTS = cp.yaml.safe_load(cp.CONSTRAINTS.read_text(encoding="utf-8"))


# ------------------------------------------------------------ reading
def test_load_dump_missing_and_half_written(tmp_path):
    assert bridge.load_dump(tmp_path) is None
    (tmp_path / "board_dump.json").write_text('{"schema":1,"tracks":[', encoding="utf-8")
    assert bridge.load_dump(tmp_path) is None
    (tmp_path / "board_dump.json").write_text(json.dumps(dump_from_pcb_dump()), encoding="utf-8")
    assert bridge.load_dump(tmp_path)["seq"] == 1


def test_board_from_dump_gives_the_same_369_as_pcb_dump():
    board = bridge.board_from_dump(dump_from_pcb_dump())
    assert len(board["components"]) == len(cp.parse_dump(cp.DUMP)["components"])
    assert sum(cp.connections_per_net(board["pads"]).values()) == TOTAL


def test_board_from_dump_without_pads_falls_back():
    assert bridge.board_from_dump({"tracks": []}) is None


# ------------------------------------------------------------ copper + diff
def test_free_copper_ignores_footprint_copper_and_track_direction():
    d = {"tracks": [track("A", 0, 0, 10, 0), track("A", 5, 5, 6, 6, c=1)], "vias": [{"n": "A", "x": 1, "y": 1, "d": 24, "h": 12, "c": 1}]}
    flipped = {"tracks": [track("A", 10, 0, 0, 0)]}
    assert len(bridge.free_copper(d)["A"]) == 1
    assert bridge.free_copper(d) == bridge.free_copper(flipped)


def test_free_copper_skips_pour_pieces_but_keeps_plain_regions():
    area = lambda k, n: {"k": k, "n": n, "l": "Top Layer", "x1": 0, "y1": 0, "x2": 9, "y2": 9, "c": 0}  # noqa: E731
    cu = bridge.free_copper({"areas": [area("poly", "GND"), area("region", "GND"), area("region", "SIG")]})
    assert [k[0] for k in cu["GND"]] == ["poly"] and [k[0] for k in cu["SIG"]] == ["region"]


def test_diff_copper_survives_a_json_round_trip():
    before = bridge.free_copper({"tracks": [track("A", 0, 0, 10, 0)]})
    stored = json.loads(json.dumps(before))                       # tuples come back as lists
    assert bridge.diff_copper(stored, before) == {}
    after = bridge.free_copper({"tracks": [track("A", 0, 0, 10, 0), track("B", 0, 5, 10, 5)]})
    assert bridge.diff_copper(stored, after) == {"B": {"added": 1, "removed": 0}}
    assert bridge.diff_copper(after, {}) == {"A": {"added": 0, "removed": 1}, "B": {"added": 0, "removed": 1}}


def test_sub_resolution_jitter_is_not_an_edit():
    a = bridge.free_copper({"tracks": [track("A", 0, 0, 10, 0)]})
    b = bridge.free_copper({"tracks": [track("A", 0.01, 0, 10.01, 0)]})
    assert bridge.diff_copper(a, b) == {}


# ------------------------------------------------------------ ownership
def test_first_dump_locks_nets_that_already_have_copper():
    owners = {}
    ev = bridge.lock_hand_edits(owners, None, {"CAN_H": [("T",)], "": [("T",)]}, "s", 1)
    assert owners == {"CAN_H": {"state": "LOCKED", "reason": "copper present at session start", "since": "s", "last_edit": "s"}}
    assert [e["net"] for e in ev] == ["CAN_H"]                    # copper without a net is never owned


def test_hand_edit_locks_and_removed_copper_stays_locked():
    owners = {}
    a = {"CAN_H": [("T", 1)]}
    assert bridge.lock_hand_edits(owners, {}, a, "s1", 2)[0]["was"] == "UNASSIGNED"
    ev = bridge.lock_hand_edits(owners, a, {}, "s2", 3)
    assert ev[0]["removed"] == 1 and ev[0]["was"] == "LOCKED"
    assert owners["CAN_H"]["state"] == "LOCKED" and owners["CAN_H"]["since"] == "s1" and owners["CAN_H"]["last_edit"] == "s2"


# ------------------------------------------------------------ checks
def test_width_check():
    ok = {"tracks": [track("+5V_TGT", 0, 0, 100, 0, 1.0), track("+5V_TGT", 0, 0, 5, 0, 0.5), track("SWCLK", 0, 0, 9, 9, 0.2),
                     track("+5V_TGT", 0, 0, 1, 1, 0.1, c=1)]}
    status, text = bridge.width_check(ok, CONSTRAINTS)
    assert status == "ok" and "0 in 2 power tracks" in text and "1 necked" in text
    bad = {"tracks": [track("+5V_TGT", 0, 0, 100, 0, 0.3), track("+VBUS", 0, 0, 9, 0, 0.6), track("NetC21_2", 0, 0, 9, 0, 0.4)]}
    status, text = bridge.width_check(bad, CONSTRAINTS)
    assert status == "fail" and "2 of 3" in text and "+5V_TGT 0.30 < 0.50" in text


def test_zone_check():
    classes = cp.net_classes(CONSTRAINTS, ["ADC_3V3", "SWCLK", "CAN_OSC_1", "GND", "ILM_3V3"])
    sw = CONSTRAINTS["zones"]["switcher_zone"]["rect_mils"]       # [300, 3620, 820, 4240]
    xt = CONSTRAINTS["zones"]["crystal_zone"]["rect_mils"]        # [1426, 1535, 1711, 1772]
    cross = track("ADC_3V3", sw[0] - 50, sw[1] + 100, sw[2] + 50, sw[1] + 100)     # passes straight through
    assert bridge.zone_check({"tracks": [cross]}, CONSTRAINTS, classes)[0] == "fail"
    assert bridge.zone_check({"tracks": [track("SWCLK", sw[0] + 10, sw[1] + 10, sw[0] + 50, sw[1] + 50)]}, CONSTRAINTS, classes)[0] == "ok"
    assert bridge.zone_check({"tracks": [track("ADC_3V3", 0, 0, 100, 0)]}, CONSTRAINTS, classes)[0] == "ok"
    in_xtal = lambda net: {"tracks": [track(net, xt[0] + 10, xt[1] + 10, xt[0] + 60, xt[1] + 10)]}  # noqa: E731
    assert bridge.zone_check(in_xtal("CAN_OSC_1"), CONSTRAINTS, classes)[0] == "ok"
    assert bridge.zone_check(in_xtal("GND"), CONSTRAINTS, classes)[0] == "ok"
    status, text = bridge.zone_check(in_xtal("SWCLK"), CONSTRAINTS, classes)
    assert status == "fail" and "SWCLK in crystal_zone" in text
    via = {"vias": [{"n": "ILM_3V3", "x": sw[0] - 5, "y": sw[1] + 50, "d": 24, "h": 12, "c": 0}]}   # pad overlaps the edge
    assert bridge.zone_check(via, CONSTRAINTS, classes)[0] == "fail"


def test_segment_rect():
    r = (0, 0, 10, 10)
    assert bridge._seg_hits_rect(-5, 5, 15, 5, r) and bridge._seg_hits_rect(2, 2, 3, 3, r)
    assert bridge._seg_hits_rect(-5, 5, 5, 15, r)                 # clips a corner
    assert not bridge._seg_hits_rect(-5, 12, 15, 12, r) and not bridge._seg_hits_rect(-9, 5, -1, 5, r)


def test_plane_check():
    assert bridge.plane_check({"tracks": [track("A", 0, 0, 1, 1)]}) is None
    assert bridge.plane_check({"tracks": [track("A", 0, 0, 1, 1, layer="Mid-Layer 1")]})[0] == "fail"


# ------------------------------------------------------------ orchestrator end to end
@pytest.fixture
def session(tmp_path, monkeypatch):
    monkeypatch.setattr(cp, "SESSION", tmp_path)
    return tmp_path


def put(session, dump):
    (session / "board_dump.json").write_text(json.dumps(dump), encoding="utf-8")


def test_unrouted_board_all_unassigned_and_checks_evaluated(session):
    put(session, dump_from_pcb_dump())
    state, _, msgs = cp.run_once(session)
    assert state["progress"]["routed"] == 0 and state["progress"]["total"] == TOTAL
    assert state["owner_counts"]["LOCKED"] == 0 and state["owner_counts"]["UNASSIGNED"] == 98
    checks = {c["id"]: c["status"] for c in state["checks"]}
    assert checks["HF-WIDTH"] == "ok" and checks["HF-ZONE"] == "ok" and checks["HF-DRC"] == "na"
    assert state["bridge"]["board"] == "DebugBoard.PcbDoc" and msgs == []
    assert not (session / "owners.json").exists()


def test_hand_drawn_track_locks_its_net_and_counts_as_routed(session):
    put(session, dump_from_pcb_dump())
    cp.run_once(session)
    edited = dump_from_pcb_dump(seq=2, tracks=[track("CAN_H", 900, 600, 1000, 700)], connections=[{"n": "GND"}] * (TOTAL - 1))
    put(session, edited)
    state, _, msgs = cp.run_once(session)
    assert state["progress"]["routed"] == 1 and state["progress"]["unrouted"] == TOTAL - 1
    assert state["owners"]["CAN_H"] == "LOCKED" and state["owner_counts"]["LOCKED"] == 1
    assert len(msgs) == 1 and "LOCKED (hand edit): CAN_H" in msgs[0]
    log = [json.loads(ln) for ln in (session / "log.jsonl").read_text(encoding="utf-8").splitlines()]
    assert log[-1]["action"] == "hand_edit_lock" and log[-1]["net"] == "CAN_H" and log[-1]["dump_seq"] == 2
    state, _, msgs = cp.run_once(session)                         # same dump again: nothing new
    assert msgs == [] and state["owners"]["CAN_H"] == "LOCKED"
    assert len((session / "log.jsonl").read_text(encoding="utf-8").splitlines()) == len(log)


def test_lock_survives_an_orchestrator_restart_and_edit_made_while_it_was_down(session):
    put(session, dump_from_pcb_dump())
    cp.run_once(session)
    put(session, dump_from_pcb_dump(seq=5, tracks=[track("SWDIO", 0, 0, 50, 0)]))
    state, _, msgs = cp.run_once(session)                         # a fresh call = a restarted process
    assert state["owners"]["SWDIO"] == "LOCKED" and len(msgs) == 1
    put(session, dump_from_pcb_dump(seq=6))                       # track deleted again
    assert cp.run_once(session)[0]["owners"]["SWDIO"] == "LOCKED"


def test_narrow_power_track_fails_the_hard_check(session):
    put(session, dump_from_pcb_dump(tracks=[track("+12V_TGT", 0, 0, 500, 0, 0.2)]))
    checks = {c["id"]: c for c in cp.run_once(session)[0]["checks"]}
    assert checks["HF-WIDTH"]["status"] == "fail"


def test_warnings_for_missing_ratsnest_wrong_board_and_skipped_parts(session):
    put(session, dump_from_pcb_dump(connections=None, board=r"C:\x\Other.PcbDoc", errors="arcs "))
    state = cp.run_once(session)[0]
    ids = {c["id"] for c in state["checks"]}
    assert {"BR-CONN", "BR-BOARD", "BR-ERRORS"} <= ids
    assert state["progress"]["routed"] == 0 and state["progress"]["total"] == TOTAL


def test_copper_only_dump_uses_the_pads_of_the_last_full_dump(session, monkeypatch):
    full = dump_from_pcb_dump()
    put(session, full)
    cp.run_once(session)
    assert (session / "pads_cache.json").exists()
    monkeypatch.setattr(cp, "DUMP", session / "missing.txt")      # prove pcb_dump.txt is not what gets used
    monkeypatch.setattr(cp, "load_inputs", lambda *a: ({"components": {}, "pads": {}}, CONSTRAINTS, {"parts": {}}))
    quick = dict(full, seq=2, kind="copper", components=[], pads=[], tracks=[track("CAN_L", 0, 0, 40, 0)],
                 connections=[{"n": "GND"}] * (TOTAL - 1))
    put(session, quick)
    state = cp.run_once(session)[0]
    assert state["progress"]["total"] == TOTAL and state["progress"]["routed"] == 1
    assert state["owners"]["CAN_L"] == "LOCKED" and state["bridge"]["kind"] == "copper"


def test_pads_cache_missing_or_broken(tmp_path):
    assert bridge.load_pads_cache(tmp_path) is None
    (tmp_path / "pads_cache.json").write_text("[1, 2", encoding="utf-8")
    assert bridge.load_pads_cache(tmp_path) is None
