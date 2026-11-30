"""The HUD's Propose and Route board buttons (design/ROUTING_HITL.md section 22)."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge  # noqa: E402
import copilot as cp  # noqa: E402
import propose  # noqa: E402
import proposal as pr  # noqa: E402
from test_accept import command, put  # noqa: E402
from test_bridge import track  # noqa: E402

OX, OY = pr.ORIGIN_MILS
C = {"fab": {"clearance_preferred": 0.15},
     "net_classes": {
         "GND": {"route_mode": "planes", "nets": ["GND"]},
         "CAN_DIFF": {"route_mode": "hand_locked", "diff_pair": ["CAN_H", "CAN_L"], "width": 0.25, "gap": 0.2, "max_uncoupled_mm": 3},
         "CLOCK": {"route_mode": "hand_locked", "nets": ["CAN_OSC_1"], "width": 0.2},
         "SIGNAL": {"route_mode": "auto", "nets": "default", "width": 0.2}}}


def pad(des, name, net):
    return {"des": des, "pad": name, "layer": "Top Layer", "box": (0, 0, 10, 10), "net": net}


def board_of(*pads):
    by_net = {}
    for p in pads:
        by_net.setdefault(p["net"], []).append(p)
    return {"pads": by_net, "obstacles": list(pads), "components": {}}


BOARD = board_of(pad("R6", "1", "NetD2_A"), pad("R6", "2", "UART_TX"), pad("D2", "A", "NetD2_A"), pad("D2", "K", "GND"),
                 pad("P2", "1", "UART_TX"), pad("U2", "7", "CAN_H"), pad("U2", "6", "CAN_L"), pad("U2", "2", "GND"),
                 pad("J1", "7", "CAN_H"), pad("J1", "8", "CAN_L"), pad("U2", "5", "LONELY"), pad("U2", "1", "CAN_TX"),
                 pad("U6", "1", "CAN_TX"), pad("U6", "8", "CAN_OSC_1"), pad("Y1", "3", "CAN_OSC_1"), pad("C9", "1", "GND"))
CLS = cp.net_classes(C, sorted(BOARD["pads"]))


def ses_text(*nets):
    body = "".join(f"(net {n} (wire (path TopLayer 78800 {int((OX + x) * 10000)} {int((OY + 100) * 10000)} "
                   f"{int((OX + x + 50) * 10000)} {int((OY + 100) * 10000)})))" for x, n in enumerate(nets))
    return f"(session s (routes (resolution mil 10000) (library_out) (network_out {body})))"


def write_ses(session, name, *nets):
    (session / "fr").mkdir(exist_ok=True)
    (session / "fr" / name).write_text(ses_text(*nets), encoding="utf-8")


def test_nets_of_parts_skips_ground_and_single_pad_nets():
    nets, notes = propose.nets_of_parts(BOARD, ["R6", "U2", "X99"])
    assert nets == ["NetD2_A", "UART_TX", "CAN_H", "CAN_L", "CAN_TX"]            # no GND, no LONELY
    assert notes == ["X99: not on the board"]
    assert propose.nets_of_parts(BOARD, ["C9"]) == ([], [])
    assert len(propose.nets_of_parts(BOARD, ["R6", "D2", "P2", "U2", "U6"])[0]) == 5   # only the first four parts count


def test_auto_nets_come_from_out_ses_and_hand_nets_from_suggest_ses(tmp_path):
    write_ses(tmp_path, "out.ses", "NetD2_A", "UART_TX", "CAN_TX", "CAN_OSC_1")       # CAN_OSC_1 here must NOT be used
    write_ses(tmp_path, "suggest.ses", "CAN_H", "CAN_L")
    msg = propose.propose(["R6"], tmp_path, BOARD, C, CLS)
    assert msg == "proposed 2 for R6: NetD2_A, UART_TX"
    loaded = pr.load_proposals(tmp_path)
    assert [p["nets"] for p in loaded] == [["NetD2_A"], ["UART_TX"]] and all(p["source"] == "freerouting" for p in loaded)
    msg = propose.propose(["U6"], tmp_path, BOARD, C, CLS)                            # replaces the pending ones
    assert msg == "proposed 1 for U6: CAN_TX; skipped CAN_OSC_1: no Freerouting result - run ses.py suggest"
    assert [p["nets"] for p in pr.load_proposals(tmp_path)] == [["CAN_TX"]]


def test_pair_partner_is_pulled_in_as_one_proposal(tmp_path):
    write_ses(tmp_path, "out.ses", "CAN_TX")
    write_ses(tmp_path, "suggest.ses", "CAN_H", "CAN_L")
    board = board_of(pad("TP", "1", "CAN_H"), pad("J1", "7", "CAN_H"), pad("J1", "8", "CAN_L"), pad("U2", "6", "CAN_L"))
    msg = propose.propose(["TP"], tmp_path, board, C, cp.net_classes(C, sorted(board["pads"])))
    assert msg == "proposed 1 for TP: CAN_H, CAN_L"
    assert pr.load_proposals(tmp_path)[0]["nets"] == ["CAN_H", "CAN_L"]


def test_missing_net_missing_file_and_nothing_selected(tmp_path):
    assert propose.propose([], tmp_path, BOARD, C, CLS) == "propose: select a part or a pad first"
    msg = propose.propose(["R6"], tmp_path, BOARD, C, CLS)                            # no .ses at all
    assert msg.startswith("propose R6: nothing to propose; NetD2_A: no Freerouting result - run ses.py run")
    assert not (tmp_path / "proposals").exists()                                      # nothing invented, nothing written
    write_ses(tmp_path, "out.ses", "NetD2_A")
    (tmp_path / "proposals").mkdir()
    (tmp_path / "proposals" / "P-009.json").write_text(json.dumps({"id": "P-009", "tracks": [], "vias": []}), encoding="utf-8")
    msg = propose.propose(["R6"], tmp_path, BOARD, C, CLS)
    assert msg == "proposed 1 for R6: NetD2_A; skipped UART_TX: no Freerouting result - run ses.py run"
    assert [p["id"] for p in pr.load_proposals(tmp_path)] == ["P-001"]


def test_stale_result_is_proposed_and_marked(tmp_path):
    write_ses(tmp_path, "out.ses", "NetD2_A", "UART_TX")
    old = time.time() - 600
    os.utime(tmp_path / "fr" / "out.ses", (old, old))
    (tmp_path / "accepted.json").write_text("{}", encoding="utf-8")                   # copper changed after the routing run
    propose.propose(["R6"], tmp_path, BOARD, C, CLS)
    p = pr.load_proposals(tmp_path)[0]
    assert p["source"] == "freerouting, " + propose.STALE
    r = {"id": "P-001", "nets": p["nets"], "layers": ["Top Layer"], "length_mm": 1.3, "vias": 0, "source": p["source"],
         "status": "pending", "problems": [], "widths": {}}
    assert "STALE: routed before the last copper change" in pr.card_text(r)
    now = time.time() + 5
    os.utime(tmp_path / "fr" / "out.ses", (now, now))                                 # rerouted since
    propose.propose(["R6"], tmp_path, BOARD, C, CLS)
    assert pr.load_proposals(tmp_path)[0]["source"] == "freerouting"


# ------------------------------------------------------------ command end to end, real pad data
@pytest.fixture
def session(tmp_path, monkeypatch):
    monkeypatch.setattr(cp, "SESSION", tmp_path)
    return tmp_path


def test_propose_command_end_to_end(session):
    put(session)
    write_ses(session, "out.ses", "UART_TX", "NetD2_A")
    cp.run_once(session)
    command(session, id="H-1", ts="t", cmd="propose", parts=["R6"])
    state, _, msgs = cp.run_once(session)
    assert any("proposed 2 for R6: " in m for m in msgs)
    assert sorted(n for r in state["proposals"] for n in r["nets"]) == ["NetD2_A", "UART_TX"]
    assert all("[SIGNAL 0.20 mm]" in pr.card_text(r) or "[DEBUG 0.20 mm]" in pr.card_text(r) for r in state["proposals"])
    log = [json.loads(ln) for ln in (session / "log.jsonl").read_text(encoding="utf-8").splitlines()]
    assert log[-1]["action"] == "propose" and log[-1]["command"]["parts"] == ["R6"]
    command(session, id="H-2", ts="t", cmd="propose", parts=[])
    assert any("select a part or a pad first" in m for m in cp.run_once(session)[2])


# ------------------------------------------------------------ Route board
def test_route_runs_in_the_background_one_at_a_time(tmp_path):
    propose._route.update(proc=None)
    assert "no DebugBoard.dsn" in propose.start_route(tmp_path)
    write_ses(tmp_path, "out.ses", "A", "B", "C")
    slow = [sys.executable, "-c", "import time; time.sleep(1.0)"]
    t0 = time.time()
    assert propose.start_route(tmp_path, slow).startswith("routing...")
    assert time.time() - t0 < 0.8                                                     # it did not wait for the run
    assert propose.poll_route(tmp_path) is None                                       # still running: the loop goes on
    assert propose.start_route(tmp_path, slow).startswith("already routing")
    deadline = time.time() + 10
    msg = None
    while msg is None and time.time() < deadline:
        time.sleep(0.1)
        msg = propose.poll_route(tmp_path)
    assert msg and "Freerouting done in" in msg and "3 nets routed" in msg
    assert propose.poll_route(tmp_path) is None                                       # reported once
    propose.start_route(tmp_path, [sys.executable, "-c", "raise SystemExit(3)"])
    time.sleep(1.0)
    assert "FAILED (exit code 3)" in (propose.poll_route(tmp_path) or "")


# ------------------------------------------------------------ follow-ups from the first Altium run (Nov 29)
def snapshot(session, copper):
    (session / "copper_snapshot.json").write_text(bridge.snapshot_text(copper, 1), encoding="utf-8")


def test_stale_by_content_not_file_time(tmp_path):
    write_ses(tmp_path, "out.ses", "NetD2_A", "UART_TX")
    t = bridge.free_copper({"tracks": [track("CAN_INT", 0, 0, 50, 0)]})
    (tmp_path / "fr" / "out.copper.json").write_text(json.dumps({"copper": {}}), encoding="utf-8")
    snapshot(tmp_path, {})
    future = time.time() + 60
    for f in ("copper_snapshot.json", "accepted.json"):                       # an undo rewrote these files...
        (tmp_path / f).write_text((tmp_path / f).read_text(encoding="utf-8") if (tmp_path / f).exists() else "{}", encoding="utf-8")
        os.utime(tmp_path / f, (future, future))
    propose.propose(["R6"], tmp_path, BOARD, C, CLS)
    assert pr.load_proposals(tmp_path)[0]["source"] == "freerouting"           # ...but the copper is the same: not stale
    snapshot(tmp_path, t)                                                      # real copper change, 100 mil away
    propose.propose(["R6"], tmp_path, BOARD, C, CLS)
    assert pr.load_proposals(tmp_path)[0]["source"] == "freerouting"           # per net: too far to matter
    snapshot(tmp_path, bridge.free_copper({"tracks": [track("CAN_INT", 0, 108, 50, 108)]}))   # 8 mil from the route
    propose.propose(["R6"], tmp_path, BOARD, C, CLS)
    assert pr.load_proposals(tmp_path)[0]["source"] == "freerouting, " + propose.STALE_NEAR.format("CAN_INT")


def test_stale_is_per_net_and_an_accepted_neighbour_from_the_same_run_does_not_count(tmp_path):
    """Bjorn's choice Nov 29 (HITL 23a): with whole-board STALE, Auto stopped after its first accept."""
    write_ses(tmp_path, "out.ses", "NetD2_A", "UART_TX", "CAN_TX")             # x 0-50, 1-51, 2-52 at y = 100
    (tmp_path / "fr" / "out.copper.json").write_text(json.dumps({"copper": {}}), encoding="utf-8")
    result = __import__("ses").read_session(ses_text("NetD2_A", "UART_TX", "CAN_TX"))
    accepted = result["UART_TX"]["tracks"][0]
    wide = dict(accepted, w=0.3 / bridge.MIL)                                  # widened by its class: still the same route
    snapshot(tmp_path, bridge.free_copper({"tracks": [wide]}))
    msg = propose.propose([], tmp_path, BOARD, C, CLS, pad_nets=["NetD2_A"])
    assert msg.startswith("proposed 1") and pr.load_proposals(tmp_path)[0]["source"] == "freerouting"
    moved = dict(accepted, y1=accepted["y1"] + 3, y2=accepted["y2"] + 3)       # the same net, drawn 3 mil off by hand
    snapshot(tmp_path, bridge.free_copper({"tracks": [moved]}))
    propose.propose([], tmp_path, BOARD, C, CLS, pad_nets=["NetD2_A"])
    assert pr.load_proposals(tmp_path)[0]["source"] == "freerouting, " + propose.STALE_NEAR.format("UART_TX")
    via = {"n": "NetD2_A", "x": 25, "y": 115, "d": 20, "h": 10}             # a via of the proposed net's NEIGHBOUR...
    snapshot(tmp_path, bridge.free_copper({"vias": [dict(via, n="CAN_INT")]}))
    propose.propose([], tmp_path, BOARD, C, CLS, pad_nets=["CAN_TX"])
    assert "STALE" in pr.load_proposals(tmp_path)[0]["source"]                 # ...within reach of the route: stale
    snapshot(tmp_path, bridge.free_copper({"vias": [dict(via, n="CAN_INT", y=160)]}))
    propose.propose([], tmp_path, BOARD, C, CLS, pad_nets=["CAN_TX"])
    assert pr.load_proposals(tmp_path)[0]["source"] == "freerouting"           # 60 mil away: not stale


