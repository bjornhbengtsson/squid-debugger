# Squid Debugger V1: order-readiness review

Dec 27 2026 · reviewed at `main` = `94f6748` (board fully routed 369/369, finishing pass done) · read-only review, no design file was changed or saved.

> **Current verdict: GO (Dec 27 2026, evening).** The board is ready to order. The text below is the review as written
> that morning (verdict then: NO-GO) and is kept unchanged. What changed since:
> - **Blockers:** B1 fabrication files are in [`fab/`](../fab/README.md); B2 TP4 mask opening, B3 crystal Y1 and B4 paste
>   rule are fixed in the board.
> - **Majors:** M9 (5 V jack diodes), M13 (outline), M14 (vias in pads), M15 (layer stack) and the small vias are done
>   (smallest via now 0.52 / 0.30 mm); M4 (CAN terminator) is a plug on P4.
> - **Upload checks:** JLCPCB detects 4 layers, 61 x 110 mm; its viewer shows the outline and both inner planes filled.
>   DRC 49 = 48 neck-down + 1 silk to mask, accepted.
> - **Parts:** DigiKey (44 lines), Mouser (7) and LCSC (2) carts matched line by line and in stock; the eight substitutes
>   were read at the makers. Parts are soldered by hand, so the JLCPCB assembly items no longer apply.
> - **Accepted as built:** J1 pin order is "v1.0-draft" (M1 to M5 are settled with Alex before any target uses J1); four
>   GND vias 0.08 to 0.10 mm from a pad (vias plugged).
> - **Still to do after paying:** approve JLCPCB's production file against `fab/` (inner planes above all).
>
> Details: changelog entries 71 to 93 and [V1_ORDERING.md](V1_ORDERING.md).

## 1. Verdict when reviewed: NO-GO (superseded, see the note above)

The copper is electrically clean and no finding needs re-routing of the power or signal design. The board is not ready to order because the fabrication data does not exist yet, one jack pad has no solder-mask opening, the paste layer is wrong for a stencil or JLCPCB assembly, and one BOM part cannot be bought. These are hours of work, not a redesign.

Separately, the J1 pinout should not be published as "the Squid Standard Debug Port" as built. No current SquidSat board carries that connector, so the pin order can still change at no cost to anyone else, and it should (section 7).

| Question | Answer |
|---|---|
| Order bare PCBs now? | No. Fix B1, B2 (and B4 if a stencil or assembly is ordered), then generate and inspect Gerbers. |
| Order parts now? | No. Fix B3 and M9-M11 first; use the JLCPCB/LCSC substitutions. |
| Freeze the J1 pinout as a standard? | No. Decide M1-M5 with Alex and the team first. |
| Hand assembly (BOM notes) or JLCPCB? | Bjorn chose JLCPCB on Dec 27. Recommended: JLC assembles the top side, the rest by hand (section 9). |

How this review was done: setup by the lead (git state, netlist rebuild, DRC run in Altium), then six independent reviewers in parallel, one per area. Every blocker and major below was cross-checked by the lead against the netlist, the board file or the downloaded datasheet. "CONFIRMED" means that check passed; "PLAUSIBLE" means the evidence is real but the consequence was not proven.

Setup facts:
- Working tree clean, `main` = `origin/main` = `94f6748`. The open board is the `hardware/` copy.
- Netlist rebuilt with `tools/schnet.py` and merged by net name: 161 parts, 125 nets.
- DRC rerun Dec 27: 52 violations = 4 via style, 47 SMD neck-down, 1 silk to solder mask. Same as recorded. 0 unrouted, 0 clearance, 0 short.

## 2. Blockers

### B1. No fabrication outputs exist, and the OutJobs cannot produce them (CONFIRMED)
- `hardware/Fabrication.OutJob`, `Assembly.OutJob` and `Documentation.OutJob` are an unmodified template. Gerber, NC Drill and ODB++ are disabled (`OutputEnabled2..4=0`), container paths point to `C:\Users\chris.carlson\...`, and the documentation print refers to `PCB1.PcbDoc`.
- `hardware/Project Outputs` holds only the DRC report. Nobody has looked at Gerbers of the routed board; B2, B4, M12 and M14 are exactly the kind of fault that only shows there.
- **Fix:** File > Fabrication Outputs > Gerber X2 + NC Drill (metric) from the PcbDoc, then check in a viewer: 4 copper layers, planes not inverted, outline present, TP4 mask, paste.
- Expected drill table from the board file: 0.203 ×4, 0.25 ×122, 0.30 ×159, 0.33 ×17, 0.40 ×100, 1.0 ×40, 1.02 ×2, 1.1 ×12, 3.2 ×4 (plated), 5.45 ×5 (plated). No NPTH, no slots.

