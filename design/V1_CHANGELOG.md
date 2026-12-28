# Squid Debugger V0 → V1: Change Log (for review / presentation)
Running log, newest at the bottom. Each entry gives **what** changed, **why**, and the **alternatives** we considered.
Numbers are backed by `tools/calc_v1.py` and the datasheets cited in `V1_PLAN.md` §8.

---

## 1. Power architecture: the debugger is a pure source (decided Nov 26 2026)
- **What:** J1 power pins only *output* power to the target. The target ORs J1 in at its lowest priority; the
  debugger never accepts power back.
  - One TPS2121 per rail does source select, current limit, reverse blocking and on/off.
  - Rails are OFF by default and enabled by the Pico (GP16–19) or a DIP switch.
- **Why:** real targets (e.g. OBC Rev2) already take stack power on their backplane and mux USB/EPS locally.
  If stack power also came in on J1, a mux's input and output would be the same net, and it would oscillate.
- **Alternatives considered:**
  - *v1 page:* a two-stage mux chain (Stack>PSU, then vs USB). Rejected: no stack input exists on the debugger.
  - *v2 page:* PSU vs USB, then Stack vs that. Rejected for the same reason.
  - *Per-rail output switch as a separate TPS2121 or eFuse (e.g. TPS25947):* rejected in favour of one TPS2121
    per rail, with OV1/OV2 driven high through a diode to switch it off. That's 4 chips instead of 6, and the TPS2121
    datasheet confirms OUT = Hi-Z when both OVx are above VREF.

## 2. V0 audit and clean-up (Nov 26)
- **What (sheet 1):**
  - Deleted U3 (TPS2121), its 8 divider resistors R11–R18, the unwired second TPS2121 and the P1 5V↔5V_RF jumper.
  - Sheet 2 (DebugBoardMuxes) emptied. Untouched V0 backup: `Debugging Board V0 backup 2026-11-26`.
- **Why:** the netlist extraction showed:
  - The mux dividers were wired to the rail instead of the mid-node, which permanently disabled IN1 (5 V) or
    IN2 (3.3 V).
  - The mux outputs drove nothing, and the banana-jack nets never reached the muxes.
  - ILM, SS and ST were left floating.
  - P1 shorted two supply outputs together.
- **Alternatives:** patch the V0 muxes in place. Rejected: nearly every connection was wrong, and the architecture
  changed anyway.

## 3. Net naming convention (Nov 26)
- **What:** `_PSU` = banana input, `_USB` / `+VBUS_PROT` = laptop USB, `_RPI` = Pico 3V3, `_AUX` = always-on
  housekeeping, `_TGT` = switched output on J1/P3. A legend text frame is on sheet 1.
  - Also renamed: CAN_P/N → CAN_H/L, RST → MCU_RESET, +VBUS_O → +VBUS_PROT.
- **Why:** V0 used the same name (`+5V`) for "whatever reaches J1", which hid the unconnected mux outputs. The
  suffix shows which side of the switch a net is on.
- **Alternatives:** `_OUT`, `_J1` or `_DUT` instead of `_TGT`. `_TGT` matches debug-probe convention (VTarget).

## 4. CAN chips moved to the Pico's 3V3 (Nov 26)
- **What:** U2 TCAN330G, U6 MCP2515 and R10 moved from `+3.3V` (J1 pin 1) to `+3V3_RPI`.
- **Why:** in V0 they were only powered when the *target* powered J1. Pico 3V3 out is rated < 300 mA (Pico
  datasheet), and the CAN chips draw only tens of mA.
- **Alternatives:** feed them from +3V3_AUX or +3V3_USB. Rejected: they must share the Pico's I/O voltage domain.

## 5. USB current limit U4: enable polarity fixed and limit lowered (Nov 26)
- **What:**
  - U4 MIC2544-2YMM-TR → **MIC2544-1YMM-TR** (new workspace part CMP-00008-1, same MSOP-8 footprint), rewired.
  - R5 260 Ω → **576 Ω** (I = 230/R ±20 % → 0.40 A typ, 0.32–0.48 A).
- **Why:**
  - The -2 has an **active-low** enable, and EN was tied to VBUS, so the whole USB power path (and +3V3_USB)
    never turned on. This bug went back to the very first V0.
  - USB 2.0 guarantees only 500 mA, and the 0.88 A setting would trip the laptop port, which resets the Pico.
- **Alternatives:**
  - Keep the -2 and tie EN to GND (no BOM change).
  - Use 464 Ω (0.50 A typ, but up to 0.60 A).
  - Keep 260 Ω for USB-3/USB-C-only use (0.88 A).
- **Note:** the 260 Ω values came from the TPS2113A formula in the earliest V0 (I = 500/R), not the MIC2544's.

## 6. U4 input bypass capacitor added (Nov 26)
- **What:** **C23 = 1 µF 25 V X7R-class 0805** on +VBUS at U4 IN. C4 100 nF stays on the output (+VBUS_PROT).
- **Why:** the rewire moved C4 to the output, which left U4's input with no local bypass. That causes ringing
  on current-limit and turn-on edges.
- **Alternatives:** move C4 back to the input (then the output loses its high-frequency bypass). A 10 V 0805 was
  rejected because of DC-bias derating at 5 V.

## 7. Leftover V0 decoupling capacitors reassigned (plan, Nov 26)
- **What:** C2, C3, C5 and C6 were the input caps of the earliest V0's TPS2113A muxes.
  - V1 reuses C2 (5V mux IN1), C3 (5V mux IN2) and C6 (3V3 mux IN1), upgraded to 1 µF 0805.
  - 3 new input caps go on the other inputs (the one on 12 V is rated 50 V).
  - C5 is optional.
- **Alternatives:** delete them all and add new caps (same BOM count, loses traceability).

## 8. Datasheet review (Nov 26)
- TPS2121, AP63203, MIC2544, TCAN330G, MCP2515, TLV70433, LM4040, Pico and RP2040 were checked; details are in
  `V1_PLAN.md` §8.
  - The AP63203 buck already matches its datasheet's recommended L and C values exactly.
- **R3 (fault LED) kept at 260 Ω:** MIC2544 FLG is rated 50 mA abs max, and 11.5 mA is fine.
  - *Alternative:* 1 kΩ for a dimmer LED and less current (not needed).
- **Still to verify:** BAT54A/C pinout, crystal Y1 load capacitance.

