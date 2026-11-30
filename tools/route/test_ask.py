"""Build step 6: Ask and Add rule through Claude (tools/route/ask.py). A fake client stands in for the API."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ask  # noqa: E402
import copilot as cp  # noqa: E402
from test_accept import command, put  # noqa: E402

C = cp.yaml.safe_load(cp.CONSTRAINTS.read_text(encoding="utf-8"))
NETS = set(cp.parse_dump(cp.DUMP)["pads"])


class FakeClient:
    """Records the request; answers with fixed text (or JSON for a rule)."""
    def __init__(self, text, stop="end_turn"):
        self.calls = []
        self.text, self.stop = text, stop
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kw):
        self.calls.append(kw)
        return SimpleNamespace(stop_reason=self.stop, stop_details=None,
                               content=[SimpleNamespace(type="text", text=self.text)])


@pytest.fixture
def session(tmp_path, monkeypatch):
    monkeypatch.setattr(cp, "SESSION", tmp_path)
    put(tmp_path)
    return tmp_path


def use(monkeypatch, client):
    monkeypatch.setattr(ask, "_client", lambda: client)
    return client


def finish():
    if ask._jobs["thread"]:
        ask._jobs["thread"].join(5)


def ask_round(session, seen=0):
    """Two ticks: the one that reads the command and starts the call, and the next. A fast call can finish within
    the first tick, so the messages of both are returned together."""
    state, seen, first = cp.run_once(session, seen=seen)
    finish()
    state, seen, second = cp.run_once(session, seen=seen)
    return state, seen, first + second


# ------------------------------------------------------------ operations
def test_validate_ops():
    good = [{"op": "class_set", "class": "MONITOR", "key": "width", "value": 0.25},
            {"op": "zone_add", "zone": "l1_keepout", "rect_mils": [300, 3600, 900, 4300], "rule": "no ADC"},
            {"op": "class_avoid_zone", "class": "MONITOR", "zone": "l1_keepout"},
            {"op": "net_to_class", "net": "ADC_3V3", "class": "ANALOG_SENSE"},
            {"op": "note", "text": "3 mm from L1 measured edge to edge"}]
    assert ask.validate_ops(good, C, NETS) == []
    bad = [{"op": "class_set", "class": "NOPE", "key": "colour", "value": -1},
           {"op": "zone_add", "zone": "Bad Name", "rect_mils": [5, 5, 1, 1]},
           {"op": "class_avoid_zone", "class": "MONITOR", "zone": "nowhere"},
           {"op": "net_to_class", "net": "NO_NET", "class": "MONITOR"},
           {"op": "delete_everything"}]
    problems = ask.validate_ops(bad, C, NETS)
    assert len(problems) >= 7 and any("unknown operation" in p for p in problems)


def test_apply_ops_and_merge():
    ops = [{"op": "class_set", "class": "MONITOR", "key": "width", "value": 0.25},
           {"op": "zone_add", "zone": "l1_keepout", "rect_mils": [300, 3600, 900, 4300], "rule": "no ADC"},
           {"op": "class_avoid_zone", "class": "MONITOR", "zone": "l1_keepout"},
           {"op": "net_to_class", "net": "ADC_3V3", "class": "ANALOG_SENSE"}]
    c = ask.apply_ops(C, ops)
    assert c["net_classes"]["MONITOR"]["width"] == 0.25 and "l1_keepout" in c["net_classes"]["MONITOR"]["avoid_zones"]
    assert "ADC_3V3" in c["net_classes"]["ANALOG_SENSE"]["nets"] and "ADC_3V3" not in c["net_classes"]["MONITOR"]["nets"]
    assert C["net_classes"]["MONITOR"]["width"] == 0.20                       # the original is untouched
    req = {"version": 3, "requirements": [{"id": "REQ-RT-001", "approved": True, "operations": ops[:1]},
                                          {"id": "REQ-RT-002", "approved": False, "operations": ops[1:]}]}
    m = ask.merged_constraints(C, req)
    assert m["version"] == 3 and m["net_classes"]["MONITOR"]["width"] == 0.25 and "l1_keepout" not in m["zones"]
    assert ask.next_req_id(req) == "REQ-RT-003"


# ------------------------------------------------------------ ask
def test_ask_sends_context_and_question_and_stores_the_answer(session, monkeypatch):
    fake = use(monkeypatch, FakeClient("Bottom, because Top is full near U6 (RES 4.4)."))
    cp.run_once(session)                                                     # a state.json to give as context
    command(session, id="H-1", ts="t", cmd="ask", text="why this layer?", parts=["U6"])
    state, seen, msgs = ask_round(session)
    assert any("asking Claude" in m for m in msgs) and any("answer A-001 ready" in m for m in msgs)
    assert "RES 4.4" in (session / "answers" / "A-001.txt").read_text(encoding="utf-8")
    assert "answer_id=" in (session / "state.hud").read_text(encoding="utf-8-sig") and state["answer_id"]
    req = fake.calls[0]
    assert req["model"] == "claude-opus-5-5" and req["fallbacks"] == "default"
    assert req["betas"] == ["server-side-fallback-2026-07-01"]
    blocks = req["messages"][0]["content"]
    assert blocks[0]["cache_control"] == {"type": "ephemeral"} and "ROUTING RULES" in blocks[0]["text"]
    assert "U6: MCP2515" in blocks[1]["text"] and blocks[-1]["text"] == "QUESTION: why this layer?"


def test_ask_errors_are_reported_not_raised(session, monkeypatch):
    command(session, id="H-1", ts="t", cmd="ask", text="hello")
    msgs = ask_round(session)[2]
    assert any("ask failed: RuntimeError: no Claude API in tests" in m for m in msgs)


def test_refusal_is_shown_as_such(session, monkeypatch):
    use(monkeypatch, FakeClient("", stop="refusal"))
    command(session, id="H-1", ts="t", cmd="ask", text="x")
    ask_round(session)
    assert "declined" in (session / "answers" / "last.txt").read_text(encoding="utf-8")


def test_empty_question_and_one_call_at_a_time(session, monkeypatch):
    assert ask.start("ask", "  ", session, [], C, NETS) == "ask: type something first"
    ask._jobs["thread"] = SimpleNamespace(is_alive=lambda: True)
    assert "still answering" in ask.start("ask", "q", session, [], C, NETS)


# ------------------------------------------------------------ add rule
def rule_reply(ops, summary="ADC dividers kept away from L1"):
    return FakeClient(json.dumps({"summary": summary, "operations": ops}))


def test_rule_draft_approve_bumps_version_and_rechecks(session, monkeypatch):
    sw = C["zones"]["switcher_zone"]["rect_mils"]
    fake = use(monkeypatch, rule_reply([{"op": "class_set", "class": "SIGNAL", "key": "max_vias", "value": 0}]))
    command(session, id="H-1", ts="t", cmd="rule", text="no vias on plain signals")
    state, seen, msgs = ask_round(session)
    assert any("rule draft ready: Approve or Discard" in m for m in msgs) and state["rule_pending"]
    assert fake.calls[0]["output_config"]["format"]["type"] == "json_schema"
    assert "SIGNAL.max_vias = 0" in (session / "answers" / "last.txt").read_text(encoding="utf-8")
    command(session, id="H-2", ts="t", cmd="rule_approve")
    state, seen, msgs = cp.run_once(session, seen=seen)
    assert any("REQ-RT-001 approved (rules version 1)" in m for m in msgs)
    assert state["constraints_version"] == 1 and not state["rule_pending"]
    saved = ask.load_requirements()
    assert saved["requirements"][0]["text"] == "no vias on plain signals" and saved["version"] == 1
    assert cp.load_inputs()[1]["net_classes"]["SIGNAL"]["max_vias"] == 0       # the rule now applies everywhere
    assert sw                                                                # (zones untouched)


def test_rule_with_problems_cannot_be_approved_and_discard_drops_it(session, monkeypatch):
    use(monkeypatch, rule_reply([{"op": "class_set", "class": "NOPE", "key": "width", "value": 1}]))
    command(session, id="H-1", ts="t", cmd="rule", text="make NOPE wide")
    state, seen, msgs = ask_round(session)
    assert any("has problems" in m for m in msgs)
    command(session, id="H-2", ts="t", cmd="rule_approve")
    state, seen, msgs = cp.run_once(session, seen=seen)
    assert any("cannot be approved" in m for m in msgs) and ask.load_requirements()["requirements"] == []
    command(session, id="H-3", ts="t", cmd="rule_discard")
    state, seen, msgs = cp.run_once(session, seen=seen)
    assert any("discarded" in m for m in msgs) and not state["rule_pending"]


def test_key_from_file(tmp_path, monkeypatch):
    f = tmp_path / "anthropic_key.txt"
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert ask.key_from_file(f) is None                    # no file
    f.write_text("\ufeffsk-ant-test\r\n", encoding="utf-8")   # Notepad BOM + CRLF
    assert ask.key_from_file(f) == "sk-ant-test"
    f.write_text("  \n", encoding="utf-8")
    assert ask.key_from_file(f) is None                    # empty file
    f.write_text("sk-ant-test", encoding="utf-8")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "from-env")
    assert ask.key_from_file(f) is None                    # environment wins