### B2. TP4 (+5V_RF_PSU banana jack) has no solder-mask opening (file data CONFIRMED, Gerber effect PLAUSIBLE)
- Pad TP4-1: manual solder-mask expansion = −100000 mil (−2540 mm), manual paste expansion the same. TP1, TP2, TP3 and TP5 use the rule (+0.05 mm).
- `screenshots/V1_pcb_bottom.jpg` (Nov 29) already shows that jack differently from the other four.
- Not seen: how Altium plots that value. It should give no opening on either side, so the jack could not be soldered.
- **Fix:** TP4 pad properties > Solder Mask Expansion = Rule.

### B3. Crystal Y1 `7M-16.000MAHL-T` cannot be ordered (CONFIRMED; BOM fix, no board change)
- Schematic and `design/V1_BOM.csv` line 44 say `MAHL-T`; `reference/datasheets.md:24` and `reference/parts.yaml:136` say `MAAJ-T` (18 pF).
- TXC 7M datasheet Rev 1.09, ordering table: load codes B 6, Y 7, V 8, C 9, Q 10, E 12, I 16, J 18, K 20 pF. There is no "L". DigiKey and JLCPCB return no result for `MAHL-T`.
- C7/C8 = 22 pF gives a load of about 11 pF + 3-5 pF stray = 14-16 pF. That suits an 18 pF crystal better than a 22 pF one. Estimated pull +10 to +20 ppm; MCP2515 allows 1.7 % node-to-node, so CAN is unaffected.
- **Fix:** order `7M-16.000MAAJ-T` (DigiKey 887-1125-1-ND). For JLC assembly: YXC X322516MRB4SI (LCSC C70562, 18 pF). Correct the schematic comment. Keep C7/C8. Bench check: 2.000 MHz on U6 pin 3 (CLKOUT).

### B4. Paste mask expansion rule is +10 mil per side (rule CONFIRMED; blocker only with a stencil or JLCPCB assembly)
- Rule `PasteMaskExpansion`, scope All, +10 mil (+0.254 mm). 371 pads follow it; 120 pads from the "-MFG" footprints are manual 0.
- Effect: U9 SOT-23-5 apertures overlap (0.59 mm pads at 0.95 pitch become 1.10 mm); U6 SOIC-18 leaves 0.06 mm between apertures; every 0805 aperture is 0.5 mm oversize.
- **Fix:** set the rule to 0 (or −1 to −2 mil) and regenerate the paste layers. Irrelevant if every joint is hand-soldered with wire solder.

## 3. Major: decide or fix before ordering

### Port and system level

**M1. +12V (J1 pin 3) sits between +5V (pin 2) and +5V_RF (pin 4)** (geometry CONFIRMED, damage PLAUSIBLE)
- Nets `+5V_TGT: J1.2 P3.2`, `+12V_TGT: J1.3 P3.3`, `+5V_RF_TGT: J1.4 P3.4`. Pad gap on J1 is 0.65 mm; P3 repeats the order on 2.54 mm pins.
- An adjacent short puts up to 0.97 A at 12 V onto a 5 V rail. The `_TGT` nets have no clamp, and C34/C35/C37/C38 are 10 V parts.
- **Fix:** reorder the power half (table in section 7.3). Cost now: re-route four power nets and GND at J1 and P3, silk and docs.

**M2. J1 ground return is under-rated** (CONFIRMED, found independently by two reviewers)
- JST eGH: 1.0 A per contact at AWG 26. The cable has two GND contacts (pins 5, 6); the header tabs J1.13/14 are solder tabs and are not in the cable.
- 4 rails × 0.90-0.95 A = 3.6-3.8 A, so 1.8-1.9 A per GND contact. The documented 0.8 A per rail still gives 1.6 A.
- **Fix now:** port rule "sum of all J1 rail currents ≤ 2.0 A (AWG 26) / 1.6 A (AWG 28)"; correct `docs/01` rule 4. A third GND needs a larger connector.

**M3. The J1 cable is not defined anywhere, and a mirrored cable puts +12V on SWCLK** (absence CONFIRMED, hazard PLAUSIBLE)
- No housing, contact or cable in the repo or BOM. Two identical GH housings on parallel wires with both latches up map pin 1 to pin 12.
- Mirrored cable with the as-built pinout: +3V3→MCU_RESET, +5V→SWDIO, +12V→SWCLK, +5V_RF→SWO.
- **Fix:** BOM line (2× GHR-12V-S + 12 pre-crimped leads), pin N to pin N, and a continuity check (1-1, 3-3, 12-12, 3 open to 10) before the first rail is enabled.