def test_auto_accepts_a_second_net_after_the_first_accept(tmp_path, monkeypatch):
    """End to end in auto mode: accept UART_TX, the dump shows its copper, NetD2_A comes with auto_ok."""
    import flow
    from test_accept import put as put_dump
    monkeypatch.setattr(cp, "SESSION", tmp_path)
    put_dump(tmp_path)
    write_ses(tmp_path, "out.ses", "UART_TX", "NetD2_A")
    text = (tmp_path / "fr" / "out.ses").read_text(encoding="utf-8")         # move NetD2_A 30 mil up: no clash
    y, y2 = str(int((OY + 100) * 10000)), str(int((OY + 130) * 10000))
    head, tail = text.split("(net NetD2_A")
    (tmp_path / "fr" / "out.ses").write_text(head + "(net NetD2_A" + tail.replace(y, y2), encoding="utf-8")
    (tmp_path / "fr" / "out.copper.json").write_text(json.dumps({"copper": {}}), encoding="utf-8")
    command(tmp_path, id="H-1", ts="t", cmd="release", nets=["UART_TX", "NetD2_A"])
    command(tmp_path, id="H-2", ts="t", cmd="mode", value="auto")
    state, seen, _ = cp.run_once(tmp_path)
    first = state["proposals"][0]
    assert state["auto_ok"]
    command(tmp_path, id="H-3", ts="t", cmd="accept", proposal=first["id"])
    state, seen, _ = cp.run_once(tmp_path, seen=seen)
    assert state["proposals"][0]["nets"] != first["nets"]
    keys = json.loads((tmp_path / "accepted.json").read_text(encoding="utf-8"))[first["nets"][0]]["keys"]
    tracks = [{"n": first["nets"][0], "l": k[1], "x1": k[2], "y1": k[3], "x2": k[4], "y2": k[5], "w": k[6], "c": 0}
              for k in keys if k[0] == "T"]
    put_dump(tmp_path, tracks=tracks)                                          # the next dump shows the accepted copper
    for f in (tmp_path / "proposals").glob("P-*.json"):                        # propose again AFTER that dump
        f.unlink()
    state, seen, _ = cp.run_once(tmp_path, seen=seen)
    assert bridge.load_owners(tmp_path)[first["nets"][0]]["state"] != "LOCKED"   # the accept is not a hand edit
    assert state["proposals"] and state["proposals"][0]["nets"] != first["nets"]
    assert "STALE" not in state["proposals"][0]["source"] and state["auto_ok"]