## 9. UART LED resistors R6/R7 260 Ω → 2.2 kΩ (DONE Nov 26)
- **Why:** each LED drew ≈5.4 mA straight off UART_TX (the Pico pin) and UART_RX (the **target's** TX pin). The
  RP2040 only guarantees VOH ≥ 2.62 V up to its selected drive (default 4 mA). The LEDs were also lit at idle.
  2.2 kΩ → ≈0.6 mA.
- **Alternatives:**
  - Raise GP8 drive strength to 8 mA in firmware (does not help the target's pin).
  - Drive the LEDs from spare GPIOs GP14/GP15 as firmware activity blinkers.
  - Add a buffer for the LEDs.

## 10. J1 signal protection: series resistors (DONE Nov 26)
- **What:** each resistor sits on the wire between the Pico pin and its port (the Pico-side nets are unnamed):

  | Resistor | Value | Signal | Pico pin |
  |---|---|---|---|
  | R2 | 100 Ω | SWCLK | GP2 |
  | R4 | 100 Ω | SWDIO | GP3 |
  | R8 | 100 Ω | MCU_RESET | GP4 |
  | R9 | **1 kΩ** | SWO | GP5 |
  | R11 | 100 Ω | UART_TX | GP8 |
  | R12 | **1 kΩ** | UART_RX | GP9 |

  - All six are the generic 0805 workspace resistor (CMP-009-00183-1).
  - The UART LEDs (R6/D2, R7/D3) stay on the connector side. Done with R6/R7 = 2.2 kΩ.
  - Note: UART reaches the outside only through P2. J1 has no UART pins.
- **Why:** the RP2040 abs max is V_PIN ≤ IOVDD + 0.5 V. A target powered from the stack, with the debugger's USB
  unplugged, would drive 3.3 V into unpowered RP2040 pins and back-power the Pico through its ESD diodes. The
  resistors cap that fault current at ≈3 mA, and they also damp ringing on the SWD lines.
- **Alternatives:**
  - **Power-off-isolating buffers** (74LVC1T45 / SN74LVC2G125 with Ioff), powered from +3V3_RPI. They go fully
    Hi-Z when the Pico is off, at the cost of 3–4 ICs and direction control for SWDIO.
  - Firmware-only (keep pins Hi-Z until the target rail is seen on the ADC). Doesn't cover an unpowered Pico.
- **Firmware rules that go with it:** drive MCU_RESET open-drain style (low or Hi-Z), and keep the debug pins Hi-Z
  until the target rail is up.

## 11. Project setting: Net Identifier Scope → Global (DONE Nov 26)
- **What:** Project Options → Net Identifier Scope = *Global (Netlabels and ports global)*. The .PrjPcb now has
  `HierarchyMode=3`.
- **Why:** sheet 2 needs Pico signals from sheet 1 (EN_x on GP16–19, ADC_x on GP26–28) by net label alone.
- **Alternatives:** *Hierarchical* (needs sheet symbols and entries; overkill for 2 sheets), or *Flat* (ports only,
  so every crossing would need a port instead of a net label).

## 12. TPS2121RUXR workspace part (DONE Nov 26)
- CMP-019-00076-1 (Integrated Circuits). Symbol pins verified against the datasheet RUX pinout: IN1 7, IN2 2,
  OUT 1/8, CP2 3, OV2 4, OV1 5, PR1 6, ST 9, ILM 10, SS 11, GND 12. This replaces the V0 symbol that was loaded
  from %TEMP%.

## 13. Local backup component library (DONE Nov 26)
- **What:** `Debugging Board V1/Libraries/SquidDebugger_V1/`
  - `SquidDebugger_V1.LibPkg`: 13 SchLib + 12 PcbLib sources, plus a 3D folder.
  - `Project Outputs/SquidDebugger_V1.IntLib`, compiled in Altium. It contains 13 components; every symbol is linked
    to its footprint and its pins are verified with `tools/libpins.py`.
  - Parts: TLV70433DBVR, LM4040BIM3-2.5/NOPB, BAT54C,215, BAT54A,215, BZX84-C4V7,215, 2N7002-7-F, SMBJ13A,
    219-4MST, GCM31CR71A226KE02K, CGA5L1X7R1V106K160AE, CL21B105KAFNNNE, GRM21BR71H105KA12L, MIC2544-1YMM-TR.
  - Sources come from vendor downloads (SnapEDA, SamacSys, Ultra Librarian, Murata/TDK/Samsung). The cap IntLibs
    were unpacked with `tools/intlib_extract.py`.
- **Why:** a backup that doesn't depend on the 365 workspace, and a single file to bulk-upload with the Library Importer.
- **Not included:**
  - TPS2121RUXR: the vendor symbol has stray duplicate pins; the workspace part CMP-019-00076-1 is used instead.
  - SMBJ5.0A: it reuses the SMBJ13A symbol and footprint (change the part number at placement or in the workspace).
- **Alternatives:** create each workspace part one by one in the component editor (slow, and pop-ups block automation),
  or use the SamacSys Library Loader for the `.epw` files.

## 14. Power sheets generated from the plan (Nov 26), staged in `Debugging Board V1/_generated/`
- **What:** `tools/gen_sheet2.py` builds the V1 power circuitry straight from V1_PLAN §3 as two A3 sheets:
  - **PowerPath.SchDoc** (62 parts):
    - Bench inputs: TVS + input caps.
    - Always-on AUX: 3× BAT54C diode-OR, TLV70433, LM4040 2.5 V reference.
    - U3 (3V3) and U5 (5V) muxes, PSU > USB, with priority + hysteresis, OV dividers, the BZX84 PR1 clamp and the
      BAT54A disable.
    - U7 (5V_RF) and U8 (12V) single-input switches.
  - **PowerControl.SchDoc** (28 parts):
    - 4× enable (4.7k DIS pull-up, 2N7002, 100R/100k gate).
    - SW1 DIP force-on.
    - ADC dividers (49.9k/100k, 100k/100k, 470k/100k + 100 nF).
    - New: **100k series resistors from the mux ST pins to the Pico** (limits back-feed to ≤ 27 µA).
  - Style: every pin has a wire stub with a net label (GND power port); blocks are headed.
  - `tools/verify_gen.py` confirms all 90 parts and every pin against the spec, with 0 errors.
- **Why generated:** placing ~90 parts and ~250 connections by GUI was impractical, and the spec can be verified
  before Altium opens it. `tools/schgen.py` reads/writes the SchDoc container byte-exactly. Note: the header `Weight`
  must equal the record count, or Altium silently stops loading partway through.
- **Why two sheets:** all 8 blocks don't fit one A3 at readable size (checked with a layout search).
- **Alternatives:** draw by hand in Altium (hours); one A2 sheet (needs a new title-block template); a smaller font.
- **Notes:** the SMBJ5.0A parts reuse the SMBJ13A symbol with comment "SMBJ5.0A", so swap the part choice before the
  BOM. U7/U8 ST pins go to GND (per TI: "connect to GND if not required").

## 15. Power sheets integrated, in sheet-1 style (DONE Nov 26)
- **What:**
  - **Sheet 2** `DebugBoardMuxes.SchDoc` = Power Path, 62 parts.
  - **Sheet 3** `DebugBoardPowerControl.SchDoc` = Power Control, 28 parts.
  - Styled like sheet 1:
    - Sections boxed with heavy frame lines and big Times-24 headings: AUX Supply & 2.5V Reference, 3V3 Power Mux,
      5V Power Mux, 12V Switch, Bench Inputs, 5V RF Switch, Rail Enable, Rail Monitors.
    - Rails use power-port symbols; signals use yellow ports; GND uses ground symbols.
  - **Sheet 1:** 9 new ports on the Pico: GP16–19 → EN_3V3/5V/5VRF/12V, GP26–28 → ADC_3V3/5V/12V,
    GP14/15 → PICO_ST_3V3/5V.
  - **Project:** sheet 3 added, Allow Ports to Name Nets = ON. New ports are type Unspecified (avoids Output vs
    Bidirectional errors).
  - Backups: `_generated/DebugBoard_backup_before_pico_ports.SchDoc`,
    `_generated/DebugBoardMuxes_backup_placeholders.SchDoc`.
- **Verified:** `tools/verify_gen.py` checks all 90 parts and every pin (0 errors). In Altium, Validate PCB Project
  shows no unconnected pins on the new sheets.
  - Remaining errors are expected pin-type complaints: OUT1/OUT8 on one net, and U7/U8 ST tied to GND per TI.
  - Older sheet-1 items remain: CAN ports (bidirectional), the CAN_H/L differential-pair directive, and MCP2515
    TXnRTS left open.
  - **The TCAN330 library symbol has TXD/RXD electrical types swapped** (wiring is correct; ERC complains).
- **Alternatives:** net labels instead of ports (the first generated version; less like sheet 1). One A2 sheet.

## 16. TCAN330 (U2) TXD/RXD pin types corrected (DONE Nov 26)
- **What:** on U2, pin 1 TXD changed from Output to **Input**, and pin 4 RXD from Input to **Output**, matching the
  TCAN33x datasheet (TXD = CAN transmit data input, RXD = receive data output). Wiring is unchanged: CAN_TX =
  U6.TXCAN → U2.TXD, CAN_RX = U2.RXD → U6.RXCAN.
  - Effect on validation: the "CAN_TX multiple Output Pins" and "CAN_RX floating input pins" errors are gone.
  - Backup: `_generated/DebugBoard_backup_before_tcan_fix.SchDoc`.
- **Caveat:** this is a fix on the placed U2 only. The workspace component **CMP-031-00060-1** still has the swap, so
  "Update from Libraries" would bring it back. Fix it in the workspace: edit the component's symbol, set the pin types,
  then release.
- **Alternatives:** fix the workspace part first and update U2 from it (permanent, needs the editor), or suppress
  the ERC messages (hides the real library bug).

## 17. Sheet-1 CAN ports set to Unspecified (DONE Nov 26)
- **What:** all 30 CAN_* ports (14 nets) on sheet 1 changed from Bidirectional to Unspecified, matching the new power
  ports. Connections are unchanged (checked with schnet.py).
  - Backup: `_generated/DebugBoard_backup_before_port_types.SchDoc`.
- **Effect:** Validate errors 16 → 11. The five "Output Pin and Bidirectional Port" errors (CAN_INT, CAN_OSC_2,
  CAN_RX, CAN_SPI_MISO, CAN_TX) are gone.
  - Remaining errors are all expected: TPS2121 OUT1/OUT8 on one net (×4) and U7/U8 ST on GND (×2).
  - Also remaining: CAN_H/L differential-pair directive without a negative-net pairing, and MCP2515 TXnRTS left open
    (internal pull-ups).
- **Left as-is:** the SWD/UART ports (MCU_RESET, SWCLK, SWDIO, SWO, UART_RX/TX) are still Bidirectional and raise no
  errors.
- **Alternatives:** loosen the Connection Matrix in Project Options (hides the check for the whole project).

## 18. Sheet 1 reorganized into boxed sections (DONE Nov 26)
- **What:** every section on sheet 1 is now boxed (sheet-1 heavy frame lines, Times-24 headings).
  - Top-right row: **Squid Standard Debug Port | Banana Jacks | Mounting Holes**.
  - **UART LEDs and Headers** sits above the title block.
  - **Supply Decoupling** is a new box holding C2/C3/C5/C6 (the loose caps), now in one row.
  - **2.54mm Header Breakout** is re-centred in a widened box.
  - Pico, CAN, VBUS limit and buck are unchanged.
  - The NET SUFFIX CONVENTION text frame was removed (the convention lives in V1_PLAN/CHANGELOG #3).
- **How:** `tools/organize_sheet1.py` moves each section as a group, with all shifts snapped to the 100-mil grid.
  `tools/compare_nets.py` confirms connectivity is identical: 50 parts, 42 named + 27 unnamed nets, 0 differences.
  - An earlier attempt with fractional shifts broke the UART connections. The compare caught it before install.
- **Backups:** `_generated/DebugBoard_backup_before_organize.SchDoc`, plus a full project copy in
  `Altium/Debugging Board V1 backup <date_time>/`.
- **Alternatives:** keep the note (now redundant); move C2/C3/C6 to sheet 2 beside their muxes (the plan's
  original idea; better for the PCB, but more churn on the generated sheet).

## 19. Leftover decoupling caps moved to their muxes; C5 removed (DONE Nov 26)
- **What:**
  - **C2** (+5V_PSU → U5 IN1), **C3** (+VBUS_PROT → U5 IN2) and **C6** (+3V3_PSU → U3 IN1) moved from sheet 1 into their
    mux boxes on sheet 2. They're now **1 µF 25 V X7R 0805 (CL21B105KAFNNNE)**, matching every other mux input cap,
    and replace the old generic 100 nF 1210. The designators are kept, so the PCB sees them as the same parts.
  - **Consistent rule:** every TPS2121 IN pin has one 1 µF cap inside its own mux box:
    - C6/C26 on U3, C2/C3 on U5, C24 on U7, and C25 (50 V) on U8.
    - The Bench Inputs box now holds only the TVS diodes.
  - **C5 deleted.** +3V3_RPI already has C1 at the TCAN330 VCC, C9 at the MCP2515 VDD, and the Pico's on-board output caps.
  - Sheet 1: the Supply Decoupling box was removed and merged into the USB Buck Converter box, with content re-centred.
- **Verified:**
  - Sheet 1 compare: the only differences are the removed C2/C3/C5/C6 pins.
  - Sheets 2/3 verify: 93/93 parts, 0 errors.
  - No duplicate designators across all 139 parts.
  - The files on disk byte-match the verified versions.
- **Backups:** `_generated/*_backup_before_cap_move.SchDoc` and `Altium/Debugging Board V1 backup 2026-11-26_1427/`.
- **Alternatives:** keep C5 as extra bulk on +3V3_RPI (harmless but redundant); keep the input caps in the Bench Inputs
  box (it's more natural for the PCB to place each one at its IN pin).

## 20. TRIAL: 3V3 Power Mux redrawn in "wired" style on its own sheet (Nov 26, approved)
- **What:** U3 and its 16 parts are drawn the conventional way.
  - Real wires run from the pins, and parts hang off the lines (input caps under the IN rails, divider stacks
    rail → R → node → R → GND, output caps under the OUT rail).
  - Rails use power-port symbols; only sheet-crossing signals (ST_3V3, DIS_3V3) use ports; there are no wire crossings.
  - Internal nodes keep small net labels (OV1_3V3, OV2_3V3, PR1_3V3, ILM_3V3, SS_3V3).
  - New sheet 4 `hardware/DebugBoard3V3Mux.SchDoc`; sheet 2 keeps the other power blocks.
  - Tools: `tools/wired.py` (part rotation, wiring, auto-junctions); layout in `gen_sheet2.py: wired_mux_3v3()`.
  - D12/D14: the BAT54A's two cathodes are swapped (K1 = OV2, K2 = OV1). They're identical diodes; the swap avoids a
    wire crossing.
- **Verified:** 93/93 parts, every pin on its spec net (`verify_gen.py`), 0 errors.
- **Alternatives:** keep the label-per-pin style (compact, but hard to follow); one A2 sheet for all four muxes.

## 21. All power blocks redrawn in "wired" style; power path split over sheets 2–5 (DONE Nov 26)
- **What:** after the 3V3 trial (#20) was approved, every generated block now uses the same wired style.
  - **Sheet 2** `DebugBoardMuxes`: Bench Inputs (TVS), AUX & 2.5V Reference, 5V RF Switch U7, 12V Switch U8.
  - **Sheet 3** `DebugBoardPowerControl`: Rail Enable (4× 2N7002 + DIP SW1), Rail Monitors (ADC dividers, ST taps).
  - **Sheet 4** `DebugBoard3V3Mux`: U3. **Sheet 5** `DebugBoard5VMux` (new): U5, drawn exactly like U3.
  - Single-input switches (U7/U8): the unused IN2/OV2/CP2/PR1 pins get short GND stubs, and ST is tied to the GND pin.
  - The layouts live in `tools/wired_blocks.py`, and `tools/wired.py` is the shared drawing engine.
  - Grid: the generated sheets came from a 1 mm template, so Altium flagged every part "Off grid". They now use
    sheet 1's grid (50 mil snap, 100 mil visible, mils), and block origins snap to 100 mil.
    Result: **0 off-grid warnings on sheets 2–5**, and 404 → 94 Validate messages.
  - Label and port positions adjusted so no text overlaps a part, wire or another label.
- **Verified:**
  - `verify_gen.py`: 93/93 parts, every pin on its spec net, 0 errors.
  - Altium Validate: the same 11 known errors as before. These are TPS OUT1/OUT8 on one net, ST tied to GND on U7/U8,
    the CAN_H/L differential-pair warning, and the unconnected MCP2515 pins U6-4/5/6.
- **Alternatives:**
  - one A2 sheet holding all four muxes (everything in one view, but awkward to print and to read on screen);
  - keep the label-per-pin style (compact, but the circuit can't be followed by eye);
  - put each single-input switch on its own sheet too (consistent, but 2 near-empty sheets).

## 22. Sheet 1 redrawn in the wired style; off-grid ports fixed (DONE Nov 26)
- **What:**
  - Sheet 1 is now generated (`tools/gen_sheet1.py`) in the same style as sheets 2–5. It has the same 10 blocks,
    with real wires inside each block, and ports only for signals that leave a block.
  - The frozen hand capture (`tools/templates/sheet1_source.SchDoc`) is the source, and every part is reused as its own
    template, so footprints, parameters and designators are unchanged.
  - **New layout (ANSI B):** Pico / CAN Transceiver / CAN Controller in the left column. Debug Port, Banana Jacks and
    Mounting Holes on top. VBUS Current Limit and UART in the middle. Buck converter, then Header Breakout, at the bottom.
  - **Series resistors** R2/R4/R8/R9 now sit next to J1, and R11/R12 next to P2.
    - Their Pico-side nodes, unnamed before, are now `PICO_SWCLK`, `PICO_SWDIO`, `PICO_MCU_RESET`, `PICO_SWO`,
      `PICO_UART_TX` and `PICO_UART_RX`. The connector-side nets keep their names.
    - This lets the Pico block be a clean pin-to-port symbol, and the UART LED taps sit on a wired TX/RX line.
  - **Crystal:** Y1 is turned 180° below the OSC pins, so OSC1/OSC2 reach it without crossing.
  - **No-ERC** markers on all unused pins (Pico GP0/1/22, RUN, VSYS, 3V3_EN, ADC_VREF; MCP2515 TXnRTS/RXnBF/CLKOUT;
    MIC2544 NC). Before, the MCP2515 TXnRTS pins had dangling wires, which gave 3 "floating input" errors.
  - The **CAN differential-pair directive** was dropped. Altium needs `_P`/`_N` net names for a pair, so with
    CAN_H/CAN_L it only produced 2 errors. Define the pair in the PCB (Differential Pair Editor) instead.
  - The stale "5V Input" text was dropped; the ILIM note is kept.
  - The 12 off-grid ports are gone, because every object is regenerated on the 100-mil grid.
- **Verified:**
  - `verify_sheet1.py`: 46/46 parts, all 69 nets have identical pins and names (except the 6 renames above), 0 errors.
  - Altium Validate: **6 errors** (was 11), all the known TPS2121 ones (OUT1/OUT8 on one net, ST tied to GND on U7/U8).
    No off-grid warnings on any sheet.
- **Caught on the way:** Altium joins a net label only to net labels and a port only to ports. P4's SWD pins at first
  had ports while J1's wires had labels, which split 4 nets. They now use labels, and the verifier flags this case.
- **Backup:** `_backup/DebugBoard_before_wired_20261126_1523.SchDoc` (local, gitignored) and the source template.
- **Alternatives:**
  - keep the series resistors at the Pico pins (they'd need a fan-out of jogged wires at 100-mil pin pitch);
  - one big wired drawing with no ports between blocks (it'd be a tangle across the Pico's 40 pins);
  - keep CAN_OSC as labels (it'd be simpler, but you couldn't follow the line).

## 23. PCB: layout chosen, V1 parts imported and placed (DONE Nov 27, not routed)
- **What:**
  - Three layout options were sketched and scored (`design/V1_LAYOUT.md`). **Option A, "V0 classic, two-sided"** won
    (400 / 500): same 61 x 100 mm outline, same four M3 holes, Pico / jacks / J1 where V0 had them.
  - Stack-up confirmed as SIG / GND / GND / SIG, 1.6 mm, standard 7628 build. The numbers are in `V1_LAYOUT.md` section 4.
    **They are not yet entered in the Layer Stack Manager.**
  - V1 schematic imported into `hardware/DebugBoard.PcbDoc` (ECO): 139 components, V0 routing and pours removed.
  - All 139 parts placed by script (`tools/pcb_place.py` -> `tools/altium/place_v1.pas`). The four power switches sit
    beside their jacks. Dividers, rail enables and ADC dividers are on the bottom side.
  - The four corner jacks moved 2.7 mm outward so a TVS fits beside each. The GND jack moved up 5.4 mm to make room for
    the DIP switch.
- **Fixed on the way:**
  - Q1-Q4 (2N7002) pointed at a footprint path from a vendor converter (`C:\altium-converter\...`), so the ECO
    reported "Footprint Not Found". The path was removed from sheet 3 (and `tools/schgen.py` now strips it), and
    `SOT103P240X110-3N.PcbLib` was added to the project. The compiled IntLib is missing that footprint.
  - L1's footprint origin is about 1.9 m from its pads. The script places it by bounding box.
- **Verified:** `python tools/pcb_check.py` -> 139 / 139 on the board, all at the table position. Sheet 3 nets unchanged.
- **Not verified:** DRC has not been run. Component rotations for the TPS2121s are not yet tuned to their pinout.
- **Alternatives:** B "power spine" (jacks in one column, 390 / 500); C "wide single-sided" (375 / 500, breaks the outline).

## 24. PCB placement redone from real geometry; silkscreen, stack-up and DRC (DONE Nov 27, not routed)
- **What:**
  - The placement now uses Altium's real footprint boxes and pads (`DumpV1` -> `tools/altium/pcb_dump.txt`), not
    estimated sizes. Every part keeps >= 0.25 mm to its neighbours.
  - **Centre rearranged:** U6 and the GND jack sit side by side under the Pico, SW1 is raised, the CAN transceiver is
    left of SW1. The real SW1, U6 and jack do not fit in one column; in entry 23 the jack pad overlapped SW1's pads.
  - **TPS2121 blocks** are arranged around the IC's pinout (bypass caps at the IN pins, output caps at the OUT pins).
  - **Designators:** all 139 are 0.8 mm / 0.15 mm stroke, beside their part, off pads, holes and vias, inside the board.
  - **Layer stack** entered: 0.035 / 0.21 / 0.0175 / 1.065 / 0.0175 / 0.21 / 0.035 mm (SIG / GND / GND / SIG, 1.59 mm).
  - V0 bottom-side artwork kept; halftone dots removed only under bottom pads and text. Title text now says V1.
- **DRC:** 376 violations = 320 un-routed nets (expected) + 56 inside vendor footprints (16 TPS2121 vias x 3 rules,
  8 SOIC mask slivers). Clearance, shorts, component clearance and silkscreen rules are clean.
- **Found by DRC and fixed:** 6 shorts (bottom resistors on TPS2121 through vias; footprint vias without nets),
  parts on the P3/P4 pin labels, U6 too close to a Pico pad, an off-board placement room.
- **J1 pin 1 is on the right**, so +3V3_TGT and +12V_TGT must cross on the bottom layer under SW1. The layout
  keeps that channel free.
- **Verified:** `pcb_check.py` errors = 0 (positions, spacing, designators, stack read back from the saved file).
- **Alternatives:**
  - keep the GND jack on the centre line and move U6 to the bottom side (breaks the low-profile bottom rule);
  - 0.6 mm designators (fits tighter, but below the usual 0.8 mm legibility minimum);
  - delete the V0 bottom artwork entirely (cleaner silk, loses the V0 look).

## 25. Board lengthened to 61 x 107 mm; GND jack back on the centre line (DONE Nov 27, not routed)
- **What:**
  - Board outline is 7 mm longer (61 x 107 mm). The top mounting holes moved with the edge: pattern 51 x 97 mm.
  - GND jack TP5 is on the centre line again (SW1, jack, CAN controller in one column, as V0). The crystal sits at
    U6's lower right; C9 and R10 at its left.
  - Pico, +3V3 and +5V jacks, buck and VBUS limiter moved up 7 mm. UART stays in its V0 silk frame.
  - TPS2121 footprint vias enlarged on the board from 0.2 / 0.4 mm to 0.25 / 0.52 mm. The hole-size and annular-ring
    violations are gone.
  - Clarke quote removed from the bottom silk. Title now reads "Squid Debugger V1 / By: Bjorn Bengtsson and Alex Jaber".
- **Why:** the user wanted the GND jack where V0 had it. The real parts need 37 mm in that column; V0 has 35 mm.
- **DRC:** 344 = 320 un-routed nets + 16 net antennae (TPS2121 vias, clear when routed) + 8 SOIC mask slivers on U6.
- **Verified:** `pcb_check.py` errors = 0. Images: `screenshots/V1_pcb_top.jpg`, `V1_pcb_bottom.jpg`, `V1_pcb_placement_plan.png`.
- **Watch:** the hole pattern differs from V0 (97 mm instead of 90 mm). Confirm it against the flight stack mounts.
- **Alternatives:** keep 100 mm with the jack beside U6 (entry 24); move U6 to the bottom side; a smaller DIP switch.

## 26. Board shape fixed to the 107 mm outline; 3D models attached (DONE Nov 27, not routed)
- **What:**
  - Entry 25 moved the outline but not the board region, so the solid board still ended at 100 mm and the top holes
    hung off it. `RegionV1` rebuilds the region from the outline. The saved file now has both at 107 mm.
  - 17 parts had no 3D body: SW1, C31/C32/C34/C35/C37/C38, D8-D16, U10. Their STEP files were already in
    `hardware/Libraries/SquidDebugger_V1/3D`; `PlaceV1` now attaches them. Only MH1-MH4 and the logo have no body.
  - SW1's STEP file is modelled lying on its side. `TurnSW1` rotates it 90 degrees about X.
  - `ViewFront` / `ViewBack` / `ViewBoth` show one side of the board at a time.
- **Verified:** `pcb_check.py` errors = 0; DRC unchanged (320 un-routed, 16 antennae, 8 SOIC mask slivers).
- **Not verified:** SW1's model height above the board (it looks right from the top and no longer pokes through the bottom).
- **Note:** the models are attached to the parts on the board, not to the library footprints. *Update From PCB
  Libraries* would drop them; re-run `PlaceV1` (and `TurnSW1`) afterwards.

## 27. Board 61 x 110 mm; mantis artwork restored; 3D models seated properly (DONE Nov 27, not routed)
- **What:**
  - Board lengthened 3 mm more (61 x 110 mm, holes 51 x 100 mm) so the "GND" label sits directly under the GND jack.
  - The praying-mantis artwork on the bottom silk is V0's original again (4018 silk regions copied from the V0 board
    file, `ArtV1`). Earlier passes had cut large squares out of it. Now only small windows are opened: under
    bottom-side pads, round through-hole pads, designators and the title text.
  - 3D models corrected. SW1 and the Nexperia SOT-23 models (D8-D16) are drawn with Y as height, so they are turned
    about X by 90 degrees and moved in Z so the legs sit on the pads (the SOT-23 model sits 1.16 mm above its own origin). U10's TI model was already flat. Each model is
    centred on its part's pads with the rotation applied first.
- **Why the first attempt was wrong:** the models were centred before being turned, and Altium does not update a
  body's outline when the model is turned afterwards. A second attempt had the SOT-23s legs-up (turned 270 instead of 90);
  the final state was checked in a tilted 3D view from both sides: legs down, on the pads.
- **Verified:** `pcb_check.py` errors = 0; DRC = 320 un-routed nets + 16 net antennae + 8 SOIC mask slivers.
- **Alternatives:** shrink the GND label instead of lengthening the board; regenerate the artwork from a picture
  (the V0 regions are exact, so they were copied instead).

## 28. Lesson logged: 3D models placed upside down; safeguards added (DONE Nov 27)
- **What went wrong:** the nine SOT-23 diodes (D8-D16) and SW1 were shown wrong in 3D three times before they were right.
  1. First they stood on edge: the vendor STEP files use Y as the height axis and I attached them unturned.
  2. Then SW1 floated 5 mm up and sat off its pads: I turned the model after centring it, and Altium does not
     update a body's outline when its model is turned later.
  3. Then the diodes were legs-up: I picked the turn direction from a straight-down view, where this model's black
     underside looked like a normal package top.
- **Why the checks missed it:** every automatic check looked at outline boxes. A box is the same upside down.
  The board's electrical data was never wrong; only the 3D display was.
- **Safeguards now in the tools:**
  - **Sign-off list.** `VERIFIED` in `tools/pcb_place.py` names each STEP file with how and when it was looked at.
    A model that is not on the list makes `pcb_check.py` fail. The rule for getting on the list: view it in a
    **tilted** 3D view from the side the part is on, and see the legs pointing down onto the pads.
  - **Seat check.** `DumpV1` now measures each model's real lowest and highest point, and `pcb_check.py` fails if the
    lowest point is more than 0.15 mm above or below the board. This catches floating and sunk models.
  - **Body count.** `pcb_check.py` fails if a part has no 3D model (mounting holes excepted) or more than one.
  - **Order of operations** is fixed in `Body3D`: turn first, then add, then centre on the pads.
- **What the seat check cannot do:** it cannot tell which way up a model is. That is why the sign-off list exists.
- **Measured:** SW1 -0.25..4.02 mm (lift 0.25), SOT-23 diodes 1.16..2.11 mm (lift -1.16), 22 uF caps 0..1.8 mm,
  U10 0..1.01 mm. All seat within 0.01 mm of the board.

## 29. A 0.9 A current limiter per bench rail (DONE Nov 27, placed, not routed)
- **What:** each bench rail now passes its own eFuse between the jack and its TPS2121:
  U14 (3V3), U15 (5V), U16 (5V RF), U17 (12V), all **TPS259621DDAR**. New nets `+3V3_LIM`, `+5V_LIM`, `+5V_RF_LIM`,
  `+12V_LIM` feed IN1 of the muxes. 22 new parts (4 eFuses, C45–C48, R58–R71) on a new sheet 6
  `DebugBoardLimiters.SchDoc`. Total 161 parts. On the PCB they sit on the bottom side beside their jacks.
- **Why:** J1 contacts are rated 1 A. The docs said the TPS2121's limit protects the connector, and that was wrong:
  100 kΩ on ILM is already that chip's *lowest* setting, 1.24 A typical and up to 1.65 A. A shorted target could
  carry 1.65 A through a 1 A contact. Found while reviewing the chat notes of Nov 26.
- **Numbers:** I_LIM = 903 / R_ILM + 0.0112 A. R_ILM = 1.02 kΩ → 0.90 A typical, 0.83–0.97 A with tolerances, so
  always under 1 A. EN/UVLO needs a divider (7 V pin maximum): 100 k / 100 k turns the 3V3 and 5 V rails on above
  2.40 V; 470 k / 100 k turns 12 V on above 6.84 V. OVCSEL straps the output clamp: GND = 3.8 V, 402 kΩ = 5.7 V,
  open = 13.8 V. Cost: 80 mV extra drop at 0.9 A (0.13 V jack to J1 in total).
- **Kept as is:** PR1 and OV1 dividers, the TVS diodes and the AUX diode-OR still sense the jack side, so every
  threshold in sections 2.3 and 2.4 of the docs is unchanged. The TPS2121 limit stays as a backstop.
- **Alternatives considered:**
  1. *One limiter for all four rails:* cheaper, but one rail's fault would cut the other three, and four rails at
     different voltages cannot share one switch.
  2. *Rely on the bench supply's current limit:* free, but it depends on the user setting it every time.
  3. *Polyfuses (PTC):* cheap and tiny, but they trip at 2× their rating after seconds, far too slow and loose for a
     1 A contact.
  4. *A different mux with a lower limit range:* would mean redoing the verified TPS2121 design.
  5. *TPS25940 / TPS2595 family eFuses:* similar; the TPS25962 was chosen for its 19 V range (covers 12 V), a
     pin-selected clamp that matches all three voltages, and a hand-solderable SOIC-8.
- **Known side effects:** the eFuses are 1.7 mm tall, so the bottom-side height rule went from 1.3 to 1.75 mm.
  FLT is not wired to the Pico (firmware detects a limited rail by its low ADC reading). D7's 21.5 V full-pulse clamp
  is 0.5 V above the eFuse's 21 V maximum (realistic hot-plug spikes clamp at 16–17 V); SMBJ12A is noted as an option.
- **Tooling lesson:** the footprint was created by script (`MakeDDA8`) and came out with its pads 50 000 mil from
  its reference point. Placing it sent the four parts 2.5 m off the board, and their designators to the edge of
  Altium's coordinate range, where text boxes turn into garbage. `FixDDA` now moves the pads onto the reference
  point and brings the designators back. `pcb_check.py` caught all of it ("not at table position", "2536 mm from its
  part") before anything was saved as final.
- **Docs changed with it:** new section 2.9 (limiter) and 2.10 (USB budget), a TVS check per diode, a per-line
  back-feed table that replaces the blanket "≤ 71 µA" claim, a "Target design requirement" list for the port, a
  bench procedure (docs/07), and SVG copies of the Mermaid diagrams (the GitHub mobile app shows Mermaid as code).
- **Verified:** `verify_gen.py` 115/115, errors = 0; `verify_sheet1.py` 46/46; `pcb_check.py` errors = 0 (161 parts,
  161 designators); DRC = 369 un-routed + 16 net antennae + 8 SOIC mask slivers, nothing else.

## 30. Praying-mantis artwork removed from the bottom silkscreen (DONE Nov 27)
- **What:** all 2864 free silk regions on the bottom overlay are deleted (`ArtOff` script). The title text
  ("Squid Debugger V1 / By: Bjorn Bengtsson and Alex Jaber") and the SDSL logo stay.
- **Why:** Bjorn asked for it; new artwork (mantis + ladybug halftone) will replace it once everything else is done.
- **Undo:** `ArtV1` copies the V0 artwork back from `_backup/DebugBoard_V0.PcbDoc`, then `PlaceV1` re-opens the
  windows under pads and designators.
- **Alternatives:** keep the V0 artwork until the new one is ready (declined: Bjorn does not want the current image).
- **Images:** `screenshots/V1_pcb_bottom.jpg` still shows the old artwork; Bjorn will take new images.

## 31. 3D model for the eFuses; new board images (DONE Nov 27)
- **What:** U14–U17 now have a 3D body. The model is our own simplified drawing of TI's DDA package
  (`TPS259621DDAR_simplified.step`, written by `tools/make_efuse_step.py`): body 4.9 × 3.9 × 1.65 mm, eight gull-wing
  leads on 1.27 mm pitch, thermal pad, pin-1 dot. Checked in a tilted 3D view from the bottom side: right side up,
  legs on the pads. It is on the `VERIFIED` list and `NO_MODEL` is empty again.
- **Why a home-made model:** no SOIC-8 model was on the machine, and a generated one needs no vendor download or
  licence question. It is a set of boxes, so it shows size and position correctly but not the real lead shape.
- **Alternatives:** TI's own STEP file for the DDA package (more faithful; swap the file name in the `STEP` table
  if someone downloads it); an extruded Altium body (no leads at all).
- **Images:** Bjorn's four views replace the board pictures: `screenshots/V1_pcb_top.jpg`, `V1_pcb_bottom.jpg`,
  `V1_pcb_top_3d.jpg`, `V1_pcb_bottom_3d.jpg`. They were taken just before the eFuse models were added, so the
  bottom views show the eFuse pads without bodies.
- **Title text:** Bjorn moved the title to the bottom edge, between the two lower mounting holes, and changed "and"
  to "&". The placement script had the old position and moved it back on its next run; `TITLE` in `pcb_place.py`
  now holds Bjorn's position (30.5, 5.6 mm), so the script keeps it there.

## 32. Hand-placed text kept; old board body removed; pictures taken by script (DONE Nov 27)
- **Designators pinned.** Bjorn moved designators and rail labels by hand for symmetry. The placement script used to
  re-solve every designator on each run, which would undo that. Now `python tools/pcb_place.py pin` records all 161
  positions in `tools/des_pins.json` and `PlaceV1` restores exactly those. Two small adjustments were made for exact
  symmetry: TP1–TP4 designators sit at the same offset from each jack (5.3 mm out, 4.8 mm up), and the four rail
  labels are centred on their jacks (+12V moved 0.35 mm, +5V RF 0.6 mm).
  *Alternative:* pin only the designators that differ from the solver's result (rejected: the solver's result changes
  whenever a part moves, so "unchanged" ones would drift).
- **2D view fixed at the top of the board.** The magenta hatch that stopped 10 mm below the top edge was a free 3D body
  of the old 100 mm V0 board ("Debugging board v2.step") left in the file. Removed with `OldBoardOff`. The 3D view is
  unchanged, because Altium draws the board from the board shape, not from that body.
  *Alternative:* replace it with a STEP of the new board (not needed: nothing uses it).
- **Board pictures are scripted:** `python tools/pcb_shots.py` drives the open Altium window (3D straight down, both
  sides; 3D tilted, both sides; 2D, both sides), crops each picture to the board, and saves six files in `screenshots/`.
  The tilt is a fixed Shift + right-drag sequence, so the angle is the same every time. It reads the picture from
  Altium's own window, so a window floating on top does not get into it, and it stops if Altium is not the active window.
  *Why that last part:* the first version sent an Esc key before checking; a small Claude window was floating over
  Altium, the Esc went there and cancelled the run.
- **Schematic pictures:** all six sheets are re-exported (`python tools/sch_images.py` after File » Smart PDF »
  Current Project) and shown on the README front page. Sheets 2–5 changed with the limiter stage (IN1 is `+x_LIM`).
- **Verified:** `pcb_check.py` errors = 0 (161 parts, 161 designators, 21 models seated).

## 33. New bottom artwork (mantis + ladybug) with windows for the designators (DONE Nov 27)
- **What:** Bjorn placed new halftone artwork on the bottom silkscreen himself: a praying mantis across the board
  (drawn for a landscape view) and a ladybug in a corner, 4680 silk regions. He also re-worded the title
  ("Squid Debugger V1 / Bjorn Bengtsson & Alex Jaber") and turned it to read in landscape.
- **Windows:** the new `ArtWindows` script removes only the artwork dots that touch a bottom designator (0.25 mm
  margin), a bottom pad (0.15 mm), a through-hole pad or the title, so the text sits on bare board. It works from the
  last `DumpV1`, so it follows where the text really is, and it moves nothing. 676 dots were removed.
- **Solid areas:** where bright areas of the picture are solid pieces larger than 1.5 mm (the mantis body is one shape
  with about 2000 holes in it), deleting the piece would cut a visible hole. The `ArtCut` script instead clips just
  the window out of the piece, using Altium's own polygon functions (`ClipSetContour`, difference) and rebuilding the
  piece with its holes. 259 pieces were clipped. Every bottom designator, pad and jack now has its own window.
- **Alternatives:** inverted designators (white tag, dark letters; keeps every dot but adds tags all over the picture);
  moving designators off the picture (breaks the hand-set symmetry); re-making the artwork with dots that never merge,
  so every window can be cut by deleting dots (not needed once clipping worked).
- **Script change:** `PlaceV1` no longer touches the title text (it is hand-set now) and uses the same careful removal.
- **R40's designator** had ended up 17 mm from its part, on a pad of P2 (an accidental drag). Moved back beside R40 at the
  same offset its neighbours R41 / R43 / R44 use, with the new `DesFix` script, which moves only designators that differ
  from `tools/des_pins.json`. Board check: errors = 0.

## 34. Final placement pictures (DONE Nov 27)
- Bjorn confirmed the placement and silkscreen as final for now (not routed). All six board pictures were retaken with
  `tools/pcb_shots.py`. The straight-down back view is now saved in landscape (`BOTTOM_TURN` in the script), because
  the bottom artwork and title are drawn for landscape.
- A small piece of artwork was also added on the top side by Bjorn (left of the UART frame).
- Checked before the pictures: no designator had moved since the positions were pinned; `pcb_check.py` errors = 0.

## 35. Bottom artwork redrawn in portrait; pictures supplied by Bjorn (DONE Nov 27)
- Bjorn redid the bottom silkscreen: a larger mantis drawn for the portrait view, the ladybug top-left, the SDSL logo
  top-right, and the title running up the board between the two headers. He supplied five pictures (front, back,
  both in 3D, and the 2D layer view), which replace the scripted ones. The old 2D bottom picture was removed.
- `pcb_shots.py` saves the back view in portrait again (`BOTTOM_TURN = 0`).
- The board file with this artwork was saved by Bjorn at 3:31 PM and committed right after the pictures.
- Re-read afterwards (`DumpV1`): no designator or label had moved, `pcb_check.py` errors = 0. The placement script no
  longer moves the SDSL logo or the title (both hand-placed now); it only keeps designators off them.

## 36. eFuse footprint checked against TI; D4–D6 are real SMBJ5.0A parts now (DONE Nov 27)
- **Footprint check: passes.** The script-made footprint `SOIC127P600X170-9N` was read back from the board (`ProbePads`)
  and compared with TI's drawings:

  | Feature | On the board | TI | Source |
  |---|---|---|---|
  | Signal pads | 8 × 1.55 × 0.60 mm | 8 × 1.55 × 0.60 mm | package drawing DDA0008B, 4214849/B (09/2025) |
  | Row spacing (pad centres) | 5.40 mm | 5.40 mm | same |
  | Pitch | 1.27 mm | 1.27 mm | same |
  | Thermal pad opening | 2.40 × 3.10 mm, 3.10 along the pin rows | 2.40 × 3.10 mm, 3.10 along the pin rows | TPS2596 datasheet, land pattern 4208951-6/D and exposed pad 1.65–2.40 × 2.65–3.10 mm |
  | Pin order | 1–4 down one side, 5–8 back up the other; thermal pad = pin 1 (GND) | same | datasheet top view |

  The datasheet's own (older, 2012) land pattern page draws longer signal pads (0.5 × 2.2 mm on 5.75 mm centres); TI's
  current drawing for the same package uses the shorter pads that are on the board. Either solders; the longer ones give
  a hand iron more to hold on to. Kept the current TI geometry.
- **Still to do at routing:** TI's layout puts 2.95 × 4.90 mm of copper under the thermal pad (mask-defined) with six
  0.33 mm vias on a 1.3 mm grid into the ground plane. The footprint has only the 2.40 × 3.10 pad; the extra copper and
  the vias are added when the board is routed.
- **D4–D6:** these three TVS diodes (3V3, 5V, 5V RF jacks) showed "SMBJ5.0A" as their comment, but the part itself was
  still SMBJ13A: library reference, manufacturer part number, description ("15.2 V") and links. A BOM would have
  ordered 13 V diodes for the 5 V rails. They now have their own identity in the generator (`TVS5`): SMBJ5.0A,
  Littelfuse, 5.0 V stand-off, same SMB footprint. D7 stays SMBJ13A. Sheet 2 regenerated; `verify_gen.py` 115/115.
  The PCB footprints do not change. The board file still records the old library reference for D4–D6 until the next
  schematic → PCB update; the BOM comes from the schematic, so it is already right.
- **Alternatives:** draw a separate SMBJ5.0A library symbol (same result, more files); swap the parts by hand in
  Altium (would be lost on the next regeneration of sheet 2).

## 37. Router copilot: read-only HUD in Altium (Nov 29; run in Altium the same day)
- **What:** first piece of the engineer-in-the-loop router (`design/ROUTING_HITL.md`, build steps 1 and 7). A small
  always-on-top window in Altium shows routing progress (0 / 369 connections), the rule checks, who owns each net
  (all unassigned for now) and, for the parts selected on the board, buttons that open the datasheet, its layout
  page and the routing notes. It changes nothing on the board and routes nothing.
- **Parts:** `tools/route/copilot.py` (Python, writes `route_session/state.json` and two flat view files),
  `tools/altium/RouterCopilot.PrjScr` with `copilot_hud.pas` / `.dfm` (the window), `tools/route/test_copilot.py`
  (20 tests). `SquidPcbTools.PrjScr` is untouched. `route_session/` is gitignored.
- **Why a spike first:** the only public example of such a window targets Altium 20. The spike showed that a
  non-blocking window with a 1 s timer works here, that `CreateOleObject` and `ShellExecute` do not exist in this
  Altium (`RunApplication` with `explorer.exe` opens the browser instead), and that a click in the 3D view selects the
  3D body, not the component. It also showed that one unknown function name freezes all scripting until Run » Stop,
  so the window uses only calls that have already run here.
- **Check on the numbers:** counting connections from the board dump gives 369, the same as Altium's own count.
- **Run in Altium 26.11.1 (Nov 29):** every item of the test list passes: the window loads, the heartbeat counts,
  progress and the 7 checks show, U3 / R71 / L1 give the right rows (including "Würth" and "µH"), selection works in
  both the 2D and the 3D view, more than four parts give "+ N more", the buttons open the browser, Notes and Copy URL
  work, Pause / mode / Ask reach the log, a stopped orchestrator is reported after 5 s, and the window restarts
  cleanly. Full table: `ROUTING_HITL.md` section 10.
- **Fixed during that run:** short HUD messages were overwritten within a second (now held 4 s); a long part
  description was cut off by the buttons (Notes now shows it in full); a restarted orchestrator logged old commands
  a second time (now skipped, with a test).
- **Checked by Bjorn in the browser:** the Layout button for U3 lands on page 33 of the TPS2121 datasheet, and
  "Würth" / "µH" read correctly.
- **Not done:** buttons only log commands; nothing is routed.
- **Alternatives:** a browser page beside Altium (cannot see the selection); an Altium extension in C# (needs the SDK
  and a build chain; overkill for a student project); parsing JSON inside DelphiScript (fragile; flat view files are
  simpler and the JSON stays the source of truth).

## 38. Router copilot HUD: Collapse button (DONE Nov 29, tested by Bjorn in Altium 26.11.1)
- **What:** a Collapse / Expand button in the top row of the HUD. Collapsed, the window shows only the mode pills,
  the progress text and the bar (78 px high, not 546).
- **Test:** Collapse and Expand both work; running the HUD again starts it expanded.
- **Why:** the window stays on top of every program, not only Altium, so it covered the datasheet in the browser.
- **Alternatives:** drop "stay on top" (then it hides behind Altium while routing); make it semi-transparent
  (harder to read); a hot-key (scripts cannot register one).

## 39. Router copilot: bridge dump and hand-edit detection (Nov 29; run in Altium the same day)
- **What:** the HUD can now read the copper off the board (Dump board button, or automatically every 10 s) and
  hand it to the Python side. From that the copilot knows how many connections are really routed, and it marks every
  net whose copper was drawn or changed by hand as **locked**: owned by the engineer, never to be touched by the
  router. Still read-only: nothing on the board is created, moved or deleted.
- **Checks that became real:** power tracks narrower than their class allows, copper inside the buck-converter and
  crystal keep-out zones, tracks on the two ground-plane layers.
- **Why now:** the authority model ("touched = owned") is the safety rule of the whole router; it has to work before
  anything is allowed to propose copper.
- **Tested without Altium:** 38 unit tests, including a simulated board built from the real pad dump (369
  connections, one hand-drawn CAN_H track → CAN_H locked, 1 / 369 routed).
- **Run in Altium 26.11.1 (Nov 29):** all test items pass. The dump reports 369 unrouted connections, the same as
  Altium, in about 1.4 s. Bjorn drew one short track by hand on `NetD2_A`: the window showed 1 / 369 routed and the
  net became locked; after he undid the track the count went back to 0 / 369 and the net stayed locked, as intended.
  The board was not saved. Full table: `ROUTING_HITL.md` section 12.
- **Still open:** arcs have not been read yet (no arc on the board); a dump blocks Altium for about 1.4 s, so
  automatic dumping every 10 s stays off by default until Bjorn has tried how it feels while routing.
- **Alternatives:** compute connectivity in Python from the geometry (re-implements what Altium already knows);
  a separate script file for the bridge (calls between script files are unproven here, so it lives in the HUD file).

## 40. Router copilot: quicker automatic dumps, last dump shown (Nov 29; run in Altium the same day)
- **What:** the automatic 10-second dump now reads only the copper and the ratsnest, not all 162 parts and their
  pads again; the pads come from the last full dump (button, first dump, every 30th). The HUD's bottom line shows
  the number, time and duration of the last dump.
- **Why:** a dump froze Altium for about 1.4 s, and automatic dumps gave no sign that they had happened.
- **Measured in Altium 26.11.1 (Nov 29):** a full dump took 1412 ms, of which 1005 ms was reading parts and pads.
  Five automatic copper-only dumps took 386 to 406 ms each, so the freeze is about 0.4 s instead of 1.4 s. The
  window kept showing 0 / 369 during them, and the bottom line counted dump 3, 4, 5, 6 with time and duration.
- **Not tested:** that the 30th dump is a full one again (five minutes of waiting); how 0.4 s every 10 s feels
  while routing; dump time once there is real copper on the board.
- **Alternatives:** dump less often (slower to notice a hand edit); detect changes before dumping (needs calls that
  have not been proven in this Altium).

## 41. Router copilot: proposals shown as ghost tracks on Mechanical 15 (Nov 29; run in Altium the same day)
- **What:** a candidate route (a "proposal") can now be shown on the board before anything is decided. The HUD draws
  it as plain lines on the mechanical layer 15: solid for the top side, dashed for the bottom side, an octagon for a
  via. They carry no net and are not copper. Show ghost draws, Clear ghost removes exactly what was drawn.
- **First write to the board file:** until now the copilot only read. It still never touches copper, parts or text.
- **Rules already enforced:** a proposal that touches a net the engineer owns (locked), or that breaks the power
  width or keep-out zone rules, is marked blocked.
- **Why Mechanical 15:** chosen by Bjorn; mechanical layers have no electrical meaning and are not in the Gerber set
  for copper.
- **Test proposal:** there is no router yet, so `proposal.py demo` makes a straight two-segment line between two
  pads that ignores everything in its way. It exists to test the drawing, not to be used.
- **Tested without Altium:** 54 unit tests.
- **Run in Altium 26.11.1 (Nov 29):** the window shows the test proposal, draws it, redraws it without leaving
  duplicates, and removes it again; one Ctrl+Z also removes it. A board dump taken with the ghost on the board
  still reports 0 tracks and locks no net. A 1.0 mm power-net proposal is drawn 1.0 mm wide. Bjorn confirmed by eye
  that the CAN_INT ghost ran from U6 pin 12 to the Pico's GP20 pin. The board was not saved.
- **One fix on the way:** the first Show ghost found no layer called "Mechanical 15", because this board's
  mechanical layers have their own names. The layer is now taken by its number.
- **Open question:** on this board Mechanical 15 is the **Top Courtyard** layer, so the ghost shares it with the
  footprint outlines. Nothing is damaged, but an empty mechanical layer would be cleaner; Bjorn to choose.
- **Not tested:** a bottom-side (dashed) ghost, a via, and a blocked proposal.
- **Alternatives:** draw ghosts as real copper marked "proposed" (risky: it changes connectivity and DRC); a separate
  generated script per proposal (needs File > Run Script each time); a second mechanical layer for the bottom side
  (one layer was asked for, so the bottom side is dashed).

## 42. Router copilot: ghost moved to its own layer, ROUTE_PROPOSAL (Nov 29; run in Altium the same day)
- **What:** the ghost preview is no longer drawn on Mechanical 15. It goes on a mechanical layer that Bjorn adds and
  names `ROUTE_PROPOSAL`; the HUD finds it by that name and draws nowhere else.
- **Why:** on this board Mechanical 15 is the Top Courtyard layer, so ghosts looked like courtyard lines and would
  have appeared in any courtyard output. Changelog #41 chose Mechanical 15 before that was known.
- **Safety:** if no enabled layer has that name, nothing is drawn. The HUD never creates or enables layers itself.
- **Run in Altium 26.11.1 (Nov 29):** Bjorn added the layer (it became mechanical layer 21, cyan). Without the
  layer the HUD refuses to draw; with it the ghost is drawn there and nowhere else, and the courtyard layer stays
  untouched. A bottom-side proposal is drawn dashed, a proposal with a via adds its octagon, and a 0.2 mm track
  proposed on the 12 V rail is shown as BLOCKED with the reason.
- **Two faults found and fixed in that run:** the window did not start (four leftover lines after an edit), and
  Clear ghost removed nothing on the new layer, so a second Show ghost doubled the ghost. Cause: Altium's standard
  way of searching a layer does not reach mechanical layers above 16. The search now goes through all tracks and
  compares the layer itself.
- **Board file:** saved once afterwards with the ghost cleared, so the layer (mechanical 21, cyan) is now part of
  `hardware/DebugBoard.PcbDoc`. Nothing else changed in it: 0 tracks, 369 unrouted before the save. The Altium 365
  server copy is not updated yet.
- **Alternatives:** stay on Mechanical 15 (clearing was already safe, but the mix-up remains); hard-code another
  layer number (breaks silently if the layers are renumbered or the board file is replaced).

## 43. Router copilot: Accept puts a proposal on the board as copper (Nov 29; NOT yet run in Altium)
- **What:** three buttons under the proposal: Accept, Accept and lock, Reject. Accept turns the shown proposal into
  real tracks (and vias) on its net. This is the first time the copilot creates copper; Bjorn lifted "do not route
  yet" for it. It never moves or deletes existing copper, and one Ctrl+Z removes what it added.
- **Guard rails:** a proposal that touches a net the engineer owns, breaks the power-width or keep-out rules, or
  comes closer than 0.15 mm to another net's pad or copper is blocked, and a blocked proposal cannot be accepted.
  Copper that came from an Accept is not mistaken for a hand edit; copper drawn by hand still locks its net.
- **Why the clearance check now:** the only proposal source so far draws a straight line that ignores what is in
  the way. Without the check, accepting one could short two nets.
- **Tested without Altium:** 70 unit tests, including the whole accept and reject path on the real pad data.
  **Not tested:** creating the copper in Altium, and whether the ratsnest follows.
- **Alternatives:** generate a script per proposal and run it by hand (slower, easy to run the wrong one); let
  Altium's DRC be the only clearance check (it reports after the copper exists, not before).

## 44. Router copilot: first accepted copper in Altium; undo and Clear ghost fixed (Nov 29; fixes run the same day)
- **Result of the first run (Nov 29):** Accept put two tracks on net NetD1_A between R3 and D1. Altium counted the
  net as routed (1 of 369), its design rule check found no clearance error and no short, and the copilot did not
  mistake the copper for a hand edit. The copper was undone afterwards; the board was not saved.
- **Two faults found:** undoing an Accept took two Ctrl+Z (the first only brought the ghost lines back), and those
  returned ghost lines could not be removed with Clear ghost.
- **Fixes:** the ghost is cleared before the copper is made, so one Ctrl+Z removes exactly the accepted copper; and
  Clear ghost now empties the whole ROUTE_PROPOSAL layer, which is the copilot's own.
- **Second run (Nov 29), all pass:** one Ctrl+Z now removes an accepted route and the ghost stays away; Clear ghost
  removes ghost lines that an undo brought back; Accept and lock locks the net; Reject files the proposal away
  without touching the board; a proposal running across another net's pads is refused with the reason; a proposal
  with a via gives a through-hole via on the right net. The board ended with no copper and was not saved.
- **Found in that run:** short HUD messages disappeared within a second (fixed); and the two inner layers are set
  up as signal layers, not planes, in Altium's layer stack, so a router would treat them as routable unless told.
- **Found on the board, to fix by hand:** Altium's width rule allows exactly 10 mil for every net. It flagged the
  0.2 mm track and would flag every 1.0 mm power track. It needs a range (0.15 to 2.0 mm) before real routing.
- **Reference noted:** DeepPCB's description of its AI router (rules and intent first, router second; plane layers
  wrongly typed as signal layers as the usual cause of bad autorouting). Recorded in `ROUTING_HITL.md` 14b with a
  check for this board's two ground layers.

## 45. Board made ready for routing: width rule opened up, inner layers turned into GND planes (DONE Nov 29)
- **Width rule:** Altium's general routing-width rule allowed exactly 10 mil for every net, a default left from V0.
  It is now a range: 0.15 mm minimum, 0.20 mm preferred, 2.00 mm maximum. The old "1A Routing" rule, which pinned
  +VBUS to 10 mil, got the same range. Why: the first accepted 0.2 mm track was flagged, and every power track would
  have been. The width each kind of net should have stays in `design/routing_constraints.yaml`.
- **Ground planes:** layers 2 and 3 were ordinary signal layers in the layer stack, although the design treats them
  as ground. They are now internal planes connected to GND. Altium immediately counted 16 ground connections as made
  (369 unrouted became 353): the through-hole ground pins now reach the planes by themselves. Surface-mount ground
  pads still need a via each.
- **Why planes and not copper pours:** a plane needs no repouring after edits, connects through-hole pads and vias
  automatically, and no router can put a track on it. Chosen by Bjorn.
- **Alternatives:** GND polygon pours on signal layers (must be repoured, and a router has to be told separately to
  stay off); leaving the rule and fixing violations by hand (every track would be a violation).
- **Follow-up the same day:** the copilot's total briefly read 368 instead of 369. Altium reports a ground pin's
  outline larger once it connects to a plane, so two neighbouring header pins looked joined. The copilot now measures
  pads by their real copper. This also showed that pads had been taken 10 mil too large on every side before, which
  made the spacing check stricter than intended.
- **Not done:** Altium width rules per net class; the old "2A Routing" rule names nets that no longer exist and was
  left alone. The server copy is not updated.

## 46. Router copilot: first routes from a real router, Freerouting (Nov 29)
- **What:** the board was exported from Altium in the Specctra format, routed by the open-source router Freerouting
  (whole board in 72 seconds, nothing left unrouted), and its result is read back net by net as proposals for the
  copilot. Nothing was put on the board: a Freerouting route is treated like any other proposal and still has to
  pass the copilot's checks and an Accept.
- **Result of the first look:** ordinary signal routes pass (CAN_INT, UART_TX, an SPI line). The 5 V target rail is
  refused because Freerouting drew it 0.2 mm wide instead of at least 0.5 mm, and one LED net is refused for coming
  0.13 mm from a neighbouring pad. That is the checks doing their job: the export gave the router one width and one
  spacing for every net.
- **Why Freerouting:** it is what the routing plan chose (do not write a router for this board). Its command-line
  build needs no Java and is kept outside the repository.
- **Not done:** giving the router the per-class widths, the 0.15 mm spacing and the list of nets it must leave
  alone (power, switcher, crystal, CAN pair, ground). No Freerouting route has been accepted onto the board.
- **Alternatives:** Altium's own autorouter (the plan's baseline to beat; no way to feed it the copilot's ownership
  rules); a small grid router written in Python (no download, but cruder routes); the Java version of Freerouting
  (needs a Java runtime installed).

## 47. Trace widths per kind of net, applied automatically (Nov 29)
- **What:** every net belongs to a class with a researched width (bench power 1.0 mm, USB power 0.6 mm, switcher
  0.8 mm, logic power 0.3 mm, sense and CAN 0.25 mm, signals 0.2 mm; table in `ROUTING_HITL.md` section 17). These
  widths now reach the router, are put on every proposed route before it is checked, and are shown in the copilot
  window next to the proposal. A route that arrives too narrow is widened to its class width; if the wider copper no
  longer keeps its distance, the proposal is refused.
- **Router told what to leave alone:** power, the switcher, the crystal, the CAN pair, the sense nets and ground are
  marked hand-routed and Freerouting no longer touches them. It routed the remaining 48 nets in 36 seconds; 41 of
  them pass every check, 7 are refused (five come too close to a pad, two cross the buck-converter or crystal area).
- **Why:** widths chosen once from the research should not depend on someone remembering them at each Accept.
- **Alternatives:** Altium design rules per net class (needed anyway for Altium's own check, but they do not reach
  Freerouting or the copilot's review); refusing every wrong-width proposal instead of widening it (safe but needs a
  rerun for each one).
- **Not done:** the two keep-out areas are not yet given to the router; nothing from Freerouting is on the board.

## 48. Copilot: routing guidance per part, schematic link, suggestions for hand-routed nets (Nov 29)
- **Guidance in the window:** selecting a part now shows what each of its nets is and how it should be routed:
  ground, bench power, switch node, crystal, differential pair, sense line, debug signal, with the width, whether it
  is routed by hand or by the router, the recommendation from the research and where it comes from. A capacitor
  between a supply and ground is named as a decoupling capacitor with the placement rule for it.
- **Schematic link:** a button opens the picture of the schematic sheet the selected part is on.
- **Suggestions for hand-routed nets:** on request Freerouting also routes the nets that are meant to be routed by
  hand (power, crystal, CAN pair, switch node, sense). They are offered as proposals marked "suggestion only".
  The copilot still checks width, spacing and keep-out areas, but not the finer rules (no vias on the crystal,
  the pair kept together), so they are a starting point for the hand route.
- **Smarter automatic routes:** the router now knows the two keep-out areas, and the spacing check measures round
  pads as round. Of the 48 automatically routed nets, 47 now pass every check (before: 41).
- **Why:** the person accepting a route should see the rule for that net next to it, not have to look it up.
- **Alternatives:** a link into the live schematic in Altium (cross-probing needs calls not yet proven here);
  typing the guidance per part by hand (would drift from the net classes; it is derived from them instead).

## 49. Copilot checks the finer routing rules (Nov 29)
- **What:** a proposed route is now also refused when it breaks the special rule of its kind of net: a via on the
  crystal lines (none allowed), a crystal or sense line that is too long, or the two CAN lines not running side by
  side (at most 3 mm apart from each other). The two CAN lines are now always proposed together.
- **Why:** the router's suggestions for these nets looked acceptable to the earlier checks (width, spacing, keep-out
  areas) although they broke exactly the rules that make these nets special.
- **Result:** Freerouting's suggestions for the crystal (2 vias, slightly too long) and for the CAN pair (routed as
  two unrelated lines, more than 11 mm apart) are refused; its short sense-line suggestions pass.
