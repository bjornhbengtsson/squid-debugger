"""Unit tests for tools/route/copilot.py (no Altium needed).  Run:  python -m pytest tools/route -q"""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import copilot as cp  # noqa: E402

DUMP = """\
C|U1|SOIC8|Top Layer|0|100|100|50|50|150|150
P|U1|1|Top Layer|60|60|0|50|50|70|70|GND
P|U1|2|Top Layer|140|60|0|130|50|150|70|SIG_A
P|U1|3|Top Layer|140|140|0|130|130|150|150|
P|U1|via|Multi Layer|62|62|8|58|58|66|66|GND
B|U1|1|LIB-U1|TESTCHIP
C|R1|0603|Bottom Layer|90|300|100|280|80|320|120
P|R1|1|Bottom Layer|300|90|0|290|80|310|100|SIG_A
P|R1|2|Bottom Layer|300|110|0|290|100|310|120|GND
B|R1|1|CMP-R|10k
C|J1|HDR|Top Layer|0|500|100|480|80|520|120
P|J1|1|Multi Layer|500|100|40|480|80|520|120|GND
B|J1|1|LIB-J|HEADER
T|GND|Top Overlay|90|30|1|2|3|4
"""

CONSTRAINTS = {
    "net_classes": {
        "GND": {"nets": ["GND"]},
        "PAIR": {"diff_pair": ["CAN_H", "CAN_L"]},
        "SIGNAL": {"nets": "default"},
    },
}

PARTS = {
    "parts": {
        "TESTCHIP": {"designators": ["U1"], "use": "Test IC", "datasheet": "https://example.com/u1.pdf",
                     "layout_page": 12, "notes": ["Cap close", "Wide traces"]},
        "HEADER": {"designators": ["J1"], "datasheet": "https://example.com/j1.pdf", "layout_page": None},
        "NOSHEET": {"designators": ["X9"], "use": "Mystery part"},
    },
}


@pytest.fixture
def board(tmp_path):
    p = tmp_path / "pcb_dump.txt"
    p.write_text(DUMP, encoding="latin-1")
    return cp.parse_dump(p)


# ------------------------------------------------------------ dump + progress
def test_parse_dump(board):
    assert set(board["components"]) == {"U1", "R1", "J1"}
    assert board["components"]["R1"] == {"footprint": "0603", "layer": "Bottom Layer", "lib_ref": "CMP-R", "comment": "10k"}
    assert set(board["pads"]) == {"GND", "SIG_A"}          # the pad without a net is skipped
    assert len(board["pads"]["GND"]) == 4


def test_connections_merge_touching_pads(board):
    # GND: U1-1 and its via-in-pad overlap -> 3 groups -> 2 connections. SIG_A: 2 pads -> 1.
    assert cp.connections_per_net(board["pads"]) == {"GND": 2, "SIG_A": 1}


def test_pads_on_opposite_layers_do_not_merge():
    box = (0, 0, 10, 10)
    pads = {"N": [{"des": "A", "pad": "1", "layer": "Top Layer", "box": box},
                  {"des": "B", "pad": "1", "layer": "Bottom Layer", "box": box}]}
    assert cp.connections_per_net(pads) == {"N": 1}


def test_real_dump_matches_altium_drc_count():
    board = cp.parse_dump(cp.DUMP)
    assert sum(cp.connections_per_net(board["pads"]).values()) == 368     # Altium: 369; one less here since the TPS2121 stub vias left the dump (Dec 18)


# ------------------------------------------------------------ state
def test_build_state_fields(board):
    s = cp.build_state(board, CONSTRAINTS, PARTS, heartbeat=7, now=dt.datetime(2026, 11, 29, 12, 0, 0))
    assert s["progress"]["routed"] == 0 and s["progress"]["total"] == 3 and s["progress"]["unrouted"] == 3
    assert s["owners"] == {"GND": "UNASSIGNED", "SIG_A": "UNASSIGNED"}
    assert s["owner_counts"] == {"LOCKED": 0, "PROPOSED": 0, "RELEASED": 0, "UNASSIGNED": 2}
    assert s["mode"] == "assist" and s["heartbeat"] == 7 and s["updated"] == "2026-11-29T12:00:00"
    assert s["net_class"] == {"GND": "GND", "SIG_A": "SIGNAL"}
    assert s["proposals"] == []


