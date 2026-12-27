# 6. Open items before ordering boards

## Schematic / BOM
- [x] **CAN termination**: decided Dec 27 2026 for V1: no board change; a 120 Ω resistor in a 2-pin plug on P4 pins
      5 and 6 (docs/07 §7.3, README "Debugging process"). For a V2: 120 Ω with a 2-pin header and shunt near J1.
- [ ] **Ioff buffers on SWO / UART_RX** (or all debug lines), so a powered target cannot feed an unpowered Pico
      (about 3 mA per line today, see docs/02 §2.8).
- [ ] Optional: eFuse `FLT` pins wire-ORed to Pico GP22, so firmware sees an over-current directly.
- [ ] Optional: D7 SMBJ13A → SMBJ12A (clamps at 19.9 V instead of 21.5 V; the eFuse's maximum is 21 V).
- [ ] **Real MPNs for the generic parts** (0805 resistors, 100 nF caps) in ActiveBOM.
- [x] **BOM xlsx U4/R5 fixed (#2):** U4 = MIC2544-1YMM-TR (active-high EN, EN tied to VBUS), R5 = 576 Ω (0.40 A).
- [ ] **Fix the TCAN330 workspace component** (CMP-031-00060-1): set TXD = Input, RXD = Output, so "Update from
      Libraries" doesn't undo the local fix.
- [x] **Crystal Y1** is TXC 7M-16.000MAAJ-T (18 pF; the old code 7M-16.000MAHL-T does not exist). C7/C8 = 22 pF checked, kept (Dec 27).
- [ ] **Verify the BAT54A/BAT54C pinout** against Nexperia's datasheet (the vendor symbols match the standard pinout).
- [ ] **2N7002-7-F footprint:** uses 2.03 mm pad pitch; consider the standard SOT-23 footprint (`SOT95P230X110-3N`).
- [ ] Optional: `100` → `100R` style values, so ohms are unambiguous.
- [ ] Optional: rail LEDs on the `_TGT` rails.
- [ ] Remove the dead `%TEMP%` library links from the project file.
- [ ] Upload `SquidDebugger_V1.IntLib` to the SDSL Altium 365 workspace (Library Importer) and swap the parts to
      workspace items.

## Team decisions
- [ ] Alex/team sign-off on the **port rule** (J1 power pins are target inputs at lowest priority).
- [ ] Confirm the OBC Rev2 P1 2×6 header function.
- [ ] Measure per-rail current of real targets (each bench rail is limited to 0.9 A; J1 contacts are rated 1 A).

## PCB (161 parts placed; routed Dec 18 2026, open list in design/ROUTING_RECORD.md)
- [ ] At routing: copper under each eFuse thermal pad per TI's layout (2.95 × 4.90 mm under the mask, six 0.33 mm vias
      on a 1.3 mm grid to the ground plane). The footprint itself is checked against TI (changelog #36).
- [ ] **Routing**, after sign-off on the placement (`design/V1_LAYOUT.md`).
- [ ] Bottom-side height: the eFuses are 1.7 mm tall. Confirm the standoff height with the flight-stack envelope.
- [ ] L1 footprint origin (workspace part) is far from its pads; fix it in the workspace library.
- [ ] Re-check J1 footprint orientation against the target boards.
- [ ] New bottom-side silkscreen artwork (mantis + ladybug), after everything else.

## Bench
- [ ] Run the bring-up tests in [docs/07](07-bench-procedure.md): current-limit test per rail and the hot-plug glitch test.
