"""Unit tests for build step 4: clearance check, accept list, accept / reject commands, accepted copper vs hand edits."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge  # noqa: E402
import copilot as cp  # noqa: E402
import proposal as pr  # noqa: E402
from test_bridge import CONSTRAINTS, dump_from_pcb_dump, track  # noqa: E402
from test_proposal import BOARD, CLASSES, prop, save  # noqa: E402

GAP = 0.15 / bridge.MIL                       # fab.clearance_preferred in mils


def pad(net, x1, y1, x2, y2, layer="Top Layer", des="U9", name="1"):
    return {"des": des, "pad": name, "layer": layer, "box": (x1, y1, x2, y2), "net": net}


# ------------------------------------------------------------ geometry
def test_segment_distances():
    assert bridge.seg_seg_dist((0, 0, 10, 0), (5, -5, 5, 5)) == 0
    assert bridge.seg_seg_dist((0, 0, 10, 0), (0, 3, 10, 3)) == pytest.approx(3)
    assert bridge.seg_seg_dist((0, 0, 10, 0), (13, 4, 20, 4)) == pytest.approx(5)
    assert bridge.seg_rect_dist((0, 0, 10, 0), (4, -1, 6, 1)) == 0
    assert bridge.seg_rect_dist((0, 5, 10, 5), (4, -1, 6, 1)) == pytest.approx(4)
    assert bridge.seg_rect_dist((5, 0, 5, 0), (0, 0, 10, 10)) == 0            # a point inside (a via)


# ------------------------------------------------------------ clearance
def test_track_over_a_foreign_pad_fails_and_names_it():
    p = prop([track("A", 0, 0, 100, 0)], nets=["A"])
    status, text = bridge.clearance_check(p, [pad("B", 40, -10, 60, 10)], None, CONSTRAINTS)
    assert status == "fail" and "A to U9-1 (B) 0.00 mm" in text


def test_own_pad_other_layer_and_far_pad_are_fine():
    p = prop([track("A", 0, 0, 100, 0)], nets=["A"])
    ok = [pad("A", 40, -10, 60, 10), pad("B", 40, -10, 60, 10, layer="Bottom Layer"), pad("B", 40, 50, 60, 70)]
    assert bridge.clearance_check(p, ok, None, CONSTRAINTS)[0] == "ok"
    assert bridge.clearance_check(p, [pad("B", 40, -10, 60, 10, layer="Multi Layer")], None, CONSTRAINTS)[0] == "fail"
    assert bridge.clearance_check(p, [pad("", 40, -10, 60, 10)], None, CONSTRAINTS)[0] == "fail"      # pad without a net


def test_clearance_is_measured_from_the_copper_edge():
    w = 10.0                                                                   # mils
    t = {"n": "A", "l": "Top Layer", "x1": 0, "y1": 0, "x2": 100, "y2": 0, "w": w}
    just_ok = pad("B", 40, w / 2 + GAP + 0.1, 60, 50)
    too_close = pad("B", 40, w / 2 + GAP - 0.5, 60, 50)
    assert bridge.clearance_check(prop([t]), [just_ok], None, CONSTRAINTS)[0] == "ok"
    assert bridge.clearance_check(prop([t]), [too_close], None, CONSTRAINTS)[0] == "fail"


def test_existing_copper_of_another_net_and_proposed_vias():
    p = prop([track("A", 0, 0, 100, 0)], [{"n": "A", "x": 100, "y": 0, "d": 24, "h": 12}], nets=["A"])
    crossing = {"tracks": [track("B", 50, -50, 50, 50)], "vias": []}
    assert bridge.clearance_check(p, [], crossing, CONSTRAINTS)[0] == "fail"
    same_net = {"tracks": [track("A", 50, -50, 50, 50)], "vias": []}
    other_side = {"tracks": [track("B", 50, -50, 50, 50, layer="Bottom Layer")], "vias": []}
    assert bridge.clearance_check(p, [], same_net, CONSTRAINTS)[0] == "ok"
    assert bridge.clearance_check(p, [], other_side, CONSTRAINTS)[0] == "ok"
    near_via = {"tracks": [track("B", 118, -50, 118, 50, layer="Bottom Layer")], "vias": []}     # a via is on every layer
    assert bridge.clearance_check(p, [], near_via, CONSTRAINTS)[0] == "fail"


def test_review_blocks_a_proposal_that_runs_over_a_pad():
    j1 = next(o for o in BOARD["obstacles"] if o["net"] and o["net"] != "GND" and o["layer"] == "Top Layer")
    x, y = (j1["box"][0] + j1["box"][2]) / 2, (j1["box"][1] + j1["box"][3]) / 2
    other = next(n for n in BOARD["pads"] if n not in (j1["net"], "GND"))
    p = prop([track(other, x - 100, y, x + 100, y)], nets=[other])
    r = pr.review(p, set(BOARD["pads"]), {}, CONSTRAINTS, CLASSES, BOARD["obstacles"], None)
    assert r["status"] == "blocked" and any("clearance" in t for t in r["problems"])
    assert {c["id"] for c in r["checks"]} == {"HF-WIDTH", "HF-ZONE", "HF-CLEAR", "HF-CLASS"}


# ------------------------------------------------------------ accept list
def test_apply_text_only_carries_copper_for_a_pending_proposal():
    p = prop([track("A", 0, 0, 100, 0, 0.254), track("A", 100, 0, 100, 50, 0.254, layer="Bottom Layer")],
             [{"n": "A", "x": 100, "y": 0, "d": 24, "h": 12}])
    lines = pr.apply_text(p, "pending").split("\r\n")
    assert lines[1:3] == ["id=P-001", "status=pending"]
    assert lines[3] == "trk=A|T|115584886|38955040|116584886|38955040|100000"
    assert lines[4].startswith("trk=A|B|") and lines[5] == "via=A|116584886|38955040|240000|120000"
    for text in (pr.apply_text(p, "blocked"), pr.apply_text(None)):
        assert "trk=" not in text and "via=" not in text
    assert "status=blocked" in pr.apply_text(p, "blocked")


# ------------------------------------------------------------ accepted copper vs hand edits
def keys(*tracks):
    return bridge.free_copper({"tracks": list(tracks)})


def test_accepted_copper_is_not_a_hand_edit():
    t = track("A", 0, 0, 100, 0)
    owners = {}
    ev = bridge.lock_hand_edits(owners, {}, keys(t), "s", 2, {"A": {"keys": keys(t)["A"], "lock": False}})
    assert owners == {} and ev[0]["action"] == "accepted_copper" and ev[0]["who"] == "router"


def test_accept_and_lock_locks():
    t = track("A", 0, 0, 100, 0)
    owners = {}
    bridge.lock_hand_edits(owners, {}, keys(t), "s", 2, {"A": {"keys": keys(t)["A"], "lock": True}})
    assert owners["A"]["state"] == "LOCKED" and owners["A"]["reason"] == "accepted and locked"


def test_extra_hand_copper_on_an_accepted_net_still_locks():
    t, extra = track("A", 0, 0, 100, 0), track("A", 100, 0, 100, 30)
    owners = {}
    ev = bridge.lock_hand_edits(owners, {}, keys(t, extra), "s", 2, {"A": {"keys": keys(t)["A"], "lock": False}})
    assert owners["A"]["state"] == "LOCKED" and ev[0]["action"] == "hand_edit_lock"


def test_undo_of_an_accept_does_not_lock_but_a_partial_delete_does():
    t, u = track("A", 0, 0, 100, 0), track("A", 100, 0, 100, 30)
    acc = {"A": {"keys": keys(t, u)["A"], "lock": False}}
    owners = {}
    ev = bridge.lock_hand_edits(owners, keys(t, u), {}, "s", 3, acc)
    assert owners == {} and ev[0]["action"] == "accepted_copper_removed"
    moved = track("A", 0, 5, 100, 5)
    ev = bridge.lock_hand_edits(owners, keys(t, u), keys(moved, u), "s", 4, acc)       # one track dragged by hand
    assert owners["A"]["state"] == "LOCKED" and ev[0]["action"] == "hand_edit_lock"


# ------------------------------------------------------------ commands end to end
@pytest.fixture
def session(tmp_path, monkeypatch):
    monkeypatch.setattr(cp, "SESSION", tmp_path)
    return tmp_path


def command(session, **cmd):
    with open(session / "commands.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(cmd) + "\n")


def put(session, **extra):
    (session / "board_dump.json").write_text(json.dumps(dump_from_pcb_dump(**extra)), encoding="utf-8")


def test_accept_end_to_end(session):
    put(session)
    p = pr.demo_proposal(BOARD, CONSTRAINTS, CLASSES, "NetD1_A")
    save(session, p)
    state = cp.run_once(session)[0]
    assert state["proposals"][0]["status"] == "pending" and state["owners"]["NetD1_A"] == "PROPOSED"
    assert (session / "apply.hud").read_text(encoding="utf-8").count("trk=") == len(p["tracks"])
    # what the HUD does on Accept: copper on the board, command, dump
    put(session, seq=2, tracks=[dict(t, c=0) for t in p["tracks"]], connections=[{"n": "GND"}] * (sum(cp.connections_per_net(cp.parse_dump(cp.DUMP)["pads"]).values()) - 1))
    command(session, id="H-1", ts="t", cmd="accept", proposal="P-001", lock=False)
    state, _, msgs = cp.run_once(session)
    assert state["proposals"] == [] and state["progress"]["routed"] == 1
    assert state["owners"]["NetD1_A"] == "UNASSIGNED" and state["owner_counts"]["LOCKED"] == 0
    assert any("accepted P-001" in m for m in msgs) and any("accepted copper on the board" in m for m in msgs)
    assert (session / "proposals" / "accepted" / "P-001.json").exists() and not (session / "proposals" / "P-001.json").exists()
    assert "trk=" not in (session / "apply.hud").read_text(encoding="utf-8")
    actions = [json.loads(ln)["action"] for ln in (session / "log.jsonl").read_text(encoding="utf-8").splitlines()]
    assert actions == ["accept", "accepted_copper"]
    # a later hand edit of the same net is still caught
    more = [dict(t, c=0) for t in p["tracks"]] + [track("NetD1_A", 0, 0, 30, 0)]
    put(session, seq=3, tracks=more)
    assert cp.run_once(session)[0]["owners"]["NetD1_A"] == "LOCKED"


def test_accept_and_lock_end_to_end(session):
    put(session)
    p = pr.demo_proposal(BOARD, CONSTRAINTS, CLASSES, "NetD1_A")
    save(session, p)
    cp.run_once(session)
    put(session, seq=2, tracks=[dict(t, c=0) for t in p["tracks"]])
    command(session, id="H-1", ts="t", cmd="accept", proposal="P-001", lock=True)
    state = cp.run_once(session)[0]
    assert state["owners"]["NetD1_A"] == "LOCKED"
    assert json.loads((session / "owners.json").read_text(encoding="utf-8"))["NetD1_A"]["reason"] == "accepted and locked"


def test_reject_files_the_proposal_and_changes_no_owner(session):
    save(session, pr.demo_proposal(BOARD, CONSTRAINTS, CLASSES, "NetD1_A"))
    cp.run_once(session)
    command(session, id="H-1", ts="t", cmd="reject", proposal="P-001", why="too close to D1")
    state, _, msgs = cp.run_once(session)
    assert state["proposals"] == [] and state["owner_counts"]["PROPOSED"] == 0
    assert (session / "proposals" / "rejected" / "P-001.json").exists()
    assert "rejected P-001: too close to D1" in msgs[-1]
    assert not (session / "accepted.json").exists()


def test_accept_of_a_missing_proposal_and_replay_after_restart(session):
    command(session, id="H-1", ts="t", cmd="accept", proposal="P-404", lock=False)
    msgs = cp.run_once(session)[2]
    assert "no proposal P-404" in msgs[0] and not (session / "accepted.json").exists()
    assert cp.run_once(session, seen=0)[2] == []                              # restart: the command is not replayed


def test_blocked_proposal_gives_the_hud_nothing_to_apply(session):
    put(session, tracks=[track("CAN_INT", 0, 0, 50, 0)])                      # hand copper at session start -> LOCKED
    save(session, pr.demo_proposal(BOARD, CONSTRAINTS, CLASSES, "CAN_INT"))
    state = cp.run_once(session)[0]
    text = (session / "apply.hud").read_text(encoding="utf-8")
    assert state["proposals"][0]["status"] == "blocked" and "status=blocked" in text and "trk=" not in text
    assert (session / "preview.hud").read_text(encoding="utf-8").count("seg=") > 0     # still drawable as a ghost


def test_undo_of_accept_and_lock_keeps_the_lock_and_its_reason():
    t = track("A", 0, 0, 100, 0)
    acc = {"A": {"keys": keys(t)["A"], "lock": True}}
    owners = {}
    bridge.lock_hand_edits(owners, {}, keys(t), "s1", 2, acc)
    ev = bridge.lock_hand_edits(owners, keys(t), {}, "s2", 3, acc)
    assert ev[0]["action"] == "accepted_copper_removed" and ev[0]["locked"] is True
    assert owners["A"]["state"] == "LOCKED" and owners["A"]["reason"] == "accepted and locked"


# ------------------------------------------------------------ vias on pads (Bjorn, Nov 30; hard rule Dec 27)
def test_via_in_a_small_pad_blocks_the_proposal():
    p = prop([track("A", 0, 0, 100, 0)], [{"n": "A", "x": 50, "y": 0, "d": 20, "h": 10}], nets=["A"])
    small = pad("A", 40, -15, 60, 15)
    assert bridge.via_in_pad_check(p, [small], CONSTRAINTS)[0] == "fail"
    thermal = pad("A", 0, -60, 100, 60)                          # 2.54 x 3.05 mm: thermal pad, vias wanted there
    assert bridge.via_in_pad_check(p, [thermal], CONSTRAINTS) is None
    beside = pad("A", 70, 20, 90, 40)
    assert bridge.via_in_pad_check(p, [beside], CONSTRAINTS) is None
    r = pr.review(p, {"A"}, {}, CONSTRAINTS, {"A": "SIGNAL"}, [small], None)
    assert r["status"] == "blocked" and "U9-1 (in the pad)" in r["problems"][-1]
    assert [c["status"] for c in r["checks"] if c["id"] == "HF-VIAPAD"] == ["fail"]


def test_via_hole_clipping_a_pad_edge_blocks_too():
    """The old check looked at the via centre only: a centre just outside the pad passed while the hole cut into it.
    Hole 10 mil, so its edge is 5 mil from the centre; the rule asks for 0.10 mm (3.94 mil) between hole and pad."""
    small = pad("A", 40, -15, 60, 15)
    clip = prop([], [{"n": "A", "x": 63, "y": 0, "d": 20, "h": 10}], nets=["A"])       # hole edge 2 mil INSIDE the pad
    assert bridge.via_in_pad_check(clip, [small], CONSTRAINTS)[0] == "fail"
    near = prop([], [{"n": "A", "x": 67, "y": 0, "d": 20, "h": 10}], nets=["A"])       # hole edge 2 mil outside: too close
    assert bridge.via_in_pad_check(near, [small], CONSTRAINTS)[0] == "fail"
    clear = prop([], [{"n": "A", "x": 70, "y": 0, "d": 20, "h": 10}], nets=["A"])      # 5 mil = 0.127 mm: allowed
    assert bridge.via_in_pad_check(clear, [small], CONSTRAINTS) is None


def test_via_in_pad_is_allowed_for_the_parts_the_constraints_name():
    """via_in_pad.allow_parts: the TPS2121 muxes want vias under their power pins (as on the SquidSat EPS)."""
    p = prop([], [{"n": "A", "x": 50, "y": 0, "d": 20, "h": 10}], nets=["A"])
    assert bridge.via_in_pad_check(p, [pad("A", 40, -15, 60, 15, des="U3", name="8")], CONSTRAINTS) is None
    assert bridge.via_in_pad_check(p, [pad("A", 40, -15, 60, 15, des="U6", name="17")], CONSTRAINTS)[0] == "fail"


def test_via_hole_in_a_pad_of_another_side_counts():
    """A via goes through the board: a pad on the bottom is hit just the same."""
    p = prop([], [{"n": "A", "x": 50, "y": 0, "d": 20, "h": 10}], nets=["A"])
    assert bridge.via_in_pad_check(p, [pad("B", 40, -15, 60, 15, layer="Bottom Layer")], CONSTRAINTS)[0] == "fail"


def test_dsn_patch_forbids_vias_on_smd_pads():
    import ses
    dsn = ("(pcb x (structure (layer TopLayer) (rule (width 7.874) (clearance 5))\n        (via \"v\")\n  )"
           " (network (net A (pins U1-1 U2-1))\n  ))")
    text, summary = ses.patch_dsn(dsn, CONSTRAINTS)
    assert "(control (via_at_smd off))" in text and summary["_via_at_smd"] == "off"
    text, _ = ses.patch_dsn(dsn.replace("(rule", "(control (via_at_smd on)) (rule"), CONSTRAINTS)
    assert "(via_at_smd off)" in text and "(via_at_smd on)" not in text


def test_dsn_patch_turns_attach_off_on_every_via_padstack():
    import ses
    dsn = ("(pcb x (structure (layer TopLayer) (rule (width 7.874) (clearance 5))\n"
           "        (via \"Via1_TB\" Via2)\n  )"
           " (library (padstack \"Via1_TB\" (shape (circle TopLayer 20 0 0)) (attach on))"
           " (padstack Via2 (shape (circle TopLayer 24 0 0)))"
           " (padstack \"pad\" (shape (rect TopLayer 0 0 9 9)) (attach on)))"
           " (network (net A (pins U1-1 U2-1))\n  ))")
    text, summary = ses.patch_dsn(dsn, CONSTRAINTS)
    assert summary["_via_padstacks"] == 2
    assert '(padstack "Via1_TB" (shape (circle TopLayer 20 0 0)) (attach off))' in text
    assert "(padstack Via2 (shape (circle TopLayer 24 0 0)) (attach off))" in text
    assert '(padstack "pad" (shape (rect TopLayer 0 0 9 9)) (attach on))' in text      # SMD pad padstacks untouched


def test_altium_joining_collinear_accepted_tracks_is_not_a_hand_edit():
    """Found Nov 29 (HITL 22b): Altium joined two collinear accepted tracks into one; the net was LOCKED as a hand edit."""
    import bridge
    seg = lambda x1, y1, x2, y2: {"n": "DIS_3V3", "l": "Bottom Layer", "x1": x1, "y1": y1, "x2": x2, "y2": y2, "w": 7.88}
    prop = {"tracks": [seg(769.75, 2106.3, 1024.25, 2360.8), seg(1024.25, 2360.8, 1024.25, 2380.55),
                       seg(1024.25, 2388.65, 1024.25, 2380.55), seg(1024.25, 2401.58, 1024.25, 2388.65),
                       seg(1037.18, 2401.58, 1024.25, 2388.65)], "vias": []}
    board = {"tracks": [seg(769.75, 2106.3, 1024.25, 2360.8), seg(1024.25, 2360.8, 1024.25, 2388.65),
                        seg(1024.25, 2401.58, 1024.25, 2388.65), seg(1037.18, 2401.58, 1024.25, 2388.65)]}
    ours = pr.copper_keys(prop)["DIS_3V3"]
    owners = {}
    events = bridge.lock_hand_edits(owners, {}, bridge.free_copper(board), "t", 1, {"DIS_3V3": {"keys": ours}})
    assert [e["action"] for e in events] == ["accepted_copper"] and owners == {}
    # the undo takes the joined track off again: not a hand edit either
    events = bridge.lock_hand_edits(owners, bridge.free_copper(board), {}, "t", 2, {"DIS_3V3": {"keys": ours}})
    assert [e["action"] for e in events] == ["accepted_copper_removed"] and owners == {}
    # a joint with a third track end, or a via, is not joined
    three = bridge.merge_collinear(bridge.free_copper({"tracks": prop["tracks"][2:]})["DIS_3V3"])
    assert len(three) == 3
