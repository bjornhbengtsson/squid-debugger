"""Draft parts list (BOM) for Squid Debugger V1.

    python tools/bom.py            -> writes design/V1_BOM.csv for 2 built boards
    python tools/bom.py --boards 5

The designators, quantities, values and footprints come from the board dump
(tools/altium/pcb_dump.txt, written by DumpV1). The part numbers come from the
table below. The script fails if the table and the board disagree: a part on the
board with no line, a line naming a part that is not on the board, or a value
that differs from the one the line expects.

Status column:
  OK      part number was already in the V0 parts list or design/V1_PARTS_LINKS.md
  CHECK   part number needs a look before ordering (reason is in Notes)
  NO-BUY  on the board but not bought

Prices are rough single-unit guesses, not quotes. DigiKey numbers are copied from
reference/SDSL_Squid_Debugger_V1_BOM.xlsx where that file had them.
"""
import argparse
import csv
import math
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUMP = os.path.join(ROOT, "tools", "altium", "pcb_dump.txt")
OUT = os.path.join(ROOT, "design", "V1_BOM.csv")

YAGEO = "by Yageo RC0805FR-07 naming rule; confirm on the order page"

# kind: P = cheap passive (buy 10 or more), S = small semiconductor (2 spare),
#       I = chip (1 spare), M = power mux (2 spare), X = exact count, N = not bought
# (designators, board value, description, manufacturer, part number, DigiKey no.,
#  kind, status, guessed unit price USD, notes)
LINES = [
    # capacitors
    ("C1 C4 C9 C21 C22 C30 C33 C36 C39 C42-C48", "100nF", "Capacitor 100 nF 50 V X7R 0805",
     "KEMET", "C0805C104J5RACTU", "399-C0805C104J5RACTUCT-ND", "P", "CHECK", 0.10,
     "V0 parts list gave Wurth 885012206095 (0603) for C21/C22, but the footprint on the board is 0805. "
     "C21 is the buck bootstrap capacitor"),
    ("C7 C8", "22pF", "Capacitor 22 pF 50 V C0G 0805, crystal load",
     "KEMET", "C0805C220J5GAC7210", "399-C0805C220J5GAC7210CT-ND", "P", "OK", 0.10, ""),
    ("C2 C3 C6 C23 C24 C26 C28 C29", "1uF", "Capacitor 1 uF 25 V X7R 0805",
     "Samsung", "CL21B105KAFNNNE", "", "P", "CHECK", 0.10,
     "Part number was a suggestion from memory. C23 uses a generic library part of the same rating"),
    ("C25 C27", "1uF 50V", "Capacitor 1 uF 50 V X7R 0805, 12 V inputs",
     "Murata", "GRM21BR71H105KA12L", "", "P", "CHECK", 0.15,
     "Part number was a suggestion from memory"),
    ("C18 C40 C41", "10uF", "Capacitor 10 uF 35 V X7R 1206",
     "TDK", "CGA5L1X7R1V106K160AE", "445-172483-1-ND", "P", "OK", 0.60, ""),
    ("C19 C20 C31 C32 C34 C35 C37 C38", "22uF", "Capacitor 22 uF 10 V X7R 1206",
     "Murata", "GCM31CR71A226KE02K", "490-GCM31CR71A226KE02KCT-ND", "P", "OK", 0.70, ""),
    # diodes, LEDs, FETs
    ("D1-D3", "LED_1206_RED", "LED red 1206",
     "Wurth", "150120SS75000", "", "S", "CHECK", 0.20,
     "732-1206-1-ND was wrong (it is a Wurth inductor); find the number by search"),
    ("D4", "SMBJ5.0A", "TVS diode 5.0 V standoff, SMB (3V3 jack)",
     "Littelfuse", "SMBJ5.0A", "", "S", "OK", 0.45,
     "5.0 V, not SMBJ50A. The library part is named SMBJ13A; the value on the board is right"),
    ("D5-D7", "SMBJ13A", "TVS diode 13 V standoff, SMB (5V, 5V RF and 12V jacks)",
     "Littelfuse", "SMBJ13A", "", "S", "OK", 0.45,
     "13 V, not SMBJ130A. D5, D6 were SMBJ5.0A until Dec 27 (changelog 78)"),
    ("D8-D10", "BAT54C", "Schottky pair, common cathode, SOT-23",
     "Nexperia", "BAT54C,215", "", "S", "OK", 0.15, ""),
    ("D12 D14-D16", "BAT54A", "Schottky pair, common anode, SOT-23",
     "Nexperia", "BAT54A,215", "", "S", "OK", 0.15, ""),
    ("D11 D13", "BZX84-C4V7", "Zener 4.7 V SOT-23",
     "Nexperia", "BZX84-C4V7,215", "", "S", "OK", 0.15, ""),
    ("Q1-Q4", "2N7002-7-F", "N-channel FET 60 V SOT-23",
     "Diodes Inc.", "2N7002-7-F", "", "S", "OK", 0.20, ""),
    # resistors, all 0805 1%
    ("R2 R4 R8 R11 R39 R42 R45 R48", "100", "Resistor 100 ohm 1% 0805",
     "Yageo", "RC0805FR-07100RL", "", "P", "CHECK", 0.03, YAGEO),
    ("R3", "260", "Resistor 261 ohm 1% 0805, fault LED",
     "Yageo", "RC0805FR-07261RL", "311-261CRCT-ND", "P", "OK", 0.03,
     "Schematic says 260; the nearest standard 1% value is 261"),
    ("R5", "576", "Resistor 576 ohm 1% 0805, USB current limit",
     "Yageo", "RC0805FR-07576RL", "311-576CRCT-ND", "P", "OK", 0.03, ""),
    ("R9 R12", "1k", "Resistor 1.00 k 1% 0805",
     "Yageo", "RC0805FR-071KL", "", "P", "CHECK", 0.03, YAGEO),
    ("R60 R63 R67 R71", "1.02k", "Resistor 1.02 k 1% 0805, eFuse current limit",
     "Yageo", "RC0805FR-071K02L", "", "P", "CHECK", 0.03, YAGEO),
    ("R13", "2.00k", "Resistor 2.00 k 1% 0805",
     "Yageo", "RC0805FR-072KL", "", "P", "CHECK", 0.03, YAGEO),
    ("R14", "2.10k", "Resistor 2.10 k 1% 0805",
     "Yageo", "RC0805FR-072K1L", "", "P", "CHECK", 0.03, YAGEO),
    ("R6 R7", "2.2k", "Resistor 2.2 k 1% 0805, UART LEDs",
     "Yageo", "RC0805FR-072K2L", "", "P", "CHECK", 0.03, YAGEO),
    ("R38 R41 R44 R47", "4.7k", "Resistor 4.7 k 1% 0805",
     "Yageo", "RC0805FR-074K7L", "", "P", "CHECK", 0.03, YAGEO),
    ("R23", "8.25k", "Resistor 8.25 k 1% 0805",
     "Yageo", "RC0805FR-078K25L", "", "P", "CHECK", 0.03, YAGEO),
    ("R1 R10 R15 R17 R19 R21 R24 R26 R28 R30 R33 R36", "10k", "Resistor 10.0 k 1% 0805",
     "Yageo", "RC0805FR-0710KL", "311-10.0KCRCT-ND", "P", "OK", 0.03, ""),
    ("R18 R20", "26.1k", "Resistor 26.1 k 1% 0805",
     "Yageo", "RC0805FR-0726K1L", "", "P", "CHECK", 0.03, YAGEO),
    ("R27 R29 R32", "44.2k", "Resistor 44.2 k 1% 0805",
     "Yageo", "RC0805FR-0744K2L", "", "P", "CHECK", 0.03, YAGEO),
    ("R50", "49.9k", "Resistor 49.9 k 1% 0805",
     "Yageo", "RC0805FR-0749K9L", "", "P", "CHECK", 0.03, YAGEO),
    ("R16", "54.9k", "Resistor 54.9 k 1% 0805",
     "Yageo", "RC0805FR-0754K9L", "", "P", "CHECK", 0.03, YAGEO),
    ("R22 R31 R34 R37 R40 R43 R46 R49 R51-R53 R55-R59 R62 R66 R70", "100k",
     "Resistor 100 k 1% 0805", "Yageo", "RC0805FR-07100KL", "", "P", "CHECK", 0.03, YAGEO),
    ("R35", "118k", "Resistor 118 k 1% 0805",
     "Yageo", "RC0805FR-07118KL", "", "P", "CHECK", 0.03, YAGEO),
    ("R25", "150k", "Resistor 150 k 1% 0805",
     "Yageo", "RC0805FR-07150KL", "", "P", "CHECK", 0.03, YAGEO),
    ("R61 R65", "220k", "Resistor 220 k 1% 0805, eFuse enable divider on the 5 V jacks",
     "Yageo", "RC0805FR-07220KL", "", "P", "CHECK", 0.03, YAGEO),
    ("R64 R68", "402k", "Resistor 402 k 1% 0805",
     "Yageo", "RC0805FR-07402KL", "", "P", "CHECK", 0.03, YAGEO),
    ("R54 R69", "470k", "Resistor 470 k 1% 0805",
     "Yageo", "RC0805FR-07470KL", "", "P", "CHECK", 0.03, YAGEO),
    # chips
    ("U1", "RASPBERRY_PI_PICO", "Raspberry Pi Pico module",
     "Raspberry Pi", "SC0915", "2648-SC0915CT-ND", "X", "OK", 4.00, ""),
    ("U2", "TCAN330GDCNR", "CAN transceiver 3.3 V, SOT-23-8",
     "Texas Instruments", "TCAN330GDCNR", "", "I", "CHECK", 2.50,
     "V0 parts list ordered TCAN330DCNR (no G); the schematic and design notes use the G part"),
    ("U3 U5 U7 U8", "TPS2121RUXR", "Power mux, 12-VQFN-HR 2.0 x 2.5 mm",
     "Texas Instruments", "TPS2121RUXR", "296-53410-1-ND", "M", "OK", 2.00,
     "Leadless; needs paste and hot air"),
    ("U4", "MIC2544-1YMM-TR", "USB current limit switch, MSOP-8",
     "Microchip", "MIC2544-1YMM-TR", "MIC2544-1YMM-CT-ND", "I", "OK", 1.50, ""),
    ("U6", "MCP2515", "CAN controller, SOIC-18 wide",
     "Microchip", "MCP2515-I/SO", "MCP2515-I/SO-ND", "I", "OK", 2.20, ""),
    ("U9", "TLV70433DBVR", "LDO 3.3 V, SOT-23-5",
     "Texas Instruments", "TLV70433DBVR", "", "I", "OK", 0.60, ""),
    ("U10", "LM4040BIM3-2.5", "Voltage reference 2.5 V, B grade, SOT-23",
     "Texas Instruments", "LM4040BIM3-2.5/NOPB", "", "I", "OK", 1.00, ""),
    ("U13", "AP63203WU-7", "Buck converter 3.3 V, TSOT-26",
     "Diodes Inc.", "AP63203WU-7", "AP63203WU-7DICT-ND", "I", "OK", 0.80, ""),
    ("U14-U17", "TPS259621DDAR", "eFuse, HSOP-8 with thermal pad",
     "Texas Instruments", "TPS259621DDAR", "", "I", "OK", 1.20,
     "Thermal pad needs paste and hot air"),
    # other
    ("L1", "3.9UH", "Inductor 3.9 uH shielded 3.8 A",
     "Wurth", "744787039", "732-4524-1-ND", "X", "CHECK", 2.00,
     "Datasheet size is 7845, the footprint is WE-PD2SR_7850; check the land pattern"),
    ("Y1", "7M-16.000MAAJ-T", "Crystal 16 MHz, 18 pF, 3.2 x 2.5 mm",
     "TXC", "7M-16.000MAAJ-T", "887-1125-1-ND", "X", "OK", 0.60,
     "Was 7M-16.000MAHL-T, which is not a TXC code (fixed Dec 27). 18 pF load suits C7/C8 = 22 pF. "
     "JLCPCB assembly: YXC X322516MRB4SI (C70562)"),
    ("J1", "", "JST GH 12-position header, SMD",
     "JST", "BM12B-GHS-TBT", "455-BM12B-GHS-TBTCT-ND", "X", "OK", 1.20,
     "Board value is a library ID, so not compared"),
    ("P2", "", "Header 1x2, 2.54 mm, through-hole (UART)",
     "Samtec", "TSW-102-22-G-S", "SAM13032-ND", "X", "CHECK", 0.50,
     "Footprint is named TSW-102-26; V0 parts list ordered TSW-102-22-G-S. Any 1x2 2.54 mm header fits. "
     "Board value is a library ID, so not compared"),
    ("P3 P4", "61300611121", "Header 1x6, 2.54 mm, through-hole",
     "Wurth", "61300611121", "732-5319-ND", "X", "OK", 0.35, ""),
    ("SW1", "219-4MST", "DIP switch, 4 position, SMD",
     "CTS", "219-4MST", "", "X", "OK", 1.30, ""),
    ("TP1-TP5", "575-4", "Banana jack, PCB mount",
     "Keystone", "575-4", "36-575-4-ND", "X", "OK", 0.60, ""),
    # not bought
    ("MH1-MH4", "CCNT-1U-MH1", "Mounting hole", "", "", "", "N", "NO-BUY", 0, "Board feature"),
    ("G***", "LOGO", "Logo artwork", "", "", "", "N", "NO-BUY", 0, "Bottom silkscreen"),
]


