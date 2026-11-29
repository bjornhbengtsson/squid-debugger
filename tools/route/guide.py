"""Routing guidance per component for the HUD (design/ROUTING_HITL.md section 18).

For a selected part the HUD shows, next to the datasheet links:
  - where it is in the schematic (sheet number and name, and the sheet picture to open),
  - what each of its nets is (net class, width, hand-routed or auto-routed),
  - special roles in plain words: decoupling capacitor, differential pair, crystal, switch node, sense line,
    with the recommendation the research settled on and the section of design/ROUTING_RESEARCH.md it comes from.

Everything is derived from files already in the repository: the schematic sheets (hardware/*.SchDoc), the pad
list of the board, and design/routing_constraints.yaml. Nothing here is typed in per part.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

SHEETS = [(1, "DebugBoard"), (2, "DebugBoardMuxes"), (3, "DebugBoardPowerControl"), (4, "DebugBoard3V3Mux"),
          (5, "DebugBoard5VMux"), (6, "DebugBoardLimiters")]

# What the research recommends per kind of net: (label shown in the HUD, recommendation, source section).
# Wording follows design/ROUTING_RESEARCH.md; the widths themselves come from routing_constraints.yaml.
STANDARDS = {
    "GND": ("GROUND", "no tracks: one via to the L2/L3 planes within 0.5 mm of each pad, two for thermal pads and power caps", "RES 5.2, 5.3"),
    "SWITCHER": ("SWITCH NODE / BOOT", "hand-route: shortest, widest copper; keep the SW area small; C21 tight to pins 5/6", "RES 4.1"),
    "CLOCK": ("CRYSTAL", "hand-route on the outer layer, no vias, under 12 mm, GND guard, nothing routed under Y1", "RES 4.4"),
    "POWER_BENCH": ("BENCH POWER", "hand-route short and wide (1.0 mm; 0.5 mm only at fine pins); two vias per layer change", "RES 4.2, 5.1"),
    "POWER_USB": ("USB POWER", "hand-route at 0.6 mm; power vias", "RES 5.1"),
    "POWER_LOGIC": ("LOGIC POWER", "0.3 mm; run it through the decoupling capacitor's pad to the pin", "RES 5.1"),
    "ANALOG_SENSE": ("SENSE / THRESHOLD", "hand-route, under 8 mm, resistor at the pin, away from the switcher", "RES 4.2, 4.3"),
    "MONITOR": ("ADC / STATUS", "high impedance: keep out of the switcher area", "RES 4.3"),
    "CAN_DIFF": ("DIFFERENTIAL PAIR", "hand-route the two lines together: same length, constant gap, at most 3 mm uncoupled", "RES 4.5"),
    "DEBUG": ("DEBUG SIGNAL", "series resistor at the driving end; keep SWCLK away from SWDIO where possible", "RES 7"),
    "SIGNAL": ("SIGNAL", "0.2 mm; 45-degree corners; a GND via beside every via that changes layer", "RES 5.2"),
}
DECOUPLING = ("DECOUPLING CAPACITOR", "tight to the supply pin it serves, smallest loop; GND end straight into the plane "
              "(two vias on supply caps); feed the pin through the capacitor's pad", "RES 4.2, 4.3, 4.5")

_sheet_cache: dict = {"stamp": None, "index": {}}


def sheet_index(hardware: Path = ROOT / "hardware") -> dict[str, tuple[int, str]]:
    """designator -> (sheet number, sheet name), read from the schematic files. Cached until a sheet changes."""
    files = [(n, name, hardware / f"{name}.SchDoc") for n, name in SHEETS]
    stamp = tuple((str(p), p.stat().st_mtime if p.exists() else 0) for _, _, p in files)
    if _sheet_cache["stamp"] == stamp:
        return _sheet_cache["index"]
    index: dict[str, tuple[int, str]] = {}
    try:
        import schnet                                    # tools/schnet.py: reads Altium's binary SchDoc records
        for n, name, path in files:
            if not path.exists():
                continue
            recs = schnet.parse(str(path))
            owners = {i for i, d in enumerate(recs) if d.get("RECORD") == "1"}
            for d in recs:
                if d.get("RECORD") == "34" and d.get("OWNERINDEX") is not None and int(d["OWNERINDEX"]) in owners:
                    des = d.get("TEXT", "")
                    if des and "?" not in des:
                        index.setdefault(des, (n, name))
    except Exception:                                    # a sheet that cannot be read must not stop the HUD
        index = {}
    _sheet_cache.update(stamp=stamp, index=index)
    return index


def sheet_picture(sheet: tuple[int, str] | None, screenshots: Path = ROOT / "screenshots") -> str:
    """Windows path of the sheet's picture (screenshots/V1_sheetN_Name.png), '' when there is none."""
    if not sheet:
        return ""
    path = screenshots / f"V1_sheet{sheet[0]}_{sheet[1]}.png"
    return str(path) if path.exists() else ""


def pins_of(board: dict) -> dict[str, list[tuple[str, str]]]:
    """designator -> [(pad, net)], from the board's pad list (footprint vias have no designator and are skipped)."""
    out: dict[str, list[tuple[str, str]]] = {}
    for net, pads in (board.get("pads") or {}).items():
        for p in pads:
            if p.get("des"):
                out.setdefault(p["des"], []).append((str(p["pad"]), net))
    return out


def _is_power(cls: str) -> bool:
    return cls.startswith("POWER") or cls == "SWITCHER"


def guidance(des: str, pins: list[tuple[str, str]], net_class: dict[str, str], constraints: dict,
             sheet: tuple[int, str] | None = None) -> list[str]:
    """Lines for the HUD's Notes box, most important first. Each special role is named in capitals."""
    classes = constraints.get("net_classes") or {}
    nets = []
    for _, net in pins:
        if net not in nets:
            nets.append(net)
    lines = []
    if sheet:
        lines.append(f"Schematic: sheet {sheet[0]} {sheet[1]}")
    by_class: dict[str, list[str]] = {}
    for net in nets:
        by_class.setdefault(net_class.get(net, "SIGNAL"), []).append(net)
    supply = [n for n in nets if _is_power(net_class.get(n, ""))]
    if des[:1] == "C" and des[1:2].isdigit() and len(nets) == 2 and "GND" in nets and supply:
        label, text, src = DECOUPLING
        lines.append(f"{label} on {supply[0]}: {text} ({src})")
    order = sorted(by_class, key=lambda c: (classes.get(c) or {}).get("priority", 9))
    for cls in order:
        c = classes.get(cls) or {}
        label, text, src = STANDARDS.get(cls, (cls, "", ""))
        names = ", ".join(by_class[cls][:4]) + (" ..." if len(by_class[cls]) > 4 else "")
        width = f"{float(c['width']):.2f} mm" if c.get("width") else "planes"
        if c.get("gap"):
            width += f", gap {float(c['gap']):.2f} mm"
        mode = "hand-routed" if str(c.get("route_mode", "")).startswith("hand") else \
               "planes" if c.get("route_mode") == "planes" else "auto-routed"
        head = f"{label} {names}: " + (mode if width == mode else f"{width}, {mode}")
        lines.append(f"{head}. {text} ({src})" if text else head)
    return lines
