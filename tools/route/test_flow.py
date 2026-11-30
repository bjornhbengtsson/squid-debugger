"""Build step 5: lock / release, Manual / Assist / Auto, pause (tools/route/flow.py + copilot.py)."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import copilot as cp  # noqa: E402
import flow  # noqa: E402
import proposal as pr  # noqa: E402
from test_accept import command, put  # noqa: E402
from test_bridge import track  # noqa: E402
from test_propose import write_ses  # noqa: E402


@pytest.fixture
def session(tmp_path, monkeypatch):
    monkeypatch.setattr(cp, "SESSION", tmp_path)
    put(tmp_path)
    return tmp_path


def run(session, seen=0):
    return cp.run_once(session, seen=seen)


def owners(session):
    return json.loads((session / "owners.json").read_text(encoding="utf-8"))


def test_release_and_lock_by_net_part_and_class(session):
    command(session, id="H-1", ts="t", cmd="release", nets=["UART_TX"])
    state, seen, msgs = run(session)
    assert owners(session)["UART_TX"]["state"] == "RELEASED" and "RELEASED: UART_TX" in msgs[-1]
    assert state["owner_counts"]["RELEASED"] == 1
    command(session, id="H-2", ts="t", cmd="release", nets=["DEBUG"])          # a class name works too
    state, seen, _ = run(session, seen)
    debug = [n for n, c in state["net_class"].items() if c == "DEBUG"]
    assert all(owners(session)[n]["state"] == "RELEASED" for n in debug) and len(debug) > 2
    command(session, id="H-3", ts="t", cmd="lock", parts=["R6"])
    state, seen, msgs = run(session, seen)
    assert owners(session)["UART_TX"]["state"] == "LOCKED" and owners(session)["NetD2_A"]["reason"] == "locked by engineer"
    command(session, id="H-4", ts="t", cmd="release", nets=["NOPE"])
    assert "nothing to release; NOPE: no such net or class" in run(session, seen)[2][-1]


def test_modes_and_pause(session):
    assert flow.load_flow(session)["mode"] == "manual"
    command(session, id="H-1", ts="t", cmd="mode", value="assist")
    state, seen, msgs = run(session)
    assert state["mode"] == "assist" and "proposes the released nets" in msgs[-1]
    assert "mode=assist" in (session / "state.hud").read_text(encoding="utf-8-sig")
    command(session, id="H-2", ts="t", cmd="pause")
    state, seen, _ = run(session, seen)
    assert state["paused"] and "paused=yes" in (session / "state.hud").read_text(encoding="utf-8-sig")
    command(session, id="H-3", ts="t", cmd="pause")
    assert not run(session, seen)[0]["paused"]
    command(session, id="H-4", ts="t", cmd="mode", value="turbo")
    assert "no such mode" in run(session)[2][-1]


def test_manual_mode_never_proposes_by_itself(session):
    write_ses(session, "out.ses", "UART_TX", "NetD2_A")
    command(session, id="H-1", ts="t", cmd="release", nets=["UART_TX", "NetD2_A"])
    state, seen, _ = run(session)
    assert state["proposals"] == []


def test_assist_proposes_released_nets_one_by_one(session):
    write_ses(session, "out.ses", "UART_TX", "NetD2_A")
    command(session, id="H-1", ts="t", cmd="release", nets=["UART_TX", "NetD2_A"])
    command(session, id="H-2", ts="t", cmd="mode", value="assist")
    state, seen, msgs = run(session)
    assert len(state["proposals"]) == 1 and any("assist: proposed 1" in m for m in msgs)
    first = state["proposals"][0]["nets"]
    assert not state["auto_ok"]                                          # assist never accepts by itself
    command(session, id="H-3", ts="t", cmd="reject", proposal=state["proposals"][0]["id"])
    state, seen, _ = run(session, seen)
    assert len(state["proposals"]) == 1 and state["proposals"][0]["nets"] != first      # rejected net is skipped
    command(session, id="H-4", ts="t", cmd="reject", proposal=state["proposals"][0]["id"])
    state, seen, _ = run(session, seen)
    assert state["proposals"] == []                                      # nothing released left
    command(session, id="H-5", ts="t", cmd="pause")
    command(session, id="H-6", ts="t", cmd="release", nets=["UART_TX"])  # released again -> tried again, but paused
    state, seen, _ = run(session, seen)
    assert state["proposals"] == []
    command(session, id="H-7", ts="t", cmd="pause")
    state, seen, _ = run(session, seen)
    assert [p["nets"] for p in state["proposals"]] == [["UART_TX"]]


def test_assist_skips_nets_with_copper_and_names_missing_results(session):
    write_ses(session, "out.ses", "NetD2_A")
    put(session, tracks=[track("NetD2_A", 0, 0, 30, 0)])                 # already has copper (and gets locked)
    command(session, id="H-1", ts="t", cmd="release", nets=["UART_TX", "NetD2_A"])
    command(session, id="H-2", ts="t", cmd="mode", value="assist")
    state, seen, msgs = run(session)
    assert state["proposals"] == []
    assert any("no Freerouting result for UART_TX" in m for m in msgs)


def test_auto_ok_only_when_nothing_is_in_doubt(session):
    write_ses(session, "out.ses", "UART_TX")
    (session / "fr" / "out.copper.json").write_text('{"copper": {}}', encoding="utf-8")   # routed around today's copper
    command(session, id="H-1", ts="t", cmd="release", nets=["UART_TX"])
    command(session, id="H-2", ts="t", cmd="mode", value="auto")
    state, seen, _ = run(session)
    assert state["proposals"] and state["proposals"][0]["status"] == "pending"
    assert state["auto_ok"] and "auto_ok=yes" in (session / "state.hud").read_text(encoding="utf-8-sig")
    assert state["current_key"].endswith(":UART_TX")
    command(session, id="H-3", ts="t", cmd="pause")
    assert not run(session, seen)[0]["auto_ok"]                          # paused: never
    r = dict(state["proposals"][0])
    rec = {"UART_TX": {"state": "RELEASED"}}
    cls = state["net_class"]
    C = cp.yaml.safe_load(cp.CONSTRAINTS.read_text(encoding="utf-8"))
    assert flow.auto_ok(r, rec, cls, C)
    assert not flow.auto_ok(dict(r, warnings=["via in pad: U1-1"]), rec, cls, C)
    assert not flow.auto_ok(dict(r, source="freerouting, STALE: x"), rec, cls, C)
    assert not flow.auto_ok(dict(r, status="blocked"), rec, cls, C)
    assert not flow.auto_ok(r, {"UART_TX": {"state": "UNASSIGNED"}}, cls, C)        # not released
    assert not flow.auto_ok(dict(r, nets=["CAN_H"]), {"CAN_H": {"state": "RELEASED"}}, cls, C)   # hand-routed class


def test_lock_and_release_sent_while_down_expire(session):
    command(session, id="H-1", ts="t", cmd="release", nets=["UART_TX"])
    state, seen, msgs = cp.run_once(session, backlog=True)
    assert any("ignored release" in m for m in msgs) and not (session / "owners.json").exists()


def test_assist_does_not_propose_a_net_again_right_after_its_accept(session, monkeypatch):
    """Found Nov 29 in Altium (HITL 23 c): the accept was read in the same tick as the assist step, before the dump
    that shows the copper, so assist proposed the just-accepted net again."""
    write_ses(session, "out.ses", "UART_TX", "NetD2_A")
    command(session, id="H-1", ts="t", cmd="release", nets=["UART_TX", "NetD2_A"])
    command(session, id="H-2", ts="t", cmd="mode", value="assist")
    state, seen, _ = run(session)
    first = state["proposals"][0]
    command(session, id="H-3", ts="t", cmd="accept", proposal=first["id"])   # no dump with its copper yet
    state, seen, _ = run(session, seen)
    assert [p["nets"] for p in state["proposals"]] != [first["nets"]] and len(state["proposals"]) == 1
    import time as _t
    later = _t.time() + flow.JUST_ACCEPTED_S + 1                             # an undo: no copper after the wait
    assert first["nets"][0] not in flow.recently_accepted(flow.load_flow(session), later)


def test_unchanged_files_are_not_rewritten_and_hud_lock_is_removed(tmp_path):
    f = tmp_path / "state.hud"
    cp.write_atomic(f, "a=1\r\n", encoding="utf-8-sig")
    t0 = f.stat().st_mtime_ns
    cp.write_atomic(f, "a=1\r\n", encoding="utf-8-sig")              # same content: file untouched
    assert f.stat().st_mtime_ns == t0
    cp.write_atomic(f, "a=2\r\n", encoding="utf-8-sig")
    assert f.read_bytes() == "a=2\r\n".encode("utf-8-sig") and not (tmp_path / "state.hud.hudlock").exists()


def test_undone_accept_is_forgotten_so_the_same_hand_track_locks(session):
    from test_propose import write_ses as _w
    _w(session, "out.ses", "UART_TX")
    (session / "fr" / "out.copper.json").write_text('{"copper": {}}', encoding="utf-8")
    command(session, id="H-1", ts="t", cmd="propose", nets=["UART_TX"])
    state, seen, _ = run(session)
    p = pr.load_proposals(session)[0]
    tracks = [dict(t, c=0) for t in p["tracks"]]
    put(session, seq=2, tracks=tracks)                                 # what the HUD's Accept puts on the board
    command(session, id="H-2", ts="t", cmd="accept", proposal=p["id"], lock=False)
    state, seen, _ = run(session, seen)
    assert "UART_TX" in json.loads((session / "accepted.json").read_text(encoding="utf-8"))
    put(session, seq=3)                                                # Ctrl+Z
    state, seen, _ = run(session, seen)
    assert "UART_TX" not in json.loads((session / "accepted.json").read_text(encoding="utf-8"))
    put(session, seq=4, tracks=tracks)                                 # the same track, now drawn by hand
    state, seen, _ = run(session, seen)
    assert state["owners"]["UART_TX"] == "LOCKED"