def test_net_with_copper_on_the_board_is_skipped(tmp_path):
    write_ses(tmp_path, "out.ses", "NetD2_A", "UART_TX")
    snapshot(tmp_path, bridge.free_copper({"tracks": [track("UART_TX", 0, 0, 50, 0)]}))
    msg = propose.propose(["R6"], tmp_path, BOARD, C, CLS)
    assert msg == "proposed 1 for R6: NetD2_A; skipped UART_TX: already has copper on the board"
    assert pr.load_proposals(tmp_path)[0]["nets"] == ["NetD2_A"]


def test_run_keeps_the_old_result_until_the_new_one_is_complete(tmp_path, monkeypatch):
    import ses
    fr = tmp_path / "fr"
    write_ses(tmp_path, "out.ses", "NetD2_A")
    old = (fr / "out.ses").read_text(encoding="utf-8")
    snapshot(tmp_path, {})
    dsn = tmp_path / "DebugBoard.dsn"
    dsn.write_text("(pcb x (structure (rule (width 7.874) (clearance 5))) (network))", encoding="utf-8")
    monkeypatch.setattr(ses, "find_cli", lambda: Path("freerouting"))
    monkeypatch.setattr(ses, "patch_dsn", lambda text, c: (text, {"_clearance_mil": 5.9}))
    seen = {}

    def fake_run(cmd, **kw):
        out = Path(cmd[cmd.index("-do") + 1])
        seen["during"] = (fr / "out.ses").read_text(encoding="utf-8")      # the old result is still there mid-run
        seen["target"] = out.name
        out.write_text(old.replace("NetD2_A", "UART_TX"), encoding="utf-8")
        return subprocess.CompletedProcess(cmd, 0)
    monkeypatch.setattr(ses.subprocess, "run", fake_run)
    ses.run_freerouting(dsn=dsn, ses=fr / "out.ses")
    assert seen == {"during": old, "target": "out_new.ses"}
    assert "UART_TX" in (fr / "out.ses").read_text(encoding="utf-8") and not (fr / "out_new.ses").exists()
    assert json.loads((fr / "out.copper.json").read_text(encoding="utf-8")) == {"copper": {}}

    def failing(cmd, **kw):
        Path(cmd[cmd.index("-do") + 1]).write_text("(session half", encoding="utf-8")
        return subprocess.CompletedProcess(cmd, 1)
    monkeypatch.setattr(ses.subprocess, "run", failing)
    ses.run_freerouting(dsn=dsn, ses=fr / "out.ses")
    assert "UART_TX" in (fr / "out.ses").read_text(encoding="utf-8")         # a failed run does not replace it