- **Alternatives:** leaving these rules to the reviewer's eye with the guidance text (easy to miss when accepting
  many routes); telling Freerouting about pairs (its pair support through the Specctra file is limited).

## 50. Ground vias planned for every surface-mount ground pad (Nov 29)
- **What:** a tool plans the vias that connect the surface-mount ground pads to the two ground planes: one via
  within 0.5 mm of each pad with a short track, and vias inside the large thermal pads. It found a free place for
  all 119 pads (141 vias) and offers them in five batches as proposals in the copilot window. Nothing is on the
  board until a batch is accepted.
- **Why:** with solid ground planes this is how every ground pad gets its connection, and 119 by hand is slow and
  easy to get wrong. A close via also keeps each part's return current path short.
- **Checked for each via:** distance to other nets' pads and vias on both sides of the board, to neighbouring pads,
  to the other planned vias and to the board edge.
- **Not checked:** parts on the other side sitting over a via, the bottom artwork, and the rule of two vias for
  power capacitors (one is planned).
- **Alternatives:** via-in-pad everywhere (needs filled vias, more expensive); letting Freerouting fan out ground
  (its first run did, with 230 vias placed for routing convenience, not next to the pads).

## 51. Copilot: accept many proposals at once (Nov 29)
- **What:** one button accepts every proposal that is safe to accept together: automatically routed nets and the
  ground vias, never a refused proposal and never a hand-route suggestion. Before offering the batch the copilot
  checks the proposals against each other and leaves out any that would collide, naming it. The button needs a
  second click within five seconds. The whole batch is one undo step.
