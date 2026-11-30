"""The HUD's Propose and Route board buttons (design/ROUTING_HITL.md section 22)."""
import json
import os
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import copilot as cp  # noqa: E402
import propose  # noqa: E402
import proposal as pr  # noqa: E402
from test_accept import command, put  # noqa: E402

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
    assert propose.propose([], tmp_path, BOARD, C, CLS) == "propose: select a part first"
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
    assert any("select a part first" in m for m in cp.run_once(session)[2])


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