def test_a_proposal_file_that_cannot_be_opened_is_skipped(tmp_path, monkeypatch):
    """Found Nov 30: PermissionError on a proposal file being replaced ended copilot.py --watch."""
    (tmp_path / "proposals").mkdir()
    for pid in ("P-001", "P-002"):
        (tmp_path / "proposals" / f"{pid}.json").write_text(json.dumps({"id": pid, "tracks": [], "vias": []}), encoding="utf-8")
    real = Path.read_text

    def locked(self, *a, **kw):
        if self.name == "P-001.json":
            raise PermissionError(13, "Permission denied", str(self))
        return real(self, *a, **kw)
    monkeypatch.setattr(Path, "read_text", locked)
    assert [p["id"] for p in pr.load_proposals(tmp_path)] == ["P-002"]


def test_watch_loop_survives_a_failed_tick(monkeypatch, capsys):
    calls = {"n": 0}

    def flaky(**kw):
        calls["n"] += 1
        if calls["n"] == 2:
            raise PermissionError(13, "Permission denied", "P-006.json")
        if calls["n"] == 4:
            raise KeyboardInterrupt
        return {"progress": {"routed": 0, "total": 1}, "bridge": None, "owners": {}, "components": 0, "checks": []}, 0, []
    monkeypatch.setattr(cp, "run_once", flaky)
    monkeypatch.setattr(cp.time, "sleep", lambda s: None)
    monkeypatch.setattr(sys, "argv", ["copilot.py", "--watch"])
    cp.main()
    out = capsys.readouterr().out
    assert calls["n"] == 4 and "tick failed, retrying: PermissionError" in out and out.rstrip().endswith("stopped")