def expand(spec):
    """'R51-R53 R55' -> ['R51', 'R52', 'R53', 'R55']"""
    out = []
    for tok in spec.split():
        m = re.fullmatch(r"([A-Z]+)(\d+)-\1(\d+)", tok)
        if m:
            out += [f"{m.group(1)}{n}" for n in range(int(m.group(2)), int(m.group(3)) + 1)]
        else:
            out.append(tok)
    return out


def norm(v):
    """Compare values loosely: '10.0k' = '10K', '100R' = '100', '0.1uF' = '100nF'."""
    v = re.sub(r"[^\x20-\x7e]", "", v).strip().lower().replace(" ", "")
    v = v.replace("0.1uf", "100nf")
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(k?)r?", v)
    if m:
        return f"{float(m.group(1)):g}{m.group(2)}"
    return re.sub(r"(uf|nf|pf)\d+v$", r"\1", v)


def read_board():
    """designator -> (value, footprint, side)"""
    comp, val = {}, {}
    with open(DUMP, encoding="utf-8", errors="replace") as f:
        for line in f:
            p = line.rstrip("\n").split("|")
            if p[0] == "C":
                comp[p[1]] = (p[2], "Bottom" if p[3].startswith("Bottom") else "Top")
            elif p[0] == "B":
                val[p[1]] = p[4] if len(p) > 4 else ""
    return {d: (val.get(d, ""), fp, side) for d, (fp, side) in comp.items()}