def test_checks(board):
    checks = {c["id"]: c for c in cp.build_state(board, CONSTRAINTS, PARTS)["checks"]}
    assert checks["HF-UNROUTED"]["status"] == "fail"
    assert checks["HF-DRC"]["status"] == "na"
    assert checks["CS-NETS"]["status"] == "warn" and "CAN_H" in checks["CS-NETS"]["text"]
    assert checks["PT-DES"]["status"] == "warn" and "X9" in checks["PT-DES"]["text"]
    assert checks["PT-PAGE"]["status"] == "warn"
    assert all(c["status"] in ("ok", "warn", "fail", "na") for c in checks.values())


def test_write_state_is_atomic_and_valid_json(board, tmp_path):
    s = cp.build_state(board, CONSTRAINTS, PARTS)
    path = cp.write_state(s, tmp_path / "sess")
    assert json.loads(path.read_text(encoding="utf-8")) == s
    assert [p.name for p in path.parent.iterdir()] == ["state.json"]       # no .tmp left behind
    s["heartbeat"] = 99
    cp.write_state(s, tmp_path / "sess")                                   # overwrite an existing file
    assert json.loads(path.read_text(encoding="utf-8"))["heartbeat"] == 99


def test_write_atomic_keeps_old_file_if_rename_fails(tmp_path, monkeypatch):
    path = tmp_path / "state.json"
    path.write_text("old", encoding="utf-8")
    monkeypatch.setattr(cp.os, "replace", lambda a, b: (_ for _ in ()).throw(PermissionError()))
    monkeypatch.setattr(cp.time, "sleep", lambda s: None)
    with pytest.raises(PermissionError):
        cp.write_atomic(path, "new", retries=3)
    assert path.read_text(encoding="utf-8") == "old"


# ------------------------------------------------------------ parts lookup
def test_lookup_with_layout_page(board):
    e = cp.lookup_part("U1", cp.parts_by_designator(PARTS), board["components"])
    assert e["part"] == "TESTCHIP" and e["has_datasheet"]
    assert e["layout_url"] == "https://example.com/u1.pdf#page=12" and e["layout_label"] == "Layout p.12"
    assert e["notes"] == ["Cap close", "Wide traces"]


def test_lookup_without_layout_page_has_no_fragment(board):
    e = cp.lookup_part("J1", cp.parts_by_designator(PARTS), board["components"])
    assert e["layout_url"] == "https://example.com/j1.pdf" and "#page" not in e["layout_url"]
    assert e["layout_label"] == "Layout (search)"


def test_lookup_part_not_in_yaml_uses_board_comment(board):
    e = cp.lookup_part("R1", cp.parts_by_designator(PARTS), board["components"])
    assert e["part"] == "10k" and not e["has_datasheet"] and e["datasheet"] == "" and e["layout_url"] == ""


def test_lookup_entry_without_datasheet():
    e = cp.lookup_part("X9", cp.parts_by_designator(PARTS))
    assert e["part"] == "NOSHEET" and not e["has_datasheet"] and e["layout_label"] == ""


def test_lookup_unknown_designator():
    assert cp.lookup_part("ZZ1", {})["part"] == "?"


def test_duplicate_designators():
    assert cp.duplicate_designators({"parts": {"A": {"designators": ["U1", "U2"]}, "B": {"designators": ["U2"]}}}) == ["U2"]


def test_real_parts_yaml_has_no_guessed_pages_or_duplicates():
    _, _, parts = cp.load_inputs()
    assert cp.duplicate_designators(parts) == []
    index = cp.parts_by_designator(parts)
    assert index["U3"]["layout_url"].endswith("tps2121.pdf#page=33")
    assert "#page" not in index["U14"]["layout_url"]