**M4. No CAN termination on the debugger** (CONFIRMED by three reviewers)
- `CAN_H: J1.7 P4.6 U2.7`, `CAN_L: J1.8 P4.5 U2.6`, nothing else. Open and unchecked in `docs/06-open-items.md:4`.
- OBC Rev2 has no terminator either, so OBC + debugger on the bench has zero. EPS V1 (R63) and antenna Rev1 (R14) each have a fixed 120 Ω.
- **Fix:** add 120 Ω + jumper between CAN_H and CAN_L near J1, default open. Workaround without a board change: 120 Ω in a 2-pin plug on P4.5/P4.6.

**M5. No current SquidSat board has the JST-GH port; UART and BOOT are not on J1** (CONFIRMED from the target netlists)
- OBC Rev1/Rev2 (P1), EPS V1 (P3) and antenna Rev1 (P1) all use one 2×6 2.54 mm header: 1 GND, 2 +5V/NC, 3 SWCLK, 4 CAN_L, 5 SWO, 6 CAN_H, 7 SWDIO, 8 UART_RX, 9 RESET, 10 UART_TX, 11 +3V3, 12 BOOT.
- Only the older antenna REV0 had BM12B-GHS-TBT. The team's PDR deck says it plans to change debug ports "for ones that can handle more current".
- On the debugger, UART is only on P2 (2 pins, no GND pin). Every existing board needs an adapter from P2 + P3 + P4, and BOOT has no source.
- **Fix:** decide with the team: either add this 2×6 header to the debugger (one ribbon cable, no adapter), or get a written commitment to JST-GH on the next board revisions and build the adapter. This also closes the open question in `CLAUDE.md` and `docs/06`: OBC P1 is its debug header.

**M6. "Target ORs debug power in at lowest priority" is false on every existing board** (CONFIRMED from the target netlists)
- OBC Rev2: P1.11 = `EPS_+3V3`, the stack rail and the mux input. EPS V1: P3.11 = `3.3V EPS`, tied to the bus rail by R72 (0 Ω). Antenna Rev1: P1.11 = `+3.3V`, P1.2 = `+5V`, direct.
- With a board in the stack, turning a debugger rail on back-feeds or parallels the stack rail. The debugger survives (TPS2121 blocks reverse current, 0.9 A limit) and rails are off by default.
- `docs/07` §7.2 says the port rule "makes an accidental ON harmless". That is wrong.
- The cited model is also backwards: on the OBC, USB (TPS2113A IN1) has priority over EPS (`CLAUDE.md` line 48, `docs/01` line 49).
- **Fix (docs):** rails must be OFF whenever the target is in a stack; make the in-stack adapter without power wires; keep the lowest-priority rule as a requirement on future targets only.

**M7. MCU_RESET must be open-drain in firmware** (circuit CONFIRMED)
- Every target has open-drain sources on the reset net: OBC TPL5010 watchdog + button, EPS TPS3813K33 supervisor + button. A Pico pin driving high through 100 Ω + 22 Ω against them is about 27 mA.
- `docs/04` already says low or Hi-Z only. Make it a hard rule; debugprobe's reset pin already works this way.
- Related: GP4's reset-state pull-down (50-80 kΩ) loads MCU_RESET while the Pico is in reset or BOOTSEL. Fine with a 10 kΩ target pull-up (≥ 2.75 V), marginal with only an MCU-internal pull-up. Port rule: target pull-up ≤ 10 kΩ.

### Power input abuse

**M8. No reverse-polarity protection on the banana jacks** (PLAUSIBLE)
- `+x_PSU` goes straight to the TVS, the eFuse IN, the dividers and the BAT54C anodes. On reversal the TVS conducts forward at about −1 V.
- TPS2596 IN absolute minimum is −0.3 V (SLVSET8A §7.1); the datasheet gives no negative-current rating, so survival is unknown. PR1 is held near −0.6 V at < 0.4 mA.
- **Fix:** accept and document (polarity silk at each jack, the 1.2 A supply limit in `docs/07` made mandatory), or add a series P-FET per jack ahead of the TVS.

**M9. 12 V plugged into the 3V3, 5V or 5V RF jack destroys that jack's SMBJ5.0A** (CONFIRMED by arithmetic)
- SMBJ5.0A breakdown 6.40-7.00 V. A 12 V supply at 1.2 A is clamped near 7.3 V: about 9 W continuous in an SMB. Everything downstream survives (eFuse clamps, OV1 turns the mux off, PR1 is zener-clamped).
- **Fix for the two 5 V jacks:** D5, D6 → SMBJ13A and R61, R65 → 220 k (UVLO 3.84 V on / 3.52 V off; EN pin 6.7 V at the 21.5 V clamp, under 7 V). The 3V3 jack has no such fix: accept and document.

