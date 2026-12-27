# Squid Debugger V1: bill of materials and JLCPCB order

Parts for one board, read from the board (`tools/altium/pcb_dump.txt`, 161 designators) and reconciled against the six schematic sheets: every designator sits on exactly one line. Spreadsheet copies: [`V1_ORDER.csv`](V1_ORDER.csv) (everything, with quantities) and [`V1_BOM_JLCPCB.csv`](V1_BOM_JLCPCB.csv) (the file JLCPCB's assembly upload takes).

**Do not place the order yet.** [`ORDER_READINESS_REVIEW.md`](ORDER_READINESS_REVIEW.md) (Dec 27 2026) is NO-GO until its blockers B1, B2 and B4 are fixed and Gerbers have been generated and checked. This table already includes the review's parts fixes: crystal Y1, Pico H, the P2 header, and substitutes for the lines DigiKey could not supply.

**Per board:** 146 parts placed by JLCPCB on 42 lines (67 top, 79 bottom), 11 parts fitted by hand, 4 mounting holes. JLCPCB class: 13 Basic, 2 Preferred, 27 Extended lines.

## 1. PCB order at JLCPCB

| Setting | Value |
| --- | --- |
| Size, layers | 61 x 110 mm, 4 layers, 5 boards (the minimum) |
| Thickness, material | 1.6 mm, FR-4 |
| Stack-up | JLC04161H-7628: Top / L2 GND / L3 GND / Bottom. The board file holds the same stack since Dec 27 (changelog 72) |
| Copper | 1 oz outer, 0.5 oz inner |
| Finish | ENIG (decided Dec 27: stencil and reflow, fine-pitch TPS2121 pads) |
| Stencil | One frameless sheet with top and bottom side by side, 0.12 mm, ordered with the boards (decided Dec 27: printed by hand). Paste openings = pad size |
| Order number | "Specify a location": the text `JLCJLCJLCJLC` is on the top silkscreen under the Pico (changelog 73) |
| Vias | Tented both sides. Smallest via 0.52 mm with a 0.25 mm hole |
| Via-in-pad | No filled vias. 30 vias stay in thermal pads and under the TPS2121 (U3, U5, U7, U8); the other 32 were moved off their pads on Dec 27 (changelog 71) |
| Smallest track and gap | 0.15 mm / 0.15 mm |
| Files | [`fab/SquidDebugger_V1_gerbers.zip`](../fab/SquidDebugger_V1_gerbers.zip): Gerber + NC drill, see [`fab/README.md`](../fab/README.md). In JLCPCB's preview check that the two inner layers are solid planes |

## 2. Parts JLCPCB places

Upload [`V1_BOM_JLCPCB.csv`](V1_BOM_JLCPCB.csv) with a pick-and-place file exported from Altium. Which side JLCPCB assembles is set by the pick-and-place file: for top side only, leave the bottom parts out of it and solder those by hand.

Every LCSC number below was checked against the JLCPCB parts database on Dec 27 2026 (part number and package match). Stock moves daily: check it again in JLCPCB's matching step. On Dec 27 these had under 2,000 pieces: AP63203WU-7 (1,305), LM4040BIM3-2.5/NOPB (1,115), 54.9 kΩ (1,363), SMBJ13A-13-F (1,657), TPS259621DDAR (1,839).

| # | Qty | Designators | Value | Description | Package | Manufacturer | Part number | LCSC | Class | Side |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 16 | C1, C4, C9, C21, C22, C30, C33, C36, C39, C42-C48 | 100 nF | Ceramic capacitor, 50 V, X7R, 10% | 0805 | Yageo | CC0805KRX7R9BB104 | [C49678](https://jlcpcb.com/partdetail/C49678) | Basic | 9 top, 7 bottom |
| 2 | 2 | C7, C8 | 22 pF | Ceramic capacitor, 50 V, C0G, 5%, crystal load | 0805 | Samsung | CL21C220JBANNNC | [C1804](https://jlcpcb.com/partdetail/C1804) | Basic | Top |
| 3 | 10 | C2, C3, C6, C23-C29 | 1 µF | Ceramic capacitor, 50 V, X7R, 10% | 0805 | Samsung | CL21B105KBFNNNE | [C28323](https://jlcpcb.com/partdetail/C28323) | Basic | Top |
| 4 | 3 | C18, C40, C41 | 10 µF | Ceramic capacitor, 35 V, X7R, 10% | 1206 | Taiyo Yuden | GMK316AB7106KL-TR | [C454102](https://jlcpcb.com/partdetail/C454102) | Extended | Top |
| 5 | 8 | C19, C20, C31, C32, C34, C35, C37, C38 | 22 µF | Ceramic capacitor, 10 V, X7R, 10% | 1206 | Murata | GRM31CR71A226KE15L | [C91604](https://jlcpcb.com/partdetail/C91604) | Extended | Top |
| 6 | 3 | D1-D3 | Red | LED, red | 1206 | XINGLIGHT | XL-3216SURC | [C965822](https://jlcpcb.com/partdetail/C965822) | Extended | Top |
| 7 | 3 | D4-D6 | 5.0 V standoff | TVS diode, unidirectional, 600 W | SMB | Littelfuse | SMBJ5.0A | [C83333](https://jlcpcb.com/partdetail/C83333) | Extended | Top |
| 8 | 1 | D7 | 13 V standoff | TVS diode, unidirectional, 600 W | SMB | Diodes Inc. | SMBJ13A-13-F | [C135042](https://jlcpcb.com/partdetail/C135042) | Extended | Top |
| 9 | 3 | D8-D10 | BAT54C | Schottky pair, common cathode, 30 V | SOT-23 | Nexperia | BAT54C,215 | [C37704](https://jlcpcb.com/partdetail/C37704) | Preferred | Top |
| 10 | 4 | D12, D14-D16 | BAT54A | Schottky pair, common anode, 30 V | SOT-23 | Nexperia | BAT54A,215 | [C130910](https://jlcpcb.com/partdetail/C130910) | Extended | Bottom |
| 11 | 2 | D11, D13 | 4.7 V | Zener diode, 5%, 250 mW | SOT-23 | Nexperia | BZX84-C4V7,215 | [C143853](https://jlcpcb.com/partdetail/C143853) | Extended | Bottom |
| 12 | 4 | Q1-Q4 | 2N7002 | N-channel MOSFET, 60 V | SOT-23 | Jiangsu Changjing | 2N7002 | [C8545](https://jlcpcb.com/partdetail/C8545) | Basic | Bottom |
| 13 | 8 | R2, R4, R8, R11, R39, R42, R45, R48 | 100 Ω | Resistor, 1% | 0805 | UniOhm | 0805W8F1000T5E | [C17408](https://jlcpcb.com/partdetail/C17408) | Basic | 1 top, 7 bottom |
| 14 | 1 | R3 | 261 Ω | Resistor, 1% | 0805 | Yageo | RC0805FR-07261RL | [C309570](https://jlcpcb.com/partdetail/C309570) | Extended | Top |
| 15 | 1 | R5 | 576 Ω | Resistor, 1% (MIC2544 limit, 0.40 A) | 0805 | Yageo | RC0805FR-07576RL | [C483189](https://jlcpcb.com/partdetail/C483189) | Extended | Top |
| 16 | 2 | R9, R12 | 1.00 kΩ | Resistor, 1% | 0805 | UniOhm | 0805W8F1001T5E | [C17513](https://jlcpcb.com/partdetail/C17513) | Basic | 1 top, 1 bottom |
| 17 | 4 | R60, R63, R67, R71 | 1.02 kΩ | Resistor, 1% (eFuse limit, 0.90 A) | 0805 | Yageo | RC0805FR-071K02L | [C482939](https://jlcpcb.com/partdetail/C482939) | Extended | Bottom |
| 18 | 1 | R13 | 2.00 kΩ | Resistor, 1% | 0805 | UniOhm | 0805W8F2001T5E | [C17604](https://jlcpcb.com/partdetail/C17604) | Basic | Top |
| 19 | 1 | R14 | 2.10 kΩ | Resistor, 1% | 0805 | UniOhm | 0805W8F2101T5E | [C17517](https://jlcpcb.com/partdetail/C17517) | Extended | Bottom |
| 20 | 2 | R6, R7 | 2.2 kΩ | Resistor, 1% | 0805 | UniOhm | 0805W8F2201T5E | [C17520](https://jlcpcb.com/partdetail/C17520) | Basic | Top |
| 21 | 4 | R38, R41, R44, R47 | 4.7 kΩ | Resistor, 1% | 0805 | UniOhm | 0805W8F4701T5E | [C17673](https://jlcpcb.com/partdetail/C17673) | Basic | Bottom |
| 22 | 1 | R23 | 8.25 kΩ | Resistor, 1% | 0805 | UniOhm | 0805W8F8251T5E | [C17827](https://jlcpcb.com/partdetail/C17827) | Extended | Bottom |
| 23 | 12 | R1, R10, R15, R17, R19, R21, R24, R26, R28, R30, R33, R36 | 10.0 kΩ | Resistor, 1% | 0805 | UniOhm | 0805W8F1002T5E | [C17414](https://jlcpcb.com/partdetail/C17414) | Basic | 2 top, 10 bottom |
| 24 | 2 | R18, R20 | 26.1 kΩ | Resistor, 1% | 0805 | UniOhm | 0805W8F2612T5E | [C47183](https://jlcpcb.com/partdetail/C47183) | Extended | Bottom |
| 25 | 3 | R27, R29, R32 | 44.2 kΩ | Resistor, 1% | 0805 | UniOhm | 0805W8F4422T5E | [C17697](https://jlcpcb.com/partdetail/C17697) | Extended | Bottom |
| 26 | 1 | R50 | 49.9 kΩ | Resistor, 1% | 0805 | UniOhm | 0805W8F4992T5E | [C17719](https://jlcpcb.com/partdetail/C17719) | Preferred | Bottom |
| 27 | 1 | R16 | 54.9 kΩ | Resistor, 1% | 0805 | UniOhm | 0805W8F5492T5E | [C17747](https://jlcpcb.com/partdetail/C17747) | Extended | Bottom |
| 28 | 21 | R22, R31, R34, R37, R40, R43, R46, R49, R51-R53, R55-R59, R61, R62, R65, R66, R70 | 100 kΩ | Resistor, 1% | 0805 | UniOhm | 0805W8F1003T5E | [C149504](https://jlcpcb.com/partdetail/C149504) | Basic | 4 top, 17 bottom |
| 29 | 1 | R35 | 118 kΩ | Resistor, 1% | 0805 | FOJAN | FRC0805F1183TS | [C2999465](https://jlcpcb.com/partdetail/C2999465) | Extended | Bottom |
| 30 | 1 | R25 | 150 kΩ | Resistor, 1% | 0805 | UniOhm | 0805W8F1503T5E | [C17470](https://jlcpcb.com/partdetail/C17470) | Basic | Bottom |
| 31 | 2 | R64, R68 | 402 kΩ | Resistor, 1% | 0805 | UniOhm | 0805W8F4023T5E | [C17680](https://jlcpcb.com/partdetail/C17680) | Extended | Bottom |
| 32 | 2 | R54, R69 | 470 kΩ | Resistor, 1% | 0805 | UniOhm | 0805W8F4703T5E | [C17709](https://jlcpcb.com/partdetail/C17709) | Basic | Bottom |
| 33 | 1 | U2 | TCAN330G | CAN transceiver, 3.3 V | SOT-23-8 (DCN) | Texas Instruments | TCAN330GDCNR | [C191006](https://jlcpcb.com/partdetail/C191006) | Extended | Top |
| 34 | 4 | U3, U5, U7, U8 | TPS2121 | Power mux with current limit | VQFN-HR-12 (RUX) | Texas Instruments | TPS2121RUXR | [C485916](https://jlcpcb.com/partdetail/C485916) | Extended | Top |
| 35 | 1 | U6 | MCP2515 | CAN controller, SPI | SOIC-18 wide | Microchip | MCP2515T-I/SO | [C153782](https://jlcpcb.com/partdetail/C153782) | Extended | Top |
| 36 | 1 | U9 | TLV70433 | LDO, 3.3 V, 150 mA, 24 V input | SOT-23-5 | Texas Instruments | TLV70433DBVR | [C94917](https://jlcpcb.com/partdetail/C94917) | Extended | Top |
| 37 | 1 | U10 | LM4040-2.5 | Shunt reference, 2.5 V, 0.2% | SOT-23 | Texas Instruments | LM4040BIM3-2.5/NOPB | [C131939](https://jlcpcb.com/partdetail/C131939) | Extended | Top |
| 38 | 1 | U13 | AP63203 | Buck converter, 3.3 V fixed, 2 A | TSOT-26 | Diodes Inc. | AP63203WU-7 | [C780769](https://jlcpcb.com/partdetail/C780769) | Extended | Top |
| 39 | 4 | U14-U17 | TPS259621 | eFuse, 2.7-19 V, auto-retry | HSOP-8 PowerPAD (DDA) | Texas Instruments | TPS259621DDAR | [C2155774](https://jlcpcb.com/partdetail/C2155774) | Extended | Bottom |
| 40 | 1 | Y1 | 16 MHz | Crystal, 18 pF, 3.2 x 2.5 mm, 4 pads | SMD3225-4P | YXC | X322516MRB4SI | [C70562](https://jlcpcb.com/partdetail/C70562) | Extended | Top |
| 41 | 1 | J1 | JST GH 12-pin | Header, 1.25 mm, top entry, SMD | SMD | JST | BM12B-GHS-TBT(LF)(SN)(N) | [C2983891](https://jlcpcb.com/partdetail/C2983891) | Extended | Top |
| 42 | 1 | SW1 | DIP 4-pos | DIP switch, SMD gull-wing, 2.54 mm | SMD | CTS | 219-4MSTR | [C3012368](https://jlcpcb.com/partdetail/C3012368) | Extended | Top |

Before confirming the JLCPCB order:
- **D4-D6 must be SMBJ5.0A and D7 SMBJ13A.** The PCB library reference of D4-D6 reads "SMBJ13A", so a BOM exported straight from Altium would put 13 V parts on the 3.3 V and 5 V jacks. Check all four in the placement preview.
- Check the rotation of U3, U5, U7, U8, U14-U17, U2, U6, U13, Y1, J1, SW1 and every diode in the preview.
- The paste layer must be regenerated first (review B4).

## 3. Parts fitted by hand (DigiKey)

| # | Qty per board | Order (2 boards) | Designators | Value | Description | Manufacturer | Part number | DigiKey | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 1 | 3 | U1 | Raspberry Pi Pico H | RP2040 module with headers fitted, through-hole | Raspberry Pi | [SC0917](https://www.digikey.com/en/products/result?keywords=SC0917) | 2648-SC0917-ND | Board footprint is 40 plated holes: the bare Pico (SC0915) needs 2x 1x20 headers |
| 2 | 1 | 3 | U4 | MIC2544-1 | USB current-limit switch, active-high enable, MSOP-8 | Microchip | [MIC2544-1YMM-TR](https://www.digikey.com/en/products/result?keywords=MIC2544-1YMM-TR) | MIC2544-1YMM-CT-ND | No JLCPCB stock on Dec 27 |
| 3 | 1 | 3 | L1 | 3.9 µH | Shielded inductor, 3.8 A, 7.8 x 7.0 x 5.0 mm | Würth | [744787039](https://www.digikey.com/en/products/result?keywords=744787039) | 732-4524-1-ND | No JLCPCB stock on Dec 27 |
| 4 | 5 | 12 | TP1-TP5 | Banana jack | Solder-mount jack, 15 A, 5.2 mm shank | Keystone | [575-4](https://www.digikey.com/en/products/result?keywords=575-4) | 36-575-4-ND |  |
| 5 | 1 | 3 | P2 | Header 1x2 | 2.54 mm, through-hole, 3 mm tail (UART) | Würth | [61300211121](https://www.digikey.com/en/products/result?keywords=61300211121) | 732-5315-ND | Replaces TSW-102-22-G-S (7.6 mm tail) |
| 6 | 2 | 5 | P3, P4 | Header 1x6 | 2.54 mm, through-hole (rail and signal breakouts) | Würth | [61300611121](https://www.digikey.com/en/products/result?keywords=61300611121) | 732-5319-ND | Optional |

## 4. Cable and hardware

| Item | Qty | Order | Manufacturer | Part number | DigiKey | Note |
| --- | --- | --- | --- | --- | --- | --- |
| J1 cable housing | 2 per cable | 6 | JST | GHR-12V-S | 455-1602-ND | LCSC C489720 |
| J1 cable leads, pre-crimped, AWG 28, 305 mm | 12 per cable | 40 | JST | AGHGH28K305 | 455-3074-ND | Cut in half only if both ends are re-crimped; otherwise one lead per wire |
| M3 standoffs and screws | 4 per board | 10 | any | - | - | For the 3.2 mm holes MH1-MH4; height not chosen |

The J1 cable is wired pin N to pin N. Check continuity (1-1, 3-3, 12-12, and 3 open to 10) before the first rail is enabled: a mirrored cable puts +12 V on SWCLK.

## 5. Not bought

MH1-MH4 are mounting holes and the logo is artwork.

## 6. Changes against the draft `V1_BOM.csv`

| Line | Was | Now | Why |
| --- | --- | --- | --- |
| Y1 | TXC 7M-16.000MAHL-T | YXC X322516MRB4SI (JLCPCB) or TXC 7M-16.000MAAJ-T (DigiKey 887-1125-1-ND) | MAHL-T is not an orderable code; both replacements are 18 pF and fit the footprint |
| U1 | SC0915, bare Pico | SC0917, Pico H | The footprint is through-hole only and the BOM had no headers |
| P2 | Samtec TSW-102-22-G-S | Würth 61300211121 | 7.6 mm tail stuck about 6 mm out of the bottom |
| C2, C3, C6, C23-C29 | 1 µF 25 V and 1 µF 50 V, two lines | CL21B105KBFNNNE, 1 µF 50 V, one line | DigiKey: one out of stock, one obsolete |
| C18, C40, C41 | TDK CGA5L1X7R1V106K160AE | Taiyo Yuden GMK316AB7106KL-TR | No stock at DigiKey or JLCPCB; same 10 µF 35 V X7R 1206 |
| C19, C20, C31, C32, C34, C35, C37, C38 | Murata GCM31CR71A226KE02K | Murata GRM31CR71A226KE15L | No stock; commercial grade of the same 22 µF 10 V X7R 1206 |
| D1-D3 | Würth 150120SS75000 | XINGLIGHT XL-3216SURC | No JLCPCB stock; red 1206 |
| D7 | Littelfuse SMBJ13A | Diodes Inc. SMBJ13A-13-F | 9 pieces at JLCPCB |
| Q1-Q4 | Diodes 2N7002-7-F | 2N7002 (C8545) | JLCPCB Basic part |
| U6 | MCP2515-I/SO, tube | MCP2515T-I/SO, reel | Same part; reel has the stock |
| SW1 | CTS 219-4MST, tube | 219-4MSTR, reel | Same part; reel has the stock |
| Resistors | Yageo RC0805FR-07 | UniOhm 0805W8F where JLCPCB has it as Basic | Fewer extended-part fees; same 1% 0805 |

Open decisions from the review that would change this list: D5, D6 to SMBJ13A with R61, R65 to 220 kΩ (M9); R38, R41 to 1.5 kΩ (m1); a 120 Ω CAN terminator (M4); D3 and R7 not fitted (m6).