- **Why:** 141 ground vias and 47 routes would have needed one click each.
- **Tried in Altium as a test, then undone:** the five ground-via proposals went on in 1.2 seconds (141 vias, 111
  short tracks); Altium's unrouted count dropped from 353 to 234, so every ground pad reached the planes; Altium's
  check found no spacing error and no short; one Ctrl+Z removed all of it. The board was not saved.
- **Found:** Altium's check reports 20 thin solder-mask strips between the new vias and nearby pads. To settle
  before the vias are used: cover the vias with solder mask (tenting, the usual choice) or move them out a little.
- **Fixed on the way:** a stray track of no length that Altium adds when joining a track to a pad made the copilot
  think the ground net had been edited by hand.
- **Alternatives:** a confirmation dialog (needs a call not yet proven in this Altium); accepting one by one.

## Board pictures refreshed (Nov 29)
- `screenshots/V1_pcb_top.jpg`, `V1_pcb_bottom.jpg`, `V1_pcb_top_3d.jpg`, `V1_pcb_bottom_3d.jpg` replaced with Bjorn's
  new views of the current board: eFuse models, ROUTE_PROPOSAL layer and GND planes in place, no routing yet. They
  replace the pictures taken before the eFuse models were added.

## 52. Copilot: "Propose for selection" and "Route board" buttons (Nov 29)
- **What:** select one or more parts in Altium and press **Propose for selection**: the router's routes for those
  parts' nets appear in the copilot window, ready to preview and accept. Ground is left out (it goes to the planes),
  and the two CAN lines always come together. A net the router has no route for is named, never made up. A route made
  before the board's copper last changed is marked STALE. **Route board** runs the router in the background from the
  window; the window keeps working while it runs (48 seconds for this board).