### Parts and assembly

**M10. U1 is listed as the bare Pico with nothing to mount it** (CONFIRMED)
- Footprint `RASPBERRY_PI_PICO` is 40 plated 1.0 mm holes; there are no castellation pads. BOM line 34 is SC0915 with no header line.
- **Fix:** buy SC0917 (Pico H), or add 2× 1×20 headers (and sockets if the Pico should be removable).

**M11. Nine DigiKey lines are out of stock or obsolete (reviewer's look-up, Dec 27; not re-queried by the lead)**
- Lines 3, 4 (obsolete), 5, 6, 8, 11, 29, 35, 39: 1 µF caps, the 10 µF and 22 µF output caps, SMBJ5.0A, BAT54A,215, 100 k, TCAN330GDCNR, TLV70433DBVR.
- **Fix:** buy at LCSC/JLCPCB. Substitutes: lines 3+4 → CL21B105KBFNNNE (C28323); line 5 → GMK316AB7106KL-TR (C454102); line 6 → GRM31CR71A226KE15L (C91604).
- Zero stock at JLCPCB: MIC2544-1YMM-TR, Würth 744787039 (L1), Würth 150120SS75000. Hand-solder the first two from DigiKey; LED → XL-3216SURC (C965822).

**M12. D4-D6 carry the PCB library reference "SMBJ13A"** (CONFIRMED: `pcb_dump.txt` lines 535, 540, 545)
- A BOM exported on library reference would place 13 V TVS parts on the 3.3 V and 5 V jacks. Resistor and capacitor library refs are also "RES_1206" / "CAP_1210" on 0805 footprints.
- **Fix:** build the JLCPCB BOM from explicit part numbers and check D4-D7 in the placement preview.

### Fabrication data

**M13. No board outline on any plot layer** (CONFIRMED)
- The 61 × 110 mm shape exists only as the board shape; Mechanical 1 and the keepout layer are empty.
- **Fix:** Design > Board Shape > Create Primitives From Board Shape onto Mechanical 1, or confirm the Gerber X2 profile file is in the zip.

**M14. Via-in-pad on 49 SMD pads (61 vias), unfilled** (CONFIRMED; major for machine assembly, minor for hand soldering)
- Worst: U3-12 (0.2 × 0.6 mm pad) has a 0.458 / 0.203 mm via centred in it. Also 0805 pads C2-2, C3-2, C26-2, C42-2, C48-2, R15-2, R24-2, R28-2, R70-2, TVS anodes and eFuse pads. The TPS2121 power-pad vias are intended by TI's drawing.
- **Fix:** order filled-and-capped vias, or move the vias off U3-12 and the 0805 pads and accept wicking on the rest.

**M15. Layer stack in the file is not the documented JLCPCB stack** (CONFIRMED; no electrical risk)
- File: 2.8 mil prepreg / 59 mil core, 1 oz inner copper, about 1.78 mm. `design/V1_LAYOUT.md`: JLC04161H-7628, 0.21 mm prepreg, 1.065 mm core, 0.5 oz inner, 1.6 mm.
- **Fix:** enter the 7628 stack in Layer Stack Manager or state it in the order: 1.6 mm, 4 layers, Top / L2 GND / L3 GND / Bottom.

**M16. No fiducials or tooling holes** (CONFIRMED; only matters if JLCPCB assembles)
- **Fix:** three 1 mm fiducials with 2 mm mask opening per assembled side, or let JLCPCB add them.

## 4. Minor

| # | Finding | Evidence | Fix |
|---|---|---|---|
| m1 | "Off by default" margin on U3/U5 is thinner than documented | One 4.7 k (R38, R41) feeds two OV nodes; margin over VREF max is 0.27-0.37 V, not 0.45 V. With worst-case diodes and only that jack powered, OV1 is 1.01-1.11 V while the supply ramps through 2.4-2.7 V | R38, R41 → 1.5 k; correct `ovnode()` in `tools/calc_v1.py`; scope the `_TGT` rail on a slow single-jack ramp |
| m2 | Switched-off rails have no bleed | `+5V_RF_TGT` = caps + J1 + P3 + U7 only; TPS2121 leakage ±1 µA (25 °C) creeps it at 23 mV/s | 4.7-10 k bleeder or the optional rail LEDs |
| m3 | Short on a PSU-fed 3V3/5V rail with USB plugged in hiccups between sources | IN1 below UVLO is "invalid", mux goes to IN2, USB collapses at U4's 0.32-0.48 A | Document; run the `docs/07` §7.5 limiter test with USB unplugged too |
| m4 | PR1 threshold tolerance not in the docs | Comparator offset up to 40 mV and D11/D13 leakage move "back to PSU" to about 3.20 V / 4.86 V worst case | Document; set the 3.3 V supply ≥ 3.30 V at the jack |
| m5 | Cable drop puts a loaded 3.3 V target near 3.0 V | AWG 28 = 213 mΩ/m, GH contact 30-50 mΩ: 3.00 V at 0.9 A over 300 mm; EPS supervisor trips at 2.87-3.0 V | Cable ≤ 150 mm; rule "≥ 3.2 V at the target" |
| m6 | UART_RX idle level undefined with P2 open | D3 + R7 clamp the line near the LED knee, between VIL and VIH | DNP D3/R7 or tolerate break in firmware |
| m7 | SWO (GP5) and UART_RX (GP9) are both UART1 RX | RP2040 function table | One of them needs a PIO UART (firmware) |
| m8 | No firmware runs unmodified | debugprobe: change RESET to 4, UART_TX to 8, UART_RX to 9; SWO capture and the MCP2515 USB-CAN bridge are new code | Plan the firmware work |
| m9 | ADC settling | Divider RC 3.3 / 5.0 / 8.2 ms; `docs/04` waits 4 / 6 / 15 ms | Wait soft-start + 5·RC; one-shot sampling |
| m10 | Four GND vias break the board's own via rule | 0.458 / 0.203 mm against rule minimum 0.5 / 0.25; inside JLCPCB limits | Replace with 0.52 / 0.25 |
| m11 | No copper-to-edge rule; PICO_SWCLK runs 78 mm at 0.46 mm from the edge, outside the plane pullback | Minimum copper to edge 0.30 mm (JLCPCB ≥ 0.2 mm) | Add a 0.3 mm edge rule; move the track 0.5 mm inboard |
| m12 | eFuse thermal pads below TI's land pattern | TI: 2.95 × 4.90 mm copper + 6 vias; board: U14 1, U15 4, U16 0, U17 1 vias | Add vias to reach 4-6 each |
| m13 | Long decoupling paths | C27 to U9-2: 100 mm and 6 vias though 4 mm away; C1 to U2-3: 11.7 mm; J1-5/6 each on one via | Short direct tracks; second via on J1-5/6 |
| m14 | Silk below JLCPCB limits | 161 designators at 0.8 mm (JLCPCB minimum 1.0 mm); both SDSL logos have 0.04-0.05 mm pixels; no J1 pin-1 mark, no date | Enlarge or accept; add pin-1 mark |
| m15 | P2 header `TSW-102-22-G-S` has a 7.62 mm tail | About 6 mm out of the bottom | Würth 61300211121 |
| m16 | Missing BOM lines | J1 cable parts, Pico headers, 4× M3 standoffs | Add |
| m17 | No VTREF or target-present sense | ADCs read only the debugger's own rails | Firmware: read MCU_RESET high as "target present" |
| m18 | Burn-circuit tests cannot be powered from the debugger | Antenna burn circuit draws about 1 A at 5 V (team journal) against 0.9 A eFuse / 0.4 A USB | Document |
| m19 | Backplane pinouts of OBC, EPS and solar panel disagree as drawn (outside the debugger) | OBC J2 GND 20/22 against EPS J5 5V on 20, 3.3V on 22; backplane schematic not available, so PLAUSIBLE | Raise with the team; `CLAUDE.md` J2 pins are OBC-only |

## 5. Nits

- Docs still print MIC2544 R5 = 464 Ω / 0.50 A (`V1_PLAN` §2, `tools/calc.py`, `calc_v1.py`); the board has 576 Ω / 0.40 A.
- `V1_PLAN` §1/§3 show IN1 = `+x_PSU` (it is `+x_LIM`) and ST = NC on U7/U8 (it is GND).
- `docs/02` §2.9: eFuse UVLO is 2.53 V on / 2.42 V off (internal UVP), not 2.40 / 2.20; clamped output is 3.59 / 5.45 / 13.58 V typical; R_ON below 4 V is 97 mΩ.
- C45-C48 are 100 nF; TI recommends more than 0.1 µF at the eFuse input for remote supplies.
- `CLAUDE.md` line 28 still says CAN_P/CAN_N; silk says MCU_RST; P4 numbering runs opposite to J1.
- README says "bench and flight debugger"; nothing supports flight use.
- BOM line 7 DigiKey number should be 732-4992-1-ND. R3 value has two control characters. Mixed value styles (100 / 100R).
- `tools/bom.py` "OK" only means the designator and value match; it does not check MPN, package or stock.
- `tools/pcb_check.py` crashes on a hard-coded old path. L1 footprint reference point is about 1.3 m from its pads (wrong pick-and-place centroid). 147 parts carry no height.
- MCP2515 CLKOUT is a floating 2 MHz output until firmware disables it (useful as the crystal test point).

## 6. Leads from the first read: outcome

| Lead | Outcome |
|---|---|
| 1. PR1/OV1 sense `+x_PSU`, IN1 is `+x_LIM` | Works sensibly in mild overload; hiccup on a hard short with USB present (m3) |
| 2. Reverse polarity | Not protected (M8) |
| 3. TVS against eFuse abs max | SMBJ13A 21.5 V full-pulse clamp against 21 V stays a known open item (hot-plug estimate about 16.5 V); SMBJ5.0A is fine on 3.3 V but dies on a 12 V miswire (M9) |
| 4. dVdt, FLT open; OVCSEL options | All legal per SLVSET8A; clamp bands do not conflict with the OV1 trips |
| 5. No CAN termination; UART only on P2 | Both confirmed (M4, M5) |
| 6. Y1 MAHL against MAAJ | MAHL cannot be ordered; use MAAJ, keep 22 pF (B3) |
| 7. BOM CHECK lines | All 20 resistor lines resolve to OK; L1 7850 footprint fits the 744787039 exactly; 2N7002 footprint fits; use TCAN330GDCNR |
| 8. Pico VSYS, GP22, RUN, 3V3_EN, ADC_VREF open | All legal. Default-off holds with the Pico in reset, unpowered or in BOOTSEL (GP16-19 reset to pull-down, plus 100 k gate pull-downs) |
| 9. Back-powering an unpowered Pico | Not a problem on GP0-25: RP2040 fault-tolerant pins, and the Pico datasheet says voltage "can safely be applied to these pins when RP2040 is unpowered". Only ADC pins GP26-28 leak, about 150 µA through the dividers. Drop the "Ioff buffer" item in `docs/06` |
| 10. Open boxes in `docs/06` | Blocking: CAN termination (M4), J1 orientation and port sign-off (section 7). Not blocking: Ioff buffers (drop), target current measurement |

Disagreements between reviewers, and how they were resolved:
- **Unpowered Pico holding a target in reset.** The interfacing reviewer thought the Pico's clamp could load the target's reset pull-up; the digital reviewer said no. Resolved from the RP2040 datasheet (fault-tolerant pin description) and Pico datasheet §4.2, both read by the lead: no clamp below 3.63 V. The pull-down in M7 only exists while the Pico is powered and in reset.
- **Y1 severity.** One reviewer rated it major, one blocker. Kept as a blocker for the parts order only; it needs no board change.
- **GND return figure.** 3.6 A and 3.8 A are the same finding with the typical and maximum eFuse limit.

## 7. Port-standard assessment and draft spec

### 7.1 Assessment
As built, the port damages nothing when used as documented (rails off while plugging, 1:1 cable). As a standard it has four weaknesses that are free to fix now and frozen later: the 12 V pin between two 5 V pins (M1), two GND contacts for four rails (M2), no cable definition (M3), and no UART or BOOT while every existing board's header has both (M5). GH is polarised and latched, 50 V rated, and in stock (BM12B-GHS-TBT, SM12B-GHS-TB, GHR-12V-S, pre-crimped AWG 28 leads). JST publishes no mating-cycle, vibration or outgassing figure for GH, so flight use is unsupported by data.

Define the port by JST circuit number only. "Pin 1 on the right" is true for the top-entry BM12B and mirrored on the side-entry SM12B.

### 7.2 Squid Standard Debug Port v1.0-draft (as built on Squid Debugger V1)

| Role | Part |
|---|---|
| Debugger | JST BM12B-GHS-TBT, top entry |
| Target, preferred | JST SM12B-GHS-TB, side entry at a board edge (4.35 mm mated height) |
| Cable | 2× GHR-12V-S, SSHL-002T-P0.2 contacts or pre-crimped leads, pin N to pin N |

| Pin | Name | Direction | Level and limit |
|---|---|---|---|
| 1 | +3V3 | debugger → target | 3.3 V, ≤ 0.8 A (limit 0.84-0.95 A) |
| 2 | +5V | debugger → target | 5.0 V, ≤ 0.8 A |
| 3 | +12V | debugger → target | 12 V, ≤ 0.8 A |
| 4 | +5V_RF | debugger → target | 5.0 V, ≤ 0.8 A, bench supply only |
| 5, 6 | GND | return | ≤ 1 A per pin |
| 7 | CAN_H | bus | ISO 11898-2, 3.3 V transceiver |
| 8 | CAN_L | bus | twist with pin 7 |
| 9 | SWO | target → debugger | 3.3 V, 1 kΩ in the debugger |
| 10 | SWCLK | debugger → target | 3.3 V, 100 Ω in the debugger |
| 11 | SWDIO | bidirectional | 3.3 V, 100 Ω in the debugger |
| 12 | MCU_RESET | debugger → target, low or Hi-Z only | 3.3 V, 100 Ω in the debugger |

Rules:
1. 3.3 V logic only; not 5 V tolerant.
2. Rails are off by default. Mate and unmate only with all rails off.
3. Sum of all rail currents ≤ 1.6 A (AWG 28) or ≤ 2.0 A (AWG 26). USB-only: 0.4 A total, 3V3 and 5V only.
4. Target: pins 1-4 are inputs. Each used rail enters through an ideal diode or power mux at lowest priority with reverse blocking; no voltage may appear on pins 1-4 when the stack powers the board. Unused rails stay unconnected.
5. Until a target meets rule 4 (none does today), the debugger rails stay OFF whenever that target is in a stack.
6. Target: MCU_RESET has a pull-up ≤ 10 kΩ to its 3.3 V; the debugger reads "RESET high" as target present.
7. CAN: stub from the board's bus to the port ≤ 30 mm, no termination at the debug port. Bench with one target: one 120 Ω at the debugger. Target in a live stack: debugger terminator open.
8. Cable ≤ 150 mm (300 mm with ≤ 0.5 A total and CAN ≤ 500 kbit/s), pins 7/8 twisted, continuity-checked before first use.

### 7.3 Recommended changes for v1.1

Reorder the power half so every adjacent short only trips an eFuse. Same connector, signal half untouched:

| Pin | v1.1 | Short to the next pin |
|---|---|---|
| 1 | +12V | to GND: eFuse trips |
| 2 | GND | to +5V: trips |
| 3 | +5V | to +5V_RF: two 5 V rails joined, no over-voltage |
| 4 | +5V_RF | to GND: trips |
| 5 | GND | to +3V3: trips |
| 6 | +3V3 | to CAN_H: bus fault only |
| 7-12 | unchanged | |

Further: 120 Ω terminator with a jumper; decide on UART (if it belongs on the port, BM15B gives room for UART_TX/RX and a third GND); ESD array on pins 7-12; firmware interlock (no rail enable without target present or an override).

Is the reorder worth doing now? Yes, if the layout is opened anyway for B2, M13 and M14: the board is not fabricated and no target carries the port. If the team will not touch the routing, order as built as a one-off bench tool and do not call the pinout "the standard" until v1.1.

## 8. First power-up checklist

No target, Pico fitted, DIP all off, supply limit 50 mA per channel. Stop at any failed line.

| # | Step | Expected | Stop if |
|---|---|---|---|
| 0 | Ohmmeter, unpowered: each jack to GND; CAN_H to CAN_L; J1 pin 1 and pin 3 against the silk | kΩ range; open (or 120 Ω); pin 1 = +3V3_TGT, pin 3 = +12V_TGT | < 1 kΩ; short; mirrored |
| 1 | 3.3 V only on TP3 | 4-6 mA; XREF_2V5 = 2.50 V ± 10 mV at C29 | > 20 mA |
| 2 | Add 5 V, 5 V RF, 12 V one at a time | < 10 mA each; +3V3_AUX = 3.30 V ± 3 %; `+x_LIM` = jack − < 20 mV | > 20 mA |
| 3 | Default-off | OV1 (and OV2 on U3/U5) ≥ 1.3 V; all `_TGT` at P3 < 0.2 V | OV < 1.2 V; any rail present |
| 4 | DIP on, one position at a time | DIS < 0.1 V; OV1 0.91-0.94 V; that rail = jack − < 30 mV; others off | OV1 > 1.0 V; wrong rail rises |
| 5 | Supplies off, USB in | VBUS 4.75-5.25 V; +3V3_RPI 3.3 V; +3V3_USB 3.3 V ± 3 %; D1 off; rails off; < 100 mA | D1 stays on; any rail present |
| 6 | Oscillator and CAN idle | U6 pin 3 = 2.000 MHz; CAN_H and CAN_L about 1.85 V | No clock |
| 7 | Firmware: EN_x high | Rail up after soft-start; ADC within ± 3 % of a DMM after ≥ 40 ms; GP14/15 high on PSU, low on USB | Rail not up |
| 8 | USB only, ramp a load on +5V_TGT | Limit at 0.32-0.48 A, D1 lights | No limit by 0.5 A |
| 9 | CAN | CANSTAT = 0x80 after reset; loopback frame passes; 60 Ω with both terminators | Other value |
| 10 | Rails off, connect a 3.3 V target | MCU_RESET > 0.7 × VDD with GP4 Hi-Z; IDCODE reads at 1 MHz | Reset low |
| 11 | Limiter and hot-plug tests per `docs/07` §7.5/7.6 | Probe ST at R17/R26, not at the Pico pin | |

## 9. Assembly options (reviewer's estimate, fees assumed, not quoted)

Parts split 77 top (69 SMT) and 79 bottom (all SMT).

| Option | JLCPCB does | Estimate for 2 boards | Hand work left |
|---|---|---|---|
| a | Bare PCBs | $200-260 | Everything, including 4× TPS2121 (0.5 mm pitch) and 4× PowerPAD eFuses |
| b | Top side SMT | $230-250 | 79 bottom parts, U4, L1, all through-hole |
| c | Both sides | $300-360 | U4, L1, Pico, headers, 5 jacks |

Recommended: option b. The reviewed BOM with LCSC numbers is the starting point for the ordering table.

## 10. Checked and found correct

- **Sync:** 490 schematic pins against the PCB pad nets: in sync. 161 designators = 161 on the board = 161 on BOM lines; every value matches.
- **Pin-outs against datasheets:** TPS2121 RUX, TPS259621 DDA, MIC2544-1 MSOP, AP63203 TSOT-26, TLV70433, LM4040, MCP2515 SOIC-18, TCAN330 DCN, Pico (all 40 pads), Y1, BAT54A/C, 2N7002, SW1.
- **Thresholds:** OV trips 3.83 / 5.75 / 13.57 V typ; eFuse limit 0.84-0.95 A (always < 1 A); eFuse OVCSEL GND / 402 k / open legal; U7/U8 pins to GND legal; ADC inputs ≤ 2.98 V worst case.
- **Default-off** in every other power-up order; 2N7002 gate drive; +3V3_RPI load ≤ 190 mA against 300 mA.
- **Layout:** track widths (bench rails ≥ 0.5 mm, 3.4 °C rise at 0.9 A), plane integrity (no slot under the Pico rows, jacks or CAN pair; all 136 GND pads reach a plane via), crystal (6 mm, top layer, no vias), CAN pair (22.6 / 21.0 mm, no vias), buck loop, mask expansion default now 1.97 mil, no stale V0 net names in rule scopes, all 60 rules enabled.
- **Footprints against datasheets:** L1 (exact), J1 (exact, pin 1 on the right), TPS2121 RUX (exact), eFuse DDA (acceptable), banana jack hole 5.45 mm for Keystone 575-4.
- **Fab limits:** everything is inside JLCPCB's published capabilities (smallest via 0.458 / 0.203 mm, trace/space 0.15 / 0.15 mm).

## 11. What was NOT checked, and why

- **Gerbers, drill files, plane polarity in output, how TP4 and the paste layer really plot.** The layout reviewer could not drive Altium (the Windows session appeared locked, clicks had no effect), so nothing was generated. The layout review was done by parsing a copy of the PcbDoc instead.
- **3D collisions** (Pico over Q1/Q3, jacks against bottom parts, J1 plug clearance): needs the Altium 3D view. Not done.
- **Layer Stack Manager, rule dialogs, other boards in Altium:** read from the board file and from the local project files with `tools/schnet.py` instead. That extractor is geometric and approximate; the debug-header pinouts were spot-checked by the lead.
- **Backplane and CONN board schematics:** not on this PC. Needed for M4's termination count in a stack and for m19.
- **Current EPS backplane pinout:** the team journal records an edit on Dec 26; the local copy is from Dec 23. EPS R64 (TCAN330 SHDN pull-up to 3.3 V, which would hold the transceiver in shutdown) and antenna Rev1 CAN TX/RX (look swapped) need a human look in Altium.
- **Stock figures:** DigiKey and JLCPCB looked up by the BOM reviewer on Dec 27; no Mouser data (timeouts); not re-queried by the lead. Assembly fees are assumptions.
- **Datasheets not obtained:** Littelfuse SMBJ and Nexperia BAT54/BZX84 originals (Vishay, Bourns and Diodes Inc. equivalents used); Würth LED; JST GH mating cycles, vibration and outgassing; DC-bias curves of the 22 µF / 10 V output caps (affects the 114 mV droop claim).
- **Not specified by any datasheet, so bench only:** eFuse survival on reverse polarity (M8), TPS2121 t_SET and TLV704 start-up in the hot-plug race (m1), MCP2515 oscillator start-up margin.
- **Firmware:** none exists; only pin feasibility was checked.
- **Unsaved Altium state:** the PcbDoc tab shows a modified mark from the DRC markers. The file on disk was reviewed; close without saving.
- **`design/V1_CHANGELOG.md` #58-#69** was not read by the layout reviewer.