def order_qty(kind, per_board, boards):
    need = per_board * boards
    if kind == "N":
        return 0
    if kind == "X":
        return need
    if kind == "P":
        return max(10, int(math.ceil(need * 1.2 / 5.0)) * 5)
    return need + (1 if kind == "I" else 2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--boards", type=int, default=2, help="boards to build (default 2)")
    a = ap.parse_args()

    board = read_board()
    seen, problems, rows = set(), [], []
    for n, (spec, value, desc, mfr, mpn, dk, kind, status, price, notes) in enumerate(LINES, 1):
        des = expand(spec)
        for d in des:
            if d in seen:
                problems.append(f"{d} is on two lines")
            seen.add(d)
            if d not in board:
                problems.append(f"{d} is not on the board")
            elif value and norm(board[d][0]) != norm(value):
                problems.append(f"{d}: board value {board[d][0]!r}, line expects {value!r}")
        on = [board[d] for d in des if d in board]
        fps = sorted({b[1] for b in on})
        sides = sorted({b[2] for b in on})
        qty = len(des)
        oq = order_qty(kind, qty, a.boards)
        rows.append([n, status, spec, qty, desc, mfr, mpn, dk, " / ".join(fps), " + ".join(sides),
                     oq, f"{price:.2f}" if price else "", f"{oq * price:.2f}" if price else "", notes])
    for d in sorted(set(board) - seen):
        problems.append(f"{d} is on the board but on no line")
    if problems:
        raise SystemExit("Parts list does not match the board:\n  " + "\n  ".join(problems))

    with open(OUT, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Line", "Status", "Designators", "Qty per board", "Description", "Manufacturer",
                    "Part number", "DigiKey number", "Footprint on board", "Side",
                    f"Order qty ({a.boards} boards)", "Unit USD (guess)", "Line USD (guess)", "Notes"])
        w.writerows(rows)

    placed = sum(r[3] for r in rows)
    bought = sum(r[3] for r in rows if r[1] != "NO-BUY")
    total = sum(float(r[12]) for r in rows if r[12])
    check = sum(1 for r in rows if r[1] == "CHECK")
    print(f"{len(rows)} lines, {placed} items on the board, {bought} bought per board")
    print(f"{check} lines marked CHECK")
    print(f"guessed order total for {a.boards} boards: ${total:.0f} (not a quote)")
    print("wrote", os.path.relpath(OUT, ROOT))


if __name__ == "__main__":
    main()