- **Why:** proposals used to need a command typed in a terminal for each net.
- **Tried in Altium:** all items pass; one test route was accepted to check the STALE mark and then undone. The board
  was not saved and has no copper.
- **Alternatives:** routing only the selected nets on each click (a full Freerouting run takes about a minute, too slow
  for a click); a terminal command per net (the old way).

## 53. Propose: three fixes after the first run (Nov 30; run in Altium, all pass)
- A route is called out of date (STALE) only when the copper on the board really differs from what it was routed
  around. Before, undoing a test route was enough to mark every result stale.
- A net that already has copper on the board is no longer proposed a second time.
- Propose keeps working while Freerouting is running: the new result replaces the old one only when it is complete.
- Bug found by Bjorn: with the Python side stopped, Propose did nothing and Show ghost drew the previous proposal
  (the CAN pair). The HUD now refuses those buttons while the Python side is not running, and says so.
- **Start copilot** button in the HUD (opens the Python side in its own window, `tools/route/start_copilot.bat`; does
  nothing if it is already running) and a one-page how-to: `docs/09-router-copilot-quickstart.md`.
- **The real cause of Bjorn's old card:** the Python side had stopped by itself on a Windows file lock (a proposal
  file being replaced while it was read). It now skips that file for one second and keeps running.
- **Tried in Altium:** all eight checks pass (refusing while stopped, Start copilot, Propose during a 46 s routing run,
  waiting for a fresh proposal, suggestion-only nets, skipping nets with copper, STALE only on real copper changes,
  refusing again after the window is closed). The one test route was undone; the board was not saved.
- **Alternatives:** queueing the clicks until the Python side comes back (a click acting minutes later is surprising);
  retrying the locked file inside the same tick (one second later is simpler and enough).

## 54. Accept refuses when the ghost was moved by hand (Nov 30; NOT yet run in Altium)
- **Bug (found by Bjorn):** moving the cyan ghost lines and then pressing Accept placed the copper where the original
  ghost was. The ghost is a picture; Accept uses the proposal itself.