def test_action_commands_sent_while_down_expire_on_start(session, monkeypatch):
    import ask
    monkeypatch.setattr(ask, "_client", lambda: (_ for _ in ()).throw(RuntimeError("no network in tests")))
    command(session, id="H-1", ts="t", cmd="propose", parts=["R6"])
    command(session, id="H-2", ts="t", cmd="ask", text="why this layer?")
    state, seen, msgs = cp.run_once(session, backlog=True)
    assert any("ignored propose: sent while copilot.py was not running" in m for m in msgs)
    assert not (session / "proposals").exists() or not list((session / "proposals").glob("P-*.json"))
    log = [json.loads(ln) for ln in (session / "log.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [e["action"] for e in log] == ["expired", "ask"]                 # an ask is kept (it only asks)
    command(session, id="H-3", ts="t2", cmd="propose", parts=["R6"])           # a click after the start is acted on
    msgs = cp.run_once(session, seen=seen)[2]
    assert not any("ignored" in m for m in msgs)


# ------------------------------------------------------------ pads and stepping (Bjorn, Nov 30)
def test_selected_pad_proposes_only_its_net(tmp_path):
    write_ses(tmp_path, "out.ses", "NetD2_A", "UART_TX")
    msg = propose.propose([], tmp_path, BOARD, C, CLS, pad_nets=["UART_TX"])
    assert msg.startswith("proposed 1 for pad UART_TX: UART_TX")
    assert [p["nets"] for p in pr.load_proposals(tmp_path)] == [["UART_TX"]]
    msg = propose.propose([], tmp_path, BOARD, C, CLS, pad_nets=["GND"])
    assert "GND: ground pads join the planes through a via" in msg
    assert propose.propose([], tmp_path, BOARD, C, CLS) == "propose: select a part or a pad first"


def test_next_and_prev_step_through_the_proposals(session):
    put(session)
    write_ses(session, "out.ses", "UART_TX", "NetD2_A")
    cp.run_once(session)
    command(session, id="H-1", ts="t", cmd="propose", parts=["R6"])
    state, seen, _ = cp.run_once(session)
    first = state["proposals"][0]["id"]
    assert state["proposal_pos"] == (1, 2)
    assert "[1 of 2, < > to step]" in (session / "state.hud").read_text(encoding="utf-8-sig")
    command(session, id="H-2", ts="t", cmd="next")
    state, seen, msgs = cp.run_once(session, seen=seen)
    assert state["proposals"][0]["id"] != first and state["proposal_pos"] == (2, 2)
    assert "(2 of 2)" in msgs[-1]
    assert f"id={state['proposals'][0]['id']}" in (session / "apply.hud").read_text(encoding="utf-8")
    command(session, id="H-3", ts="t", cmd="next")                          # wraps round
    state, seen, _ = cp.run_once(session, seen=seen)
    assert state["proposals"][0]["id"] == first
    command(session, id="H-4", ts="t", cmd="prev")
    state, seen, _ = cp.run_once(session, seen=seen)
    assert state["proposal_pos"] == (2, 2)
    command(session, id="H-5", ts="t", cmd="propose", parts=["R6"])          # a new Propose starts at the first again
    state, seen, _ = cp.run_once(session, seen=seen)
    assert state["proposal_pos"] == (1, 2)


def test_run_tells_freerouting_no_via_in_pad(tmp_path, monkeypatch):
    """Found Nov 29 in Altium: Freerouting decided via_in_pad = true from the board's own vias and put a via on SW1-3."""
    import ses
    dsn = tmp_path / "DebugBoard.dsn"
    dsn.write_text("(pcb x (structure (rule (width 7.874) (clearance 5))) (network))", encoding="utf-8")
    monkeypatch.setattr(ses, "find_cli", lambda: Path("freerouting"))
    seen = []

    def fake_run(cmd, **kw):
        seen.append(cmd)
        return subprocess.CompletedProcess(cmd, 1)
    monkeypatch.setattr(ses.subprocess, "run", fake_run)
    monkeypatch.setattr(ses, "patch_dsn", lambda text, c: (text, {"_via_at_smd": "off"}))
    ses.run_freerouting(dsn=dsn, ses=tmp_path / "fr" / "out.ses")
    assert {"--router.autorouter.via_in_pad=false", "--router.autorouter.via_touching_pad=false",
            "--router.fanout.strategy=direct_first"} <= set(seen[-1])
    monkeypatch.setattr(ses, "patch_dsn", lambda text, c: (text, {"_via_at_smd": "on"}))
    ses.run_freerouting(dsn=dsn, ses=tmp_path / "fr" / "out.ses")
    assert "--router.autorouter.via_in_pad=true" in seen[-1] and not any("fanout" in a for a in seen[-1])