# ------------------------------------------------------------ HUD views
def test_hud_state_text(board):
    s = cp.build_state(board, CONSTRAINTS, PARTS, messages=["a|b"])
    lines = cp.hud_state_text(s).split("\r\n")
    assert lines[0].startswith("#")                        # first line absorbs a BOM that is not understood
    assert "mode=assist" in lines
    assert "progress_text=0 / 3 connections routed (0.0 %)" in lines
    assert f"progress_bar=[{'.' * cp.BAR_CELLS}]" in lines
    assert any(ln.startswith("check=FAIL|") for ln in lines)
    assert "message=a/b" in lines                          # the field separator is removed from free text


def test_hud_parts_text(board):
    rows = {ln.split("|")[0]: ln.split("|") for ln in cp.hud_parts_text(board, PARTS).split("\r\n")[1:] if ln}
    assert set(rows) == {"U1", "R1", "J1", "X9"}
    assert all(len(r) == 9 for r in rows.values())            # + schematic picture, sheet label (empty without constraints)
    assert rows["U1"][4].endswith("#page=12") and rows["U1"][6] == "Cap close ; Wide traces"
    assert rows["R1"][1] == "10k" and rows["R1"][3] == ""


# ------------------------------------------------------------ commands
def test_commands_are_read_once_and_logged(tmp_path):
    f = tmp_path / "commands.jsonl"
    f.write_text('{"id":"H-1","cmd":"pause"}\n{"id":"H-2","cmd":"mode","value":"auto"}\n', encoding="utf-8")
    cmds, seen = cp.read_commands(tmp_path, 0)
    assert [c["cmd"] for c in cmds] == ["pause", "mode"] and seen == 2
    msgs = cp.log_commands(cmds, tmp_path, now=dt.datetime(2026, 11, 29, 12, 0, 0))
    assert len(msgs) == 2 and "mode auto" in msgs[1]
    log = [json.loads(ln) for ln in (tmp_path / "log.jsonl").read_text(encoding="utf-8").splitlines()]
    assert log[1]["command"]["value"] == "auto" and log[0]["action"] == "pause" and log[1]["action"] == "mode"
    with open(f, "a", encoding="utf-8") as fh:
        fh.write('{"id":"H-3","cmd":"ask","text":"why this layer?"}\nnot json\n')
    cmds, seen = cp.read_commands(tmp_path, seen)
    assert [c["cmd"] for c in cmds] == ["ask", "invalid"] and seen == 4


def test_restart_does_not_log_old_commands_again(tmp_path):
    """Found in Altium on Nov 29: stopping and restarting --watch logged H-1..H-3 a second time."""
    f = tmp_path / "commands.jsonl"
    f.write_text('{"id":"H-1","ts":"t1","cmd":"pause"}\n{"id":"H-2","ts":"t2","cmd":"mode","value":"auto"}\n', encoding="utf-8")
    cmds, seen = cp.read_commands(tmp_path, 0)
    assert len(cp.log_commands(cmds, tmp_path)) == 2
    cmds, seen = cp.read_commands(tmp_path, 0)                 # restart: the counter is back at 0
    assert len(cmds) == 2 and cp.log_commands(cmds, tmp_path) == []
    with open(f, "a", encoding="utf-8") as fh:
        fh.write('{"id":"H-3","ts":"t3","cmd":"pause"}\n')     # same command, new id and time: a new request
    cmds, seen = cp.read_commands(tmp_path, 0)
    assert len(cp.log_commands(cmds, tmp_path)) == 1
    assert len((tmp_path / "log.jsonl").read_text(encoding="utf-8").splitlines()) == 3


def test_commands_missing_file_and_ansi_text(tmp_path):
    assert cp.read_commands(tmp_path, 0) == ([], 0)
    (tmp_path / "commands.jsonl").write_bytes('{"cmd":"ask","text":"3.9 µH?"}\r\n'.encode("cp1252"))
    cmds, _ = cp.read_commands(tmp_path, 0)
    assert cmds[0]["text"] == "3.9 µH?"