- **Fix:** Accept (and Accept batch) now notices a moved, added or deleted ghost line and refuses, with the reason.
- **To change a route:** accept it, then move the copper by hand; the net then becomes yours (locked).
- **Vias beside pads, not on them (Bjorn's preference):** Freerouting is now told not to put vias on surface-mount
  pads, and a proposal that still has one shows a warning on the card. Not yet run with Freerouting.
- **One pad at a time, and < > to step (Bjorn's request):** selecting a pad and pressing Propose now proposes only
  that pad's net; with a whole part selected, the card shows "1 of N" and < / > step through its routes. Before, only
  the first of several proposals could be seen, which looked like a random pad. Not yet run in Altium.
- **Auto propose:** selecting a part or a pad proposes its routes at once; the ghost is still drawn only on request.
  An Auto on/off button turns it off (needed while working through a batch, which a new proposal would replace).
- **Tried in Altium (moved ghost, vias off pads, the lock after Accept):** a moved ghost is refused as planned. Two
  fixes were needed: (1) Freerouting decided from the board's own vias that vias in pads were fine; it is now told
  explicitly not to put vias in or touching pads and to try a direct connection first. Result: no new vias on pads
  and fewer vias (39 instead of about 70). (2) Altium joins two straight accepted pieces into one track, which looked
  like a hand edit and locked the net; such joined pieces now count as the accepted route. All test copper undone.
- **Tried in Altium (pads, stepping, auto):** all pass. A plain click on a pad selects just that pad. The card
  follows the selection about 2 seconds after the click; < and > step and clear the old ghost. Nothing was accepted;
  the board was not saved. Seen on the way: Freerouting still put one via on an SMD pad (SW1 pad 3) although it was told
  not to; the card's warning caught it.

## 55. Router copilot step 5: lock / release, Assist and Auto modes (Nov 30; run in Altium Nov 29 evening)
- **What:** the engineer can now hand nets to the router (Release) or keep them (Lock), by selection or by class.
  In Assist the copilot proposes the released nets one after another; in Auto it also accepts them when every check
  passes and nothing is in doubt, and stops at anything else. Pause stops both. Manual stays the default.
- **Why:** this is the step from "one click per route" to supervised routing of many nets, while keeping the rule
  that the engineer decides what the router may touch.
- **Tested without Altium:** 120 unit tests. **Not tested:** the buttons and Auto accepting in Altium.
- **Not built:** retry with a hint, release by region, Ask through Claude (step 6).
- **Tried in Altium:** lock / release by selection and from the console (on screen in under a second), Assist
  proposing one released net after another, Pause and Manual all work. Fixed on the way: right after an Accept, Assist
  proposed the same net again (the board had not been read yet); it now waits for that. Auto accepted the first net
  by itself, then stopped, because every other route counts as out of date once any copper changes. How to let Auto
  continue is open (re-route after each accept, or judge "out of date" per net). All test copper undone, not saved.
- **Fixes after the Auto test (Nov 30):** the HUD and the Python side read and wrote the same file at the same moment,
  which froze Altium once and crashed it later. Files are now only rewritten when they change, and the HUD waits
  while one is being replaced. An undone accept is now forgotten, so redrawing that route by hand locks the net as
  it should. Not yet run in Altium.

## 57. Router copilot: chat removed from the HUD (Nov 30)
- **What:** the HUD's Ask box and button are gone; the planned step 6 (ask Claude, add rules through Claude) was built
  on a side branch and then dropped. The panel is 30 px shorter.
- **Why:** Bjorn's decision: the copilot stays a routing tool with deterministic checks; rules are edited in
  `routing_constraints.yaml`, questions are asked in a normal Claude chat. It also avoids an API key and per-call cost on the PC.
- **Alternative kept:** branch `copilot-step6` (PR #13, closed) has the working code if it is wanted later.

## 58. Vias tented (Nov 30)
- **What:** every via is covered by solder mask on both sides (one Altium rule, `TentVias`, scope IsVia).
- **Why:** the ground vias placed beside pads made 20 solder-mask sliver errors (thin mask strips between a via
  opening and a pad that can flake off at the fab). Tented vias have no opening, so no sliver, and solder cannot run
  from a pad into a nearby via.
- **Alternatives:** keep the vias further from the pads (longer ground path, more inductance); per-via tenting in the
  copilot (misses vias made any other way); plugged and capped vias (costs more, only worth it for vias inside pads).

## 59. Router copilot HUD restyle and one-page user guide (Dec 1; run in Altium Nov 30, one fix)
- **What:** the HUD now looks like an Altium panel: dark theme, blue accent, named sections (Proposal, Selection,
  Parts in play, Board and checks), flat buttons, a real progress bar, coloured check marks and a status strip that
  shows at a glance whether the copilot is running. Parts in play is a tab that stays closed until needed. The URL
  box is gone; each part has a Copy button for its datasheet link. `docs/09` is now a one-page user guide.
- **Why:** the old panel was one long column in Windows grey with the most-used buttons in the middle; Bjorn asked
  for blocks that make sense and an Altium look.
- **How:** the layout is generated by `tools/altium/hud_dfm.py`, so later style changes are a table edit.
- **Tried in Altium:** it loads and works: status strip amber/green, Parts tab opens and shows the selected part,
  Copy puts the datasheet link on the clipboard, coloured checks and bar, pressed colours, blue mode pill. One fix: the
  PROPOSAL and PARTS IN PLAY titles were invisible, because a text label beside a panel is drawn underneath it; the
  titles now sit inside their header bars (generator fixed too). Seen: the D4-D7 datasheet link in parts.yaml gives a
  404 on littelfuse.com.

## 60. Vias removed from the board (Dec 1; run in Altium)
- **What:** all 16 vias on the board were deleted: the 4 via-in-pad stubs in each TPS2121 footprint (U3, U5, U7, U8).
  There were no other vias. New script `RunRemoveVias` in `tools/altium/board_setup.pas` (RouterCopilot.PrjScr), one
  undo step. The board is not saved yet.
- **Why:** Bjorn asked to clear the current vias off the board before routing.
- **Watch:** the TPS2121 datasheet (§12 Layout, parts.yaml notes) asks for vias under the power pins for current and
  heat, so these need to come back at routing in some form. Updating the TPS2121 footprint from the library brings the
  stubs back; PlaceV1 only resizes vias, it never adds them. The TentVias rule now matches nothing until vias return.
- **Alternatives:** keep the vendor stubs (0.25 / 0.52 mm, tented); vias next to the pads (dog-bone) placed while
  routing; filled and capped via-in-pad (extra fab cost); a library footprint without vias so they cannot come back.

## 61. Unattended routing run, stage 0: board rules and a waypoint tool (Dec 18; run in Altium)
- **What:** branch `routing-v1` from `remove-vias`. Altium rules set by script (`board_setup.pas` RunStage0Rules, read
  back with RunRulesProbeAll): clearance 5 mil -> 0.15 mm; solder mask expansion 10 mil -> 0.05 mm; via style
  hole 0.25 / 0.30 / 0.40 mm, diameter 0.50 / 0.60 / 0.80 mm; width rule "2A Routing" now names the 12 bench power
  nets of V1 (0.50 / 1.00 / 2.00 mm) and "1A Routing" the 3 USB power nets (0.30 / 0.60 / 2.00 mm). New tools:
  `tools/route/waypoints.py` (pad references + points -> proposal, 45 degree bends, vias, connectivity and
  in-proposal clearance check) and `tools/route/render.py` (picture of a board region from the dump). 136 tests.
- **Why:** the board rules were still V0 values (old net names matched nothing; 10 mil mask opening is far above the
  fab's ~2 mil), and proposals could only come from the demo, Freerouting or the ground-via planner. A hand route
  needs exact pad-to-pad geometry and a check before any copper.
- **Alternatives:** set the rules by hand in the Rules dialog (not repeatable, not readable back to a file); draw
  routes interactively in Altium by mouse (no record, no check before copper).
- **Found:** the solder mask rule `TentVias` (changelog 58) is NOT in this board file: only one Solder Mask
  Expansion rule exists. It has to be added again before ordering (open item of the run).
- **Not done here:** the Specctra export is taken at stage 8, when the hand-routed copper is on the board.

## 62. Routing run stages 1 to 3: buck and one crystal net left open, bench power routed (Dec 18; run in Altium)
- **What:** (1) Buck SW/BST (NetC21_2, NetC21_1) NOT routed: U13 has SW/BST on its right side, L1-1 and C21 are on
  the left, so the loop cannot match the AP63203 layout figure without moving parts. (2) CAN_OSC_1 routed (11.16 mm,
  top, no via); CAN_OSC_2 NOT routed (13.1 mm at best, limit 12 mm; Y1 is 180 degrees off). (3) All 12 bench power
  nets routed and locked in one step: 239 tracks, 40 vias (16 TPS2121 in-pad vias back, paired 0.8 / 0.4 mm vias at
  layer changes), 75 of 369 connections routed. New tools: `tools/route/pathfind.py` (grid path finder, 45 degree
  bends, clearance field per net, paired vias), `tools/route/plan.py`, stage scripts in `tools/route/specs/`.
  Via style rule limits rounded to the 2-decimal mil values the proposals carry. 141 tests. Numbers per net:
  `design/ROUTING_RECORD.md`.
- **Why:** the run plan forbids moving parts and says to leave a net open when a datasheet rule cannot be met in
  three attempts. Bench power is 1.0 mm for a drop under 50 mV per rail at 0.9 A.
- **Alternatives:** accept the fallback buck route (SW under the IC, BST through 2 vias: more SW area and a longer
  gate-drive loop, against the datasheet); accept CAN_OSC_2 at 13.1 mm (small effect, but over the written limit);
  Freerouting for power (one width for all, no paired vias); 1.0 mm into J1 (does not fit the 1.25 mm pitch, so
  0.5 mm there).
- **Open for Bjorn:** turn L1 and move C21, turn Y1 (or accept the fallbacks); SMD neck-down rule 120 % flags 20
  power pins; TentVias rule missing.

## 63. Routing run: power taken off and redone after the sense nets; USB power, CAN pair (Dec 18; run in Altium)
- **What:** (1) Stage order changed to CAN, sense, bench power, USB power. The first bench + USB power copper
  (P-301, P-401) was removed again with a new script, `RunRemoveTracks` in `board_setup.pas` (list written by
  `tools/route/remove.py`; 331 tracks + 52 vias, one undo step). (2) 18 of 28 sense nets routed first (P-601,
  0.25 mm, 2.1 to 7.4 mm). (3) Bench power again (P-302, 241 tracks, 40 vias) and USB power (P-402, 66 tracks,
  8 vias) with keep-outs at the TPS2121 signal pins (`specs/common.py`). (4) CAN pair U2 to J1 (P-501, 22.6 /
  21.0 mm, top, no via). (5) POWER_USB may neck to 0.30 mm at pins; Altium "1A Routing" minimum 11.8 mil.
  (6) `plan.py` what-if switches ROUTE_PLAN_WITHOUT / ROUTE_PLAN_EXTRA / ROUTE_PLAN_SAVE. 120 of 369 routed.
- **Why:** in plan order the power trunks closed in the mux signal pins and only 9 sense nets found a path.
  Short sense nets matter more than a few mm of 1.0 mm trunk.
- **Alternatives:** keep the first power copper and run the sense nets long (up to 47 mm, against the 8 mm rule);
  route all 28 sense nets first and keep their ways as obstacles (tried as a what-if: the 5 V mux and the USB mux
  inputs then find no path); move the divider resistors (not allowed in this run).
- **Open for Bjorn:** 10 sense nets are over the 8 mm limit by placement and are NOT routed; three of them
  (OV1_5V, OV2_5V, PR1_3V3) have no path with the power copper as it is. P4 has no CAN. See ROUTING_RECORD.md.

## 64. Routing run stages 7 to 9: ground vias, 37 signal nets, run ends at 293 of 369 (Dec 18; run in Altium)
- **What:** (1) `gndvias.py` now keeps vias and stubs 0.15 mm clear of routed tracks and vias (`with_copper`);
  121 GND vias accepted in two batch steps; 16 GND pads have no free via position. (2) New
  `tools/route/specs/stage8_signals.py`: 37 of the 48 auto-class nets routed with the run's path finder (331
  tracks, 87 vias); 11 found no path. Two vias inside through-hole pads P4-1 / P4-2 removed by script.
  (3) Stage 9: DRC, pcb_check (0 errors), save; stitching vias and teardrops NOT added. Final: 293 of 369
  connections, DRC 0 clearance / 0 short / 0 width / 0 hole-to-hole, 76 unrouted. 142 tests.
- **Why:** the old via planner knew pads only (9 vias landed on tracks). The path finder was used for the signals
  because the Specctra export needs dialogs computer use cannot see reliably. Stitching and teardrops wait until
  the copper round the 3V3 / 5V muxes has been reworked for the divider nets.
- **Alternatives:** Freerouting for stage 8 (rip-up and retry would leave fewer nets open; needs the export by
  hand and its keep-outs brought in line with this run); longer GND stubs for the 16 pads (against the 0.5 mm
  rule); accept sense nets over 8 mm (Bjorn's call, not made in an unattended run).
- **Open for Bjorn:** see "Final state" in `design/ROUTING_RECORD.md`.

## 65. Buck and crystal parts moved so their nets fit the datasheet layouts (Dec 18; run in Altium)
- **What:** U13, C18 and C21 moved (script RunMovePartsDec18, table in tools/pcb_place.py) so U13's SW / BST pins
  face L1-1 and C21; Y1 moved 0.27 mm. Then NetC21_2 8.3 mm, NetC21_1 1.3 mm, CAN_OSC_1 7.9 mm, CAN_OSC_2 8.3 mm,
  all on top with no via (P-102).
- **Why:** in the first run the buck loop and CAN_OSC_2 had no route inside their limits (changelog 62).
- **Alternatives:** turn L1 (not possible by script: the footprint origin is 1.3 m from its pads, so a turn throws
  the pads off the board); keep the placement and accept a long SW node (more radiated noise).
- **Side effect:** designators U13 and C18 now sit on pads of C21 / C22 (7 silk DRC items): hand move needed.

## 66. Divider nets get their own class; mux breakouts by hand; power routed again (Dec 18; run in Altium)
- **What:** new class ANALOG_DIVIDER (PR1_x, OV1_x, OV2_x, OVC_5VRF, XREF_2V5; 0.25 mm, limit 160 mm) in
  design/routing_constraints.yaml. U5 pins 4 / 5 / 6 and U3 pins 3 / 4 leave the chip on hand-drawn tracks with
  vias at fixed spots (specs/common.py mux5_breakout, stage6b_xref.py). Bench and USB power routed again after them
  (P-303, P-403). XREF_2V5 is 131.5 mm with 7 vias.
- **Why:** these nets were over the 8 mm ANALOG_SENSE limit only because of where the dividers sit; they carry DC
  into high-impedance pins, so length costs little. The lower pin rows of U3 / U5 were the knot: no order of the
  path finder routed all three nets at U5.
- **Alternatives:** move the dividers next to the muxes (large placement change); thinner tracks (0.15 mm) under
  the chips; a fifth layer.
- **Given up:** vias under U3 pins 1 and 2 (OV2_3V3 runs below them on the bottom).

## 67. Signals by Freerouting over protected copper, the last ones by hand (Dec 18; run in Altium)
- **What:** Specctra export with the routed copper marked protected; Freerouting routed 47 of 48 signal nets in
  about 3 minutes; 44 taken as one proposal (P-811, specs/stage8_freerouting.py). CAN_S, CAN_TX, CAN_RX, ST_3V3,
  the +3V3_PSU tap and +3V3_AUX to R17-2 by hand and path finder (P-812, specs/stage8b_can_ctrl.py).
  PICO_MCU_RESET was taken off and re-routed to free the slot above C30: it is now 342 mm long with 5 vias.
- **Why:** the path finder has no rip-up: 12 to 18 nets had no path. Freerouting pushes and re-routes.
- **Alternatives:** route the rest by mouse in Altium; move R17 / C30 (would shorten ST_3V3 and the reset line).
- **Cost:** long slow nets (reset 342 mm, CAN_RX 191.5 mm, SWCLK 142 mm, SWDIO 110 mm).

## 68. Every ground pad on the planes; first full DRC and its fixes; 369 / 369 (Dec 18; run in Altium)
- **What:** gndvias.py placed 92 vias; specs/stage7b_gnd_far.py gave 34 more pads a stub to a via, a link to an
  existing GND via or a via in the pad; five shut-in pads got four vias of 0.458 / 0.203 mm (stage7c, stage9).
  P4 CAN taps (P-104). After the first full DRC: twin vias removed (7 hole-to-hole), 5 TPS2121 in-pad vias with
  nothing on the bottom removed, U16 thermal pad joined, L1 pad entries redrawn onto the exact pad centre.
- **Why:** Altium counts the two L1 pads as their centre point only (found with probe SpikeConn in
  copilot_spike.pas); cause unknown, the footprint origin is the suspect.
- **Result:** DRC 0 unrouted / clearance / short / width / hole / antennae. Left: 4 via style, 47 neck-down,
  47 mask slivers, 7 silk. Board saved 15:35, commit 6810693 on routing-v1.
- **Alternatives for the small vias:** move the bottom tracks OV2_3V3 / +3V3_TGT 0.1 mm apart to fit a 0.52 mm
  via; turn C30. Not done: both touch copper that passed all checks.
- **Open:** list in design/ROUTING_RECORD.md "Not done, for Bjorn to decide" (stitching, teardrops, TentVias,
  designators, L1 footprint, tilted 3D check of the moved parts).

## 69. Finishing pass: designators, GND stitching vias, teardrops, tented vias (Dec 18; run in Altium)
- **What:** (a) Designators U13, C22 and C18 moved by script (board_setup.pas RunMoveTextDec18) and pinned in
  tools/des_pins.json: U13 above its right corner, C22 below its part, C18 left of its part and flat. (b) 93 GND
  stitching vias of 0.6 / 0.3 mm, one within 1.3 mm of a signal or power via (specs/stage9d_stitch.py, proposal
  P-904). (c) Teardrops on pads and vias (Tools > Teardrops, Add, All, curved, no force). (d) Solder mask rule
  TentVias (IsVia, tented top and bottom) added in Design > Rules; RunTentVias sets the tent flags and puts every
  via's mask value back to "from rule".
- **Why:** these were items 1 to 3 of the open list after routing. A signal via that changes layer needs a GND via
  close by for its return current; teardrops make the thin track to pad joints stronger; open via holes next to
  pads made the 47 (then 120) solder mask slivers.
- **Result:** DRC 16:13 = 52 items, 0 unrouted / clearance / short / width / hole / silk to silk / mask sliver.
  Left: 4 via style (the four 0.458 / 0.203 mm vias), 47 SMD neck-down (track wider than 120 % of a small pad),
  1 silk to mask (pad U1-GP15 under the bottom artwork, as before). pcb_check.py: designators 0 problems; 5 part
  pairs closer than 0.25 mm are left (U13/C21, C22/C21, Y1/U6 from the part move of entry 65; Q1/U1, Q3/U1 older).
  402 vias, 1460 track pieces. Board saved 16:14. 142 tests (they now take the connection total from pcb_dump.txt:
  368 by pad boxes since the TPS2121 stub vias left the dump; Altium counts 369).
- **Limits:** 74 of 184 non-GND vias have no room for a GND via within 1.3 mm (mostly DC and slow nets). No
  stitching row along the board edge. Teardrops are separate copper objects: remove them (Tools > Teardrops,
  Remove) before moving tracks, add again after.
- **Tried first for the tenting:** the two tent flags per via alone (no change in the DRC); a manual mask value of
  minus the via radius (closed the top opening only). The rule is what worked.
- **Alternatives:** tent by fab note only (the Gerbers would still show openings); plugged vias (costs more);
  no teardrops (fine at this track width, but they cost nothing); stitching on a fixed grid (blind to where the
  signal vias are).

## Open (not yet changed)
- Switchable 120 Ω CAN termination (alternatives: solder jumper, 2-pin header, or split 2×60 Ω + 4.7 nF).
- Net Identifier Scope → Global; remove the %TEMP% library links; create the TPS2121 workspace part.

## 56. Out of date per net, so Auto can keep going (Nov 29; run in Altium Nov 29 night)
- **What:** a Freerouting route counts as out of date (STALE) only when new copper has appeared close to that net's
  own route since the routing run. Copper that is another net's route from the same run (one Auto just accepted) does
  not count, and neither does copper that was taken away.
- **Why:** in the test (HITL 23a) Auto accepted one net and then stopped: any copper change made every other route
  STALE, and Auto never accepts a STALE route. Bjorn chose the per-net rule.
- **Alternatives:** re-run Freerouting after each Auto accept (about 48 s per net on this board); keep it as it was
  (Auto = one net per Route board).
- **Safety:** the live clearance check still runs on every proposal; a route close to fresh hand copper is still
  marked STALE and waits for the engineer. 125 tests.
- **Tried in Altium:** Auto now routes one net after another (two nets 3 s apart). A track drawn 0.3 mm beside a
  planned route still stops Auto on that net; the same track 1.6 mm away does not. Pause stops Auto between two nets.
  All test copper undone, nothing saved. Seen on the way: the HUD can freeze when it reads its status file at the
  moment the copilot rewrites it (once; Altium crashed later): open item.

## 60. README front page: 3D board GIF (Dec 2)
- **What:** docs/img/pcb_3d.gif (15.3 s Altium flythrough, re-recorded by Bjorn Dec 2; cropped to the viewport below the hover info box, 760 px, 12 fps, 128 colours, 4.7 MB) at the top of README.md.
- **Why:** the repo front page showed no picture of the board.
- **Alternatives:** an mp4 in the repo (GitHub README shows it only as a link, not inline); an uploaded-attachment video URL (only works through the GitHub web editor).

## 70. Order-readiness review, JLCPCB ordering table, shorter README (Dec 27)
- **What:** design/ORDER_READINESS_REVIEW.md (verdict NO-GO, 4 blockers, 16 major items, draft debug-port spec).
  design/V1_ORDERING.md + V1_BOM_JLCPCB.csv + V1_ORDER.csv: one line per part with LCSC numbers for JLCPCB assembly,
  hand-fit DigiKey parts, PCB order settings. README rewritten in the style of the AHPR-Electrical-Boards repo; the
  tools are no longer mentioned on the front page (they stay in tools/, and docs/05 and docs/09 still describe them).
- **Why:** Bjorn asked for a review before ordering, for an ordering table for JLCPCB, and for a shorter front page.
- **Parts changed in the ordering table (not yet in the schematic or V1_BOM.csv):** Y1 to YXC X322516MRB4SI (the TXC
  code 7M-16.000MAHL-T does not exist), U1 to Pico H SC0917, P2 to Wurth 61300211121, substitutes for out-of-stock
  capacitors and LEDs, JLCPCB Basic resistors. Table in V1_ORDERING.md section 6.
- **Alternatives:** order parts from DigiKey and solder by hand (V1_BOM.csv has those numbers); JLCPCB top side only.
- **No design file was changed.** Nothing in hardware/ was saved.

## 71. Order blockers: TP4 mask, paste rule, crystal, vias out of pads (Dec 27)
- **Decisions (Bjorn, Dec 27):** the team solders by hand with a stencil and a reflow oven, so the paste layer must be
  right. Parts come from DigiKey in one cart, Mouser as backup. Vias follow the EPS board: allowed under the TPS2121
  (U3, U5, U7, U8) and in thermal pads, not in other pads; no filled vias.
- **What, board (saved locally, not to the server):**
  - TP4 pad: solder-mask and paste expansion back to "from rule" (the mask was a manual -99999 mil = no opening).
  - Rule PasteMaskExpansion: +10 mil -> 0 (stencil opening = pad).
  - Y1 comment 7M-16.000MAHL-T (does not exist) -> TXC 7M-16.000MAAJ-T (DigiKey 887-1125-1-ND), also in the schematic,
    the sheet-1 templates, tools/bom.py and V1_BOM.csv.
  - 32 vias sat in or cut into small pads. 26 fixed: 18 moved 0.05-0.25 mm beside the pad with a stub, 6 re-routed by
    the grid router (1.1-2.4 mm), 2 removed with the pad joined to a GND via already there. One old open track removed.
    Teardrops removed before and added again after. DRC 53: 5 via style (0.46/0.20 mm vias, one more than before),
    47 neck-down, 1 silk to mask; 0 unrouted / clearance / short / hole / antenna.
  - The last 6 (GND at C2-2, C3-2, C30-2, C42-2, R15-2, R70-2) were walled in by other nets. Second pass, on Bjorn's
    word ("move the power copper if you can"): the nearby run of one neighbour net was taken up, the via placed
    0.8-2.5 mm from the pad, and the run laid again around it (viapad.py plan --rip): OV2_5V at C2, +VBUS_PROT at C3,
    +3V3_TGT at C30 / R15 / R70, ADC_3V3 at C42. 34 old tracks out, 105 in. Short pieces of +3V3_TGT went from 1.0 to
    0.5 mm and of +VBUS_PROT from 0.6 to 0.5 mm (class minimum at pins; 0.5 mm on 1 oz carries the 0.9 A limit).
    **Result: viapad.py check = 0 vias in small pads** (30 remain in thermal pads / under the TPS2121, as decided).
    DRC 54: 5 via style, 48 neck-down (one more, on a part that already had them), 1 silk to mask; 0 unrouted /
    clearance / short / width / hole / antenna.
- **What, tools:** new rule in routing_constraints.yaml (fab.via_hole_to_pad 0.10 mm, via_in_pad thermal_min_mm and
  allow_parts). bridge.via_in_pad_check is now a hard check (HF-VIAPAD blocks a proposal; it was a warning on the via
  centre only). pathfind keeps the via hole off the net's own pads and has Router.to_plane (pad to nearest via spot).
  tools/pcbdoc.py reads pads / vias / tracks from the saved PcbDoc. tools/route/viapad.py check | plan writes
  route_session/via_moves.txt for board_setup.pas RunMoveVias (V move, R remove, N extra via, X drop old track,
  T new track; one undo). RunOrderProbe / RunOrderFixes for the TP4, paste and Y1 fixes. 149 tests.
- **Why:** the four blockers of the order review (#70) and the via-in-pad finding.
- **Alternatives:** filled and capped vias (cost, not used on the other SquidSat boards); leave all 61 in place.
- **Not done yet:** fabrication outputs (Gerber, drill, stencil layers), ordering table rebuilt for DigiKey.
- **Review of the re-laid copper (Dec 27, later):** the six spots were drawn from the saved board (before / after) and
  read by eye. R70, C30, C2: clean. Found and fixed by hand (X / T lines through RunMoveVias):
  - R15: the +3V3_TGT feed from U3-1 had come out 0.5 mm wide for about 8 mm. Laid again 1.0 mm wide, one run at
    x = 4.83 mm, 0.16 mm clear of the new GND via.
  - C3: the router had left four overlapping +VBUS_PROT paths to U5-2. One path kept.
  - 14 exact duplicate tracks removed (+VBUS_PROT 6, OV2_5V 4, +3V3_TGT 3, ADC_3V3 1).
  - C42: ADC_3V3 loops around the new GND via (the GND stub has to cross above C42-1). Left: 0.2 mm filter node.
  Widths now: +3V3_TGT 70.6 mm at 0.5 / 67.2 mm at 1.0 (before today 70.3 / 66.5); +VBUS_PROT 2.7 mm at 0.5.
- **0.5 mm against the 0.9 A limit (IPC-2221 outer layer, 1 oz, I = 0.048 dT^0.44 A^0.725, A in mil^2):**
  0.5 mm = 27.1 mil^2 -> 1.45 A for 10 C rise; at the eFuse maximum 0.97 A the rise is 4.0 C; at the TPS2121 worst
  case 1.65 A it is 13.5 C. Resistance 0.98 mOhm per mm -> 0.95 mV per mm at 0.97 A. 0.6 mm +VBUS_PROT at 0.48 A: 0.6 C.
  DRC unchanged at 54 (0 unrouted / clearance / short / width / antenna); viapad.py check = 0.

## 72. Layer stack in the board file = JLC04161H-7628 (Dec 27)
- **What:** board_setup.pas RunStack7628 set the stack in hardware/DebugBoard.PcbDoc: Top 1 oz / 7628 prepreg 0.21 mm
  (er 4.4) / L2 0.5 oz / FR-4 core 1.065 mm (er 4.6) / L3 0.5 oz / 7628 0.21 mm / Bottom 1 oz. Read back from the saved
  file: 1.615 mm with solder mask. It was 2.8 mil prepreg / 59 mil core / 1 oz inner, about 1.78 mm (review item M15).
- **Why:** Bjorn's decision in the order review: the file, design/V1_LAYOUT.md and the JLCPCB order should say the same.
- **Alternatives:** leave the file and pick the stack on the order form only; order the 1.78 mm stack as a custom build.
- No copper changed. DRC was not run again after this (the rules do not depend on the stack).

## 73. JLCPCB order-number mark under the Pico (Dec 27)
- **What:** board_setup.pas RunJlcMark put the free text `JLCJLCJLCJLC` on the top silkscreen, 1.0 mm high, 0.15 mm stroke,
  centred at (30.5, 91.55) mm, box 24.5 to 36.5 mm wide: between the Pico's pin rows, no pad there and no via within 1.3 mm.
  Order with "Specify a location" so JLCPCB prints its order number on this text.
- **Why:** Bjorn's decision: the number must not land on the bottom artwork, logo or title; the Pico covers this spot.
- **Alternatives:** pay for "Remove order number"; let JLCPCB choose the place.
- DRC unchanged at 54. Board saved locally.

## 74. Five small GND vias brought up to 0.52 / 0.25 mm (Dec 27)
- **What:** the five 0.458 / 0.203 mm GND vias (near U3 at (9.63, 48.88), (9.65, 46.48), (12.83, 48.39), (17.65, 48.01) and
  near C2 at (54.29, 60.93) mm) are 0.52 / 0.25 mm now. Two stayed in place; three were nudged by 0.04 to 0.05 mm to keep
  0.15 mm clearance, with their four GND stubs laid to the new centre. Tightest: the via under U3 pin 12, 0.154 mm to the
  OV2_3V3 bottom track and 0.155 mm to the +3V3_TGT via.
- **Why:** Bjorn's decision: one minimum via size on the board; the via rule (hole >= 0.25, diameter >= 0.50 mm) is met.
- **Alternatives:** relax the rule to 0.45 / 0.20 mm; leave the five DRC items.
- DRC 54 -> 49 (48 SMD neck-down, 1 silk to mask); via style 0. viapad.py check = 0. Board saved locally.

## 75. Fabrication files in fab/ (Dec 27)
- **What:** Gerber (RS-274X, mm, 4:4) and NC drill files generated in Altium (File > Fabrication Outputs) and copied to the
  tracked folder `fab/` with a zip for JLCPCB and a README. 4 copper layers (the two planes are negative files .GP1 / .GP2),
  mask, paste, silkscreen, outline (Altium's profile .GM, renamed .GKO), drill.
- **Why:** blocker B1 of the order review: no fabrication data existed. Bjorn's decision: commit them in fab/.
- **Checked:** 464 drill hits = 464 holes in the board file (position and size); 237 + 196 paste openings = one per SMD pad;
  every layer drawn with pygerber and looked at; TP4 has its mask opening on both sides.
- **Not checked:** how JLCPCB reads the negative plane files and the outline: look at its preview after upload.
- **Alternatives:** keep the files local; attach the zip to a GitHub release. Gerber X2 was not used: plain RS-274X with
  Altium's standard extensions is the safer choice for the fab's reader.

## 76. Ordering rebuilt around a DigiKey cart for 2 boards (Dec 27)
- **What:** design/V1_DIGIKEY_CART.csv (50 lines, 429 pieces: 48 part lines + J1 cable housing and leads) and
  design/V1_ORDERING.md rewritten: JLCPCB = 5 bare boards + stencil, DigiKey = all parts, hand soldering. The JLCPCB
  assembly list stays in the document as "not used".
- **Spares:** resistors, capacitors, diodes, LEDs, FETs 10 %, at least 2; ICs, inductor, crystal 1; Pico, connectors,
  switch, jacks none.
- **Part choices carried over from the review:** Pico H SC0917, P2 Wurth 61300211121, one 1 uF 50 V line
  (CL21B105KBFNNNE), 10 uF Taiyo Yuden GMK316AB7106KL-TR, 22 uF Murata GRM31CR71A226KE15L, Y1 7M-16.000MAAJ-T.
- **Why:** Bjorn's decisions Dec 27: parts for 2 boards, DigiKey in one cart, Mouser as backup.
- **Not checked:** DigiKey stock and price (the site refuses automated access); 31 lines have no DigiKey number and are
  matched by manufacturer part number in the upload.

## 77. CAN terminator = plug on P4; "Debugging process" section (Dec 27)
- **What:** no terminator on the V1 board. A 120 ohm resistor in a 2-pin socket plugs onto P4 pins 5 and 6 (CAN_L, CAN_H).
  README has a new section "Debugging process" with one table row per use case (bare board without terminator, board with
  its own terminator, live stack, no PC, USB only); docs/07 7.3 and docs/06 updated.
- **Why:** Bjorn's decision (review M4): OBC Rev2 plus the debugger has no terminator; the plug needs no board change and
  keeps the fab files final.
- **Alternatives:** 120 ohm with a solder jumper or with a header and shunt on the board (top side above P4 has room;
  kept for a V2); no terminator.

## 78. 5 V jacks tolerate a 12 V lead: D5, D6 = SMBJ13A, R61, R65 = 220 k (Dec 27)
- **What:** D5 (+5V_PSU) and D6 (+5V_RF_PSU) SMBJ5.0A -> SMBJ13A; eFuse enable dividers R61 / R65 100 k -> 220 k (over
  R62 / R66 100 k). Same footprints: values only, in gen_sheet2.py (sheets 2 and 6 regenerated, verify_gen 115/115), in
  the board file (board_setup.pas RunTvs13), bom.py / V1_BOM.csv, the DigiKey cart and docs 02 / 03.
- **Why:** review M9, Bjorn's decision. A 12 V lead in a 5 V jack made the SMBJ5.0A conduct (breakdown 6.4-7.0 V) at about
  9 W until it failed. SMBJ13A (breakdown 14.4-15.9 V) does not conduct at 12 V.
- **Math (TPS2596 datasheet SLVSET8A):** divider k = 100 / (220 + 100) = 0.3125. V_UVLO rising 1.20 V (1.18-1.22) ->
  on at 1.20 / k = 3.84 V (3.78-3.90). Falling 1.10 V (1.08-1.13) -> off at 3.52 V (3.46-3.62). EN pin at the 21.5 V
  clamp: 21.5 x k = 6.7 V; at 12 V steady: 3.75 V. With 100 k / 100 k the EN pin would see 10.75 V at the clamp.
- **Cost:** margin on the eFuse IN pin (21 V abs max) during a surge: clamp 21.5 V at the full rated pulse (27.9 A)
  instead of 9.2 V; about 5 V of margin at a few amps. Same as the 12 V rail (D7). The target is protected by the eFuse
  output clamp (5.7 V, 5 us) and the mux OV (5.75 V) as before.
- **Alternatives:** keep SMBJ5.0A and replace the diode after a mistake; procedure only. The 3V3 jack has no such fix.
- No copper or silkscreen changed: fab files stay valid. V1_BOM_JLCPCB.csv / V1_ORDER.csv (not used) were not updated.

## 79. Upload checks at JLCPCB and DigiKey (Dec 27)
- **What:** fab zip uploaded to the JLCPCB quote page; DigiKey cart uploaded as a guest list. Results written into
  V1_ORDERING.md sections 1 and 2 and the Note column of V1_DIGIKEY_CART.csv. LED D1-D3: wrong DigiKey number removed
  (732-1206-1-ND is a Wurth inductor) in bom.py, V1_BOM.csv, the cart and the ordering table.
- **Result:** JLCPCB: "Detected 4 layer board of 110x61mm"; the Gerber viewer needs a sign-in, so the negative inner
  planes are not yet seen. DigiKey: 37 of 51 lines in stock, 12 with 0 in stock, SMBJ5.0A / SMBJ13A not matched by the
  bare number.
- **Open:** substitutes for the 12 lines; inner planes in the viewer. No order placed, nothing put in a cart.

## 80. Substitutes for parts without DigiKey stock (Dec 27)
- **What:** eight generic lines in the DigiKey cart changed to in-stock equivalents (table in V1_ORDERING.md section 2):
  1 uF -> TDK C2012X7R1H105K085AC, 10 uF -> Samsung CL31B106KLHNNNE, 22 uF -> Samsung CL31B226KPHNNNE, BAT54A -> onsemi
  BAT54ALT1G, 4.7 V zener -> onsemi BZX84C4V7LT1G, 100 k / 470 k / 100 ohm -> Yageo AC0805FR-07 series. U9 -> TLV70433DBVT
  (same part, small reel). bom.py / V1_BOM.csv follow for the diodes, resistors and U9.
- **Why:** 12 cart lines had no DigiKey stock. Rule agreed with Bjorn: same value, same or better tolerance and voltage,
  same package, X7R stays X7R, known maker.
- **Not done:** no substitute datasheet opened (values from distributor descriptions). U13 AP63203WU-7 has no stock at any
  authorized distributor seen; J1 housing GHR-12V-S and U2 TCAN330GDCNR (Mouser, 71) are open; SMBJ13A maker open.

## 81. U13 buck converter: same part from LCSC (Dec 27)
- **What:** AP63203WU-7 stays. It is bought at LCSC (C780769, 75 in stock, $1.45) instead of DigiKey. Cart note and
  ordering table changed; no schematic or board change.
- **Why:** no stock at DigiKey (June 2027), Mouser, Newark, TME, Future; the automotive twin AP63203QWU-7 is out too.
- **Alternatives:** a different converter. Rejected for now: FB is tied to the output on the board, so only a fixed 3.3 V
  part with the same six-pin order drops in; the adjustable AP63200 / AP63201 would give 0.8 V. No other maker checked.
  Leaving U13 off the board (bench jacks still work) is the fallback.

## 82. J1 pinout: ordered as built, port is v1.0-draft (Dec 27)
- **What:** Bjorn's decision: V1 is ordered with the J1 pin order as it is. README and docs/01 now call the port
  "v1.0-draft" and tell board designers not to copy it before v1.1 is agreed. No board, silkscreen or schematic change.
- **Why:** nothing mates with J1 yet and P3 / P4 carry the same signals, so V1 works as a bench tool either way; a re-route
  now would hold the order for a decision that needs Alex.
- **Open for v1.1 (review M1, M2, M3, M5):** 12 V between two 5 V pins, two ground pins for four rails, cable definition,
  UART and BOOT. Cost of deciding later: a debugger revision or an adapter cable if v1.1 differs.

## 83. D5-D7: Bourns SMBJ13A (Dec 27)
- **What:** the 13 V TVS diodes are bought from Bourns (Mouser 652-SMBJ13A) instead of Littelfuse. Cart, bom.py /
  V1_BOM.csv, ordering table, datasheet list. Same footprint (DO-214AA), no schematic or board change.
- **Why:** Littelfuse SMBJ13A has no stock at Mouser and DigiKey did not match the bare number; Bjorn chose Bourns.
- **Check (Bourns SMBJ datasheet, electrical table):** V_RWM 13 V, V_BR 14.4-15.9 V at 1 mA, I_R 1 uA, V_C 21.5 V at
  28.0 A (10/1000 us), 600 W. Identical to the values used in changelog 78, so the margin to the eFuse (21 V abs max)
  is unchanged: nil at the full rated pulse, about 5 V at a few amps.

## 84. One order file per seller (Dec 27)
- **What:** design/V1_DIGIKEY_CART.csv renamed to V1_ORDER_DIGIKEY.csv and split: V1_ORDER_MOUSER.csv (U2 TCAN330GDCNR,
  U9 TLV70433DBVT, D4 SMBJ5.0A, D5-D7 Bourns SMBJ13A, 100 ohm AC0805FR-07100RL) and V1_ORDER_LCSC.csv (U13 AP63203WU-7
  C780769, J1 cable housing GHR-12V-S C489720). README and V1_ORDERING.md link the three files.
- **Why:** Bjorn's decision; the parts DigiKey lacks or does not match are bought where they are in stock, and each file
  uploads as is.
- **Not checked:** Mouser's own site (stock and order numbers come from Findchips); DigiKey stock of the LED.

## 85. Schematic title blocks filled in (Dec 27)
- **What:** all six sheets: project "Squid Debugger", a title per sheet, ENG B. Bengtsson, DSN BB + A. Jaber, dates
  12/27/26, CHK "-", drawing number SQD-DBG-V1-SCH, BOM V1_BOM.csv, FAB fab/, PCB DebugBoard, ASSY and CAGE N/A, scale
  NTS, REV V1. Written by the new tools/titleblock.py, which edits only the title block records IN PLACE (sheet
  parameters and three labels); it does not regenerate, so Bjorn's hand layout of the sheets stays.
- **Why:** the template placeholders (*, <SCH DWG NO>, "ItemRevision not interpreted") were on every sheet.
- **Limits:** REV was an Altium 365 release field (=ItemRevision): replaced by the plain text V1. The address lines sit
  under the template's Altium logo, so only "ASU" is shown. Project / document revision still come from version control
  (a git hash that overruns its box). The Altium logo is part of the sheet template: replace it by hand if wanted.
- **Check:** verify_gen 115/115 errors=0, verify_sheet1 46/46 errors=0; only records 41 and 4 differ; seen in Altium.

## 86. Title block: DSN name, revision fields removed (Dec 27)
- **What:** DSN reads "B. Bengtsson + A. Jaber" (Arial Narrow 6 pt, added to each sheet's font table, so it fits the box).
  The values under PROJECT REVISION, DOCUMENT REVISION and DESIGN ITEM are blank (the labels =VersionControl_... and
  =Item were replaced by a space); the three headings stay. tools/titleblock.py.
- **Why:** Bjorn's request; the version-control fields showed a long git hash that overran its box.

## 87. Schematic pictures renewed (Dec 27)
- **What:** screenshots/V1_sheet1..6 PNGs are Bjorn's own Altium screenshots of the six sheets (filled title blocks,
  SMBJ13A / 220k values, his hand layout); V1_schematic.pdf is built from the same six pictures (image PDF, not vector).
- **Why:** the old pictures showed the values and title blocks from before Dec 27.

## 88. Substitute parts checked against datasheets (Dec 27)
- **What:** the eight substitutes of change 80 were read from the makers' datasheets / product pages: onsemi BAT54ALT1G and
  BZX84C4V7LT1G (pinout and ratings match), Yageo AC0805FR-07 (1 %, 1/8 W, 150 V), TDK C2012X7R1H105K085AC, Samsung
  CL31B226KPHNNNE and CL31B106KLHNNNE incl. DC bias curves. Table in V1_ORDERING.md section 2.
- **Result:** no change to schematic, board or order files. Switch-over droop with the capacitance under bias: 3.3 V rail
  2.87 V (was 2.89 V), 5 V rail 4.35 V (was 4.41 V). The 10 uF part keeps 4.7 uF at 12 V (TDK CGA5L: 6.0 uF).
- **Limits:** the TDK 1 uF part is "not recommended for new designs" at TDK; the Murata 22 uF first chosen was not compared.
- **Also (Dec 27):** the repo folder moved to Documents/squid-debugger (see CLAUDE.md); no design change.

## 89. Inner plane Gerbers made positive (Dec 27)
- **What:** fab/DebugBoard.GP1 and .GP2 are positive files now: a dark region filling the board outline, then Altium's
  own drawing under clear polarity (%LPC%). New tool tools/plane_positive.py does it and rebuilds the zip.
- **Why:** JLCPCB's Gerber viewer showed Inner1 / Inner2 inverted (black, only the clearances drawn). Altium plots planes
  negative and says so only in a comment (TF.FilePolarity,Negative), which the viewer does not read. Ordering on the hope
  that the fab's engineer turns them round by hand was not worth the risk of a board without ground planes.
- **Alternatives:** an order remark "GP1 / GP2 are negative" (depends on a person); Gerber X2 or ODB++ output from Altium
  (new output set to check from scratch); planes turned into signal layers with pours (a board change).
- **Check:** render of both files (pygerber) = solid copper, clearances at pins, jacks and board edge; the tool is
  idempotent; zip holds the same 12 files. Bjorn uploaded the new zip the same day: Inner1 and Inner2 show as filled planes in JLCPCB's viewer.

## 90. Via holes 0.25 -> 0.30 mm (Dec 27)
- **What:** the 128 vias of 0.52 / 0.25 mm are 0.52 / 0.30 mm (board_setup.pas RunHole030: hole size only, no copper
  moved). Altium rule MinimumAnnularRing 5 -> 4 mil (the ring is 0.11 mm = 4.3 mil). Board saved; Gerber and NC drill
  made again; fab/ and the zip renewed (planes converted with plane_positive.py).
- **Why:** on the JLCPCB quote page a hole under 0.3 mm adds 37.55 USD (min via 17.10 + 4-wire Kelvin test 16.98 +
  TG155 3.47), on boards of about 47 USD. With 0.30 mm the standard option "0.3mm/(0.4/0.45mm)" applies.
- **Alternatives:** pay the surcharge; via pads up to 0.56 mm to keep a 5 mil ring (copper moves next to the TPS2121,
  tightest gap there is 0.154 mm).
- **Check:** RunHole030 128 changed / 273 left; DRC 49 as before (48 neck-down, 1 silk to mask); drill table 0.30 x 284,
  464 holes; top / bottom copper, mask, paste and silk files differ from the last run only in the header stamp; plane
  clearances grew 1.012 -> 1.062 mm. viapad.py check now lists 4 GND vias (C24-2, C25-2, C30-2, R28-2) whose hole edge is
  0.08 to 0.10 mm from the pad (rule 0.10): left as they are, the vias are plugged and covered by solder mask.
- **Also:** order settings corrected to what the quote page offers (Plugged instead of Tented, Remove Mark, stencil).

## 91. Parts for the CAN terminator plug (Dec 27)
- **What:** two lines added to V1_ORDER_MOUSER.csv: Yageo MFR-25FBF52-120R (120 ohm 1 %, 1/4 W, axial) x 4 and Wurth
  61300211821 (1x2 socket strip, 2.54 mm) x 3. The DigiKey list was uploaded and checked the same day: 44 lines, all
  matched and in stock, 134.47 USD.
- **Why:** the plug-in terminator of changelog 77 had no part numbers. Mouser, not DigiKey: stock at Mouser could be read
  (24,082 and 2,766); DigiKey blocks the lookup and a Mouser order is placed anyway.
- **Not checked:** the socket datasheet was not read; it is the mating part of the same Wurth 2.54 mm family as P4.

## 92. Mouser and LCSC carts made (Dec 27)
- **What:** Mouser BOM uploaded: 7 lines, all matched (Littelfuse SMBJ5.0A, Bourns SMBJ13A) and in stock; shared cart link in
  V1_ORDERING.md. LCSC cart: AP63203WU-7 x 5 (was 3; Bjorn's choice) and GHR-12V-S x 5, as in V1_ORDER_LCSC.csv: 7.67 USD of parts + 8.38 USD
  shipping (10-18 business days) + 3 USD handling fee = 19.05 USD.
- **Tried and dropped:** 11 converters + 10 housings lift the parts over 15 USD and waive the handling fee (23.61 USD in
  all). Bjorn chose 5 converters and 5 housings instead.

## 93. Order review verdict: GO (Dec 27)
- **What:** ORDER_READINESS_REVIEW.md carries a "Current verdict: GO" note above the unchanged morning review; README status
  says GO, ready to order. README also got the Altium 365 link, the tagline and "Changes from V0" with "Why so many components?".
- **Why:** all four blockers fixed, upload preview and the three parts carts checked (entries 71 to 92).
- **Left:** approve JLCPCB's production file after paying; J1 stays "v1.0-draft".

## 94. Last check before ordering (Dec 28)
- **Checked, read-only:** zip = the 12 files in `fab/`; board file on disk = the committed one; all 464 drill hits match the
  board's holes in position and size; both planes positive; 161 parts on the board = 161 in the BOM; every part except the
  four mounting holes is in exactly one order list with enough for two boards; J1 pin nets as documented.
- **Found, not blocking:** eFuse thermal pads have 4 / 1 / 1 / 0 vias (U15 / U14 / U17 / U16) where TI shows six; four GND
  vias 0.08-0.10 mm from a pad (plugged). Both accepted for V1.
- **Docs corrected:** V1_ORDERING.md (Mouser 7 lines / 43 pieces, LCSC 10 pieces, material TG135, the cart as placed on the
  club account); docs/06 open items (routing, artwork, part numbers ticked; eFuse vias noted).

## 95. Bench procedure rewritten (Dec 28)
- **What:** docs/07 is now step by step: five rules, bench hookup, powered stack, CAN terminator (table moved here from the
  README), first power-up, cable and adapter wiring, troubleshooting, firmware notes. README keeps a short pointer.
- **Corrected:** (1) "an accidental ON is harmless" in a live stack was wrong (review M6: today's boards tie the header 3.3 V to
  the stack rail). (2) Supply limits 3.4 / 5.2 / 12.5 V: the old 5.0 V limit came from the SMBJ5.0A no longer on the 5 V jacks, and
  13.0 V was above the 12 V rail's lowest trip point (12.9 V). (3) Unplug J1 before USB, not after. (4) Switch-over test limits
  2.87 / 4.35 V, DC-coupled; the old 3.0 V limit was the switch-over point itself, before any droop. (5) Limiter test with USB
  unplugged (review m3). (6) No PC tool or V1 firmware exists yet: rails are turned on with SW1.
- **Not tested:** no board has been built, so nothing in the procedure has been run on hardware.

## 96. Release v1.0.0 (Dec 28)
- **What:** first public release, tagged v1.0.0; the board is ordered. Licence CERN-OHL-P-2.0 (agreed with Alex). `reference/Notes.docx`
  and the TI datasheet excerpt removed. docs/04 describes the demo code from the design film.
- **Found:** the demo checks the 3.3 V rail after 10 ms, but the ADC filter (3.3 ms) then reads 2.98 V, under its 3.0 V limit: it would
  turn a good rail off. Noted in docs/04 (use 40 ms); code not changed, because the film shows those lines.
- **Not tested:** no V1 board has been built yet.
