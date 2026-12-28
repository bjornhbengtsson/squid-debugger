# Squid Debugger V1: bill of materials and order

Decided Dec 27 2026: bare boards and one stencil from JLCPCB, all parts from DigiKey in one cart (Mouser as backup), soldered by hand with paste and a reflow oven. Parts are bought for **2 boards plus spares**; JLCPCB's minimum is 5 bare boards.

Files: [`V1_ORDER_DIGIKEY.csv`](V1_ORDER_DIGIKEY.csv), [`V1_ORDER_MOUSER.csv`](V1_ORDER_MOUSER.csv), [`V1_ORDER_LCSC.csv`](V1_ORDER_LCSC.csv) (one order list per seller, one line per part), [`../fab/SquidDebugger_V1_gerbers.zip`](../fab/SquidDebugger_V1_gerbers.zip) (upload to JLCPCB). The review that led here is [`ORDER_READINESS_REVIEW.md`](ORDER_READINESS_REVIEW.md); its four blockers are fixed in the board and the files (changelog 71 to 75).

Before ordering: sign in at JLCPCB and look at the inner planes in its Gerber viewer (section 1), and replace the DigiKey lines that have no stock (section 2).

## 1. PCB order at JLCPCB

| Setting | Value |
| --- | --- |
| Size, layers | 61 x 110 mm, 4 layers, 5 boards (the minimum) |
| Thickness, material | 1.6 mm, FR-4, Material Type FR4 TG135 (TG155 adds 3.47 USD and is not needed), green, white silkscreen |
| Stack-up | JLC04161H-7628: Top / L2 GND / L3 GND / Bottom. The board file holds the same stack since Dec 27 (changelog 72) |
| Copper | 1 oz outer, 0.5 oz inner |
| Finish | ENIG (decided Dec 27: stencil and reflow, fine-pitch TPS2121 pads) |
| Stencil | One frameless sheet with top and bottom side by side (Framework No, "Top + Bottom (On Single Stencil)"), thickness chosen by customer 0.12 mm, no fiducials, openings "Follow JLCPCB's Standard", ordered with the boards (decided Dec 27: printed by hand). A custom size of about 200 x 170 mm is enough; the 380 x 280 standard sheet weighs 0.8 kg and raises shipping |
| Order number | Mark on PCB = "Remove Mark" (no order number is printed; the quote page offers no "specify a location" any more). The text `JLCJLCJLCJLC` under the Pico (changelog 73) then prints as plain text |
| Vias | Via Covering = "Plugged" ("Tented" is greyed out for this board; same price). Smallest via 0.52 mm with a 0.30 mm hole since Dec 27 (changelog 90): pick "Min via hole size 0.3mm/(0.4/0.45mm)". Holes under 0.3 mm cost 37.55 USD more (min via 17.10 + 4-wire test 16.98 + TG155 3.47) |
| Other options | Specify Stackup = Yes, JLC04161H-7628. Confirm Production file = Yes, with "Do not confirm automatically" ticked (1.05 USD) |
| **Ordered** (confirmed Dec 28); the cart was | On the SDSL club account: 5 boards 47.65 USD + stencil 7.22 USD = 54.87 USD (engineering 25.00, ENIG 17.40, board 4.20, stencil 7.22, confirm production file 1.05). A new upload resets the options: set every row of this table again. Coupons that fit: "4-Layer PCB $5" and "Stencil Coupon $5". Shipping offered: UPS Express Saver (DDP) 30.43 USD, 2-4 business days |
| Via-in-pad | No filled vias. 30 vias stay in thermal pads and under the TPS2121 (U3, U5, U7, U8); the other 32 were moved off their pads on Dec 27 (changelog 71) |
| Smallest track and gap | 0.15 mm / 0.15 mm |
| Files | [`fab/SquidDebugger_V1_gerbers.zip`](../fab/SquidDebugger_V1_gerbers.zip): Gerber + NC drill, see [`fab/README.md`](../fab/README.md). In JLCPCB's preview check that the two inner layers are solid planes |
| Upload check, Dec 27 | The zip was uploaded to the JLCPCB quote page: "Detected 4 layer board of 110x61mm", so the outline and all four copper layers are found and the 2D preview shows the top side correctly. The layer-by-layer Gerber viewer needs a JLCPCB sign-in: the two inner planes (negative files) are were then looked at by Bjorn in the viewer and showed inverted (clearances drawn as copper). Fixed the same day: the plane files in the zip are positive now (`tools/plane_positive.py`, changelog 89). The new zip was uploaded the same day and both planes show filled |

## 2. Parts from DigiKey, 2 boards plus spares

**DigiKey list (public, read-only):** <https://www.digikey.com/en/mylists/list/6IPKZ2NBQV> = `V1_ORDER_DIGIKEY.csv` as uploaded on Dec 27: 44 lines, all matched and in stock, 134.47 USD. Open it and press Add to Cart (Assemblies 1: the quantities already cover two boards plus spares).

**Mouser shared cart:** <https://www.mouser.com/en/Tools/SavedCart/Share?AccessID=c6a882e886> = `V1_ORDER_MOUSER.csv` as uploaded on Dec 27: 7 lines, all matched and in stock (U2 `TCAN330GDCNR` only 71), about 25 USD in parts plus about 3 USD estimated tariff.

**Three orders since Dec 27 (changelog 84).** DigiKey: 44 lines, 386 pieces. Mouser: 7 lines, 43 pieces (U2, U9, D4, D5-D7, the 100 Ω resistors, and the two parts of the CAN terminator plug). LCSC: 2 lines, 10 pieces (U13 and the J1 cable housing `GHR-12V-S`, C489720, 24,575 in stock). Each file is in the same column layout with that seller's part number in column 3. The table below still lists all lines together; the Note column of each file says where the stock figure came from. The Mouser numbers were built from the Findchips listing; all 7 lines matched in Mouser's BOM tool on Dec 27.

Upload [`V1_ORDER_DIGIKEY.csv`](V1_ORDER_DIGIKEY.csv) on DigiKey (cart or list upload: map the Quantity, Manufacturer Part Number and Customer Reference columns). 51 lines, 430 pieces.

Spares: resistors, capacitors, diodes, LEDs and FETs get 10 % extra, at least 2. Each IC, the inductor and the crystal get 1 extra. The Pico, connectors, the switch and the jacks get none.

**Stock check, Dec 27 2026** (cart uploaded as a guest list at digikey.com/en/mylists; list total $163.70 with one wrong line in it):

- **37 of 51 lines in stock.**
- **12 lines with 0 in stock** (date = DigiKey's expected date): `CL21B105KBFNNNE` 1 µF (24 May 2027), `GMK316AB7106KL-TR` 10 µF (1 Mar 2027), `GRM31CR71A226KE15L` 22 µF (10 Feb 2027), `BAT54A,215` (7 Dec 2027), `BZX84-C4V7,215` (15 Mar 2027), `RC0805FR-07100RL` and `RC0805FR-07100KL` (past due), `RC0805FR-07470KL` (12 Jan 2027), `TCAN330GDCNR` (17 Jun 2027), `TLV70433DBVR` (31 Dec 2026), `AP63203WU-7` (28 Jun 2027), `GHR-12V-S` (11 Jan 2027). Each needs a substitute (DigiKey's "View Substitutes" on the line) or Mouser. No substitute has been chosen or checked yet.
- **2 lines not matched:** `SMBJ5.0A` and `SMBJ13A` (the bare number fits several makers). Pick the Littelfuse parts by search.
- **1 wrong number, fixed in the files:** the LED line carried DigiKey number 732-1206-1-ND, which is a Würth inductor (744771004, $2.26 each). The number is removed; the LED is now matched by its Würth number `150120SS75000`, which was not checked for stock.
- All other DigiKey numbers resolved to the intended manufacturer part. DigiKey's part search answers the built-in browser with a bot check, so nothing beyond the list page was looked up.

**Mouser, Dec 27 2026** (read through the Findchips aggregator, because mouser.com refuses the built-in browser; numbers are Findchips' copy of Mouser's stock, not Mouser's own page):

| Part without DigiKey stock | Mouser stock | Mouser number / what to take |
|---|---|---|
| `TCAN330GDCNR` (U2) | 71 | 595-TCAN330GDCNR |
| `RC0805FR-07100KL` | 953,408 | 603-RC0805FR-07100KL |
| `RC0805FR-07100RL` | 60,066 | 603-RC0805FR-07100RL |
| `RC0805FR-07470KL` | 0 | `RC0805FR-13470KL`, 13,595 (same resistor, other reel size) |
| `BZX84-C4V7,215` | 5,060 | 771-BZX84-C4V7 |
| `BAT54A,215` | not listed | `BAT54A,235`, 35,237 (same part, other reel size) |
| `TLV70433DBVR` (U9) | 0 | `TLV70433DBVT`, 6,057 (same part, small reel) |
| `CL21B105KBFNNNE` 1 µF | 0 | none: substitute needed |
| `GMK316AB7106KL-TR` 10 µF | 0 | none: substitute needed |
| `GRM31CR71A226KE15L` 22 µF | 0 | none: substitute needed |
| `AP63203WU-7` (U13) | 0 | none: open |
| `GHR-12V-S` (J1 cable housing) | 0 | none: open (cable only, not on the board) |

Also at Mouser: Littelfuse `SMBJ5.0A` 74,854; Littelfuse `SMBJ13A` 0 (Bourns `SMBJ13A` 8,409); LED `150120SS75000` 43,240. Seven of the twelve lines can come from Mouser as designed; five stay open.

**Substitutes written into the cart, Dec 27 2026** (rule: same value, same or better tolerance and voltage, same package, X7R stays X7R, known maker; stock = DigiKey's substitute list for the uploaded cart):

| Was | Now | DigiKey stock | Check |
|---|---|---|---|
| Samsung `CL21B105KBFNNNE` 1 µF 50 V X7R 0805 | TDK `C2012X7R1H105K085AC` | 48,111 | same value, voltage, dielectric, size; 0.85 mm high |
| Taiyo Yuden `GMK316AB7106KL-TR` 10 µF 35 V X7R 1206 | Samsung `CL31B106KLHNNNE` | 520,968 | 10 µF 35 V X7R 1206 |
| Murata `GRM31CR71A226KE15L` 22 µF 10 V X7R 1206 | Samsung `CL31B226KPHNNNE` | 48,799 | 22 µF 10 V X7R 1206 |
| Nexperia `BAT54A,215` | onsemi `BAT54ALT1G` | 452,037 | BAT54A, common anode, SOT-23 |
| Nexperia `BZX84-C4V7,215` | onsemi `BZX84C4V7LT1G` | 157,119 | 4.7 V 5 % zener, SOT-23 |
| Yageo `RC0805FR-07100KL` | Yageo `AC0805FR-07100KL` | 124,163 | same series in the automotive grade, 1 % 0805 |
| Yageo `RC0805FR-07470KL` | Yageo `AC0805FR-07470KL` | 12,371 | as above |
| Yageo `RC0805FR-07100RL` | Yageo `AC0805FR-07100RL` | not checked | chosen by the same naming; Mouser shows 343,912 |

The values in this table come from DigiKey's and the makers' part descriptions on the list page; no datasheet of a substitute was opened. DigiKey showed reel order numbers for them, so the cart carries the manufacturer number only. `TLV70433DBVR` is replaced by `TLV70433DBVT` (same part, small reel). **U13 `AP63203WU-7`:** no stock at DigiKey, Mouser, Newark, TME or Future, and none of its automotive twin `AP63203QWU-7`. The same part is in stock at LCSC: [C780769](https://www.lcsc.com/search?q=AP63203WU-7), 75 pieces at $1.45 on Dec 27 (JLCPCB's assembly library holds 1,253 more, which cannot be shipped loose). Order 3 there. A different part was not chosen: on the board FB (pin 1) is tied straight to the output, so only a fixed 3.3 V converter with the pin order FB, EN, VIN, GND, SW, BST fits, and the adjustable siblings AP63200 / AP63201 would regulate to their 0.8 V reference. No other maker's part was checked against that pin order.

**D5-D7 `SMBJ13A`:** Bourns instead of Littelfuse (Littelfuse has no stock at Mouser). Bourns datasheet, electrical table: stand-off 13 V, breakdown 14.4 to 15.9 V at 1 mA, leakage 1 µA, clamp 21.5 V at 28.0 A (10/1000 µs), 600 W, DO-214AA. These are the figures the design used for the Littelfuse part, so nothing in the protection maths changes. Mouser 652-SMBJ13A, 8,409 in stock per Findchips on Dec 27.

`GHR-12V-S` comes from LCSC and `TCAN330GDCNR` from Mouser (see the order files).

| # | Order | Per board | Spares | Designators | Description | Manufacturer | Part number | DigiKey number |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 36 | 16 | 4 | C1 C4 C9 C21 C22 C30 C33 C36 C39 C42-C48 | Capacitor 100 nF 50 V X7R 0805 | KEMET | `C0805C104J5RACTU` | 399-C0805C104J5RACTUCT-ND |
| 2 | 6 | 2 | 2 | C7 C8 | Capacitor 22 pF 50 V C0G 0805, crystal load | KEMET | `C0805C220J5GAC7210` | 399-C0805C220J5GAC7210CT-ND |
| 3 | 22 | 10 | 2 | C2 C3 C6 C23-C29 | Capacitor 1 uF 50 V X7R 0805 | TDK | `C2012X7R1H105K085AC` | - |
| 4 | 8 | 3 | 2 | C18 C40 C41 | Capacitor 10 uF 35 V X7R 1206 | Samsung Electro-Mechanics | `CL31B106KLHNNNE` | - |
| 5 | 18 | 8 | 2 | C19 C20 C31 C32 C34 C35 C37 C38 | Capacitor 22 uF 10 V X7R 1206 | Samsung Electro-Mechanics | `CL31B226KPHNNNE` | - |
| 6 | 8 | 3 | 2 | D1-D3 | LED red 1206 | Wurth | `150120SS75000` | - |
| 7 | 4 | 1 | 2 | D4 | TVS diode 5.0 V standoff, SMB (3V3 jack) | Littelfuse | `SMBJ5.0A` | - |
| 8 | 8 | 3 | 2 | D5-D7 | TVS diode 13 V standoff, SMB (5V, 5V RF and 12V jacks) | Bourns | `SMBJ13A` | - (Mouser 652-SMBJ13A) |
| 9 | 8 | 3 | 2 | D8-D10 | Schottky pair, common cathode, SOT-23 | Nexperia | `BAT54C,215` | - |
| 10 | 10 | 4 | 2 | D12 D14-D16 | Schottky pair, common anode, SOT-23 | onsemi | `BAT54ALT1G` | - |
| 11 | 6 | 2 | 2 | D11 D13 | Zener 4.7 V SOT-23 | onsemi | `BZX84C4V7LT1G` | - |
| 12 | 10 | 4 | 2 | Q1-Q4 | N-channel FET 60 V SOT-23 | Diodes Inc. | `2N7002-7-F` | - |
| 13 | 18 | 8 | 2 | R2 R4 R8 R11 R39 R42 R45 R48 | Resistor 100 ohm 1% 0805 | Yageo | `AC0805FR-07100RL` | - |
| 14 | 4 | 1 | 2 | R3 | Resistor 261 ohm 1% 0805, fault LED | Yageo | `RC0805FR-07261RL` | 311-261CRCT-ND |
| 15 | 4 | 1 | 2 | R5 | Resistor 576 ohm 1% 0805, USB current limit | Yageo | `RC0805FR-07576RL` | 311-576CRCT-ND |
| 16 | 6 | 2 | 2 | R9 R12 | Resistor 1.00 k 1% 0805 | Yageo | `RC0805FR-071KL` | - |
| 17 | 10 | 4 | 2 | R60 R63 R67 R71 | Resistor 1.02 k 1% 0805, eFuse current limit | Yageo | `RC0805FR-071K02L` | - |
| 18 | 4 | 1 | 2 | R13 | Resistor 2.00 k 1% 0805 | Yageo | `RC0805FR-072KL` | - |
| 19 | 4 | 1 | 2 | R14 | Resistor 2.10 k 1% 0805 | Yageo | `RC0805FR-072K1L` | - |
| 20 | 6 | 2 | 2 | R6 R7 | Resistor 2.2 k 1% 0805, UART LEDs | Yageo | `RC0805FR-072K2L` | - |
| 21 | 10 | 4 | 2 | R38 R41 R44 R47 | Resistor 4.7 k 1% 0805 | Yageo | `RC0805FR-074K7L` | - |
| 22 | 4 | 1 | 2 | R23 | Resistor 8.25 k 1% 0805 | Yageo | `RC0805FR-078K25L` | - |
| 23 | 27 | 12 | 3 | R1 R10 R15 R17 R19 R21 R24 R26 R28 R30 R33 R36 | Resistor 10.0 k 1% 0805 | Yageo | `RC0805FR-0710KL` | 311-10.0KCRCT-ND |
| 24 | 6 | 2 | 2 | R18 R20 | Resistor 26.1 k 1% 0805 | Yageo | `RC0805FR-0726K1L` | - |
| 25 | 8 | 3 | 2 | R27 R29 R32 | Resistor 44.2 k 1% 0805 | Yageo | `RC0805FR-0744K2L` | - |
| 26 | 4 | 1 | 2 | R50 | Resistor 49.9 k 1% 0805 | Yageo | `RC0805FR-0749K9L` | - |
| 27 | 4 | 1 | 2 | R16 | Resistor 54.9 k 1% 0805 | Yageo | `RC0805FR-0754K9L` | - |
| 28 | 42 | 19 | 4 | R22 R31 R34 R37 R40 R43 R46 R49 R51-R53 R55-R59 R62 R66 R70 | Resistor 100 k 1% 0805 | Yageo | `AC0805FR-07100KL` | - |
| 29 | 4 | 1 | 2 | R35 | Resistor 118 k 1% 0805 | Yageo | `RC0805FR-07118KL` | - |
| 30 | 4 | 1 | 2 | R25 | Resistor 150 k 1% 0805 | Yageo | `RC0805FR-07150KL` | - |
| 31 | 6 | 2 | 2 | R61 R65 | Resistor 220 k 1% 0805, eFuse enable divider on the 5 V jacks | Yageo | `RC0805FR-07220KL` | - |
| 32 | 6 | 2 | 2 | R64 R68 | Resistor 402 k 1% 0805 | Yageo | `RC0805FR-07402KL` | - |
| 33 | 6 | 2 | 2 | R54 R69 | Resistor 470 k 1% 0805 | Yageo | `AC0805FR-07470KL` | - |
| 34 | 2 | 1 | 0 | U1 | Raspberry Pi Pico H (headers fitted) | Raspberry Pi | `SC0917` | 2648-SC0917-ND |
| 35 | 3 | 1 | 1 | U2 | CAN transceiver 3.3 V, SOT-23-8 | Texas Instruments | `TCAN330GDCNR` | - |
| 36 | 9 | 4 | 1 | U3 U5 U7 U8 | Power mux, 12-VQFN-HR 2.0 x 2.5 mm | Texas Instruments | `TPS2121RUXR` | 296-53410-1-ND |
| 37 | 3 | 1 | 1 | U4 | USB current limit switch, MSOP-8 | Microchip | `MIC2544-1YMM-TR` | MIC2544-1YMM-CT-ND |
| 38 | 3 | 1 | 1 | U6 | CAN controller, SOIC-18 wide | Microchip | `MCP2515-I/SO` | MCP2515-I/SO-ND |
| 39 | 3 | 1 | 1 | U9 | LDO 3.3 V, SOT-23-5 | Texas Instruments | `TLV70433DBVT` | - |
| 40 | 3 | 1 | 1 | U10 | Voltage reference 2.5 V, B grade, SOT-23 | Texas Instruments | `LM4040BIM3-2.5/NOPB` | - |
| 41 | 5 | 1 | 3 | U13 | Buck converter 3.3 V, TSOT-26 | Diodes Inc. | `AP63203WU-7` | - (LCSC C780769) |
| 42 | 9 | 4 | 1 | U14-U17 | eFuse, HSOP-8 with thermal pad | Texas Instruments | `TPS259621DDAR` | - |
| 43 | 3 | 1 | 1 | L1 | Inductor 3.9 uH shielded 3.8 A | Wurth | `744787039` | 732-4524-1-ND |
| 44 | 3 | 1 | 1 | Y1 | Crystal 16 MHz, 18 pF, 3.2 x 2.5 mm | TXC | `7M-16.000MAAJ-T` | 887-1125-1-ND |
| 45 | 2 | 1 | 0 | J1 | JST GH 12-position header, SMD | JST | `BM12B-GHS-TBT` | 455-BM12B-GHS-TBTCT-ND |
| 46 | 2 | 1 | 0 | P2 | Header 1x2, 2.54 mm, through-hole, 3 mm tail (UART) | Wurth | `61300211121` | 732-5315-ND |
| 47 | 4 | 2 | 0 | P3 P4 | Header 1x6, 2.54 mm, through-hole | Wurth | `61300611121` | 732-5319-ND |
| 48 | 2 | 1 | 0 | SW1 | DIP switch, 4 position, SMD | CTS | `219-4MST` | - |
| 49 | 10 | 5 | 0 | TP1-TP5 | Banana jack, PCB mount | Keystone | `575-4` | 36-575-4-ND |
| 50 | 5 | 2 | 1 | J1 cable housing | GH 12-position cable housing | JST | `GHR-12V-S` | 455-1602-ND |
| 51 | 30 | 12 | 6 | J1 cable leads | Pre-crimped GH lead, AWG 28, 305 mm | JST | `AGHGH28K305` | 455-3074-ND |

M3 standoffs and screws for the four 3.2 mm holes are not in the cart: the height is not chosen.

For the CAN terminator plug (one per board, changelog 77) two lines are in `V1_ORDER_MOUSER.csv` since Dec 27 (changelog 91): Yageo `MFR-25FBF52-120R` (120 Ω 1 %, 1/4 W, axial) and Würth `61300211821` (1x2 socket strip, 2.54 mm). Solder the resistor across the two socket tails and cover it with heat-shrink.

The J1 cable is wired pin N to pin N. Check continuity (1-1, 3-3, 12-12, and 3 open to 10) before the first rail is enabled: a mirrored cable puts +12 V on SWCLK.

### Substitutes checked against their datasheets (Dec 27)

All eight substitutes were read from the maker's own datasheet or product page. None changes the schematic or the board.

| Part | Used for | Read from the maker | Result |
| --- | --- | --- | --- |
| onsemi BAT54ALT1G | D12, D14-D16 | SOT-23, pins 1 and 2 cathodes, pin 3 common anode; 30 V, 200 mA; V_F 0.24 V at 1 mA | Same pinout as the symbol. OK |
| onsemi BZX84C4V7LT1G | D11, D13 | Pin 1 anode, pin 3 cathode; 4.4 to 5.0 V at 5 mA; 250 mW | OK |
| Yageo AC0805FR-07 (100 R, 100 k, 470 k) | 29 resistors | 1 %, 1/8 W, 150 V, 100 ppm/C, -55 to 155 C, AEC-Q200 | OK |
| TDK C2012X7R1H105K085AC | C2, C3, C6, C23-C29 | 1 uF 10 %, 50 V, X7R, 0.85 mm thick. Under DC bias: 1.00 uF at 3.3 V, 0.97 at 5 V, 0.77 at 12 V, 0.71 at 13.8 V | OK. TDK lists it as "not recommended for new designs" (successor C2012X7R1H105K125AB): fine for this order |
| Samsung CL31B226KPHNNNE | C19, C20, C31, C32, C34, C35, C37, C38 | 22 uF 10 %, 10 V, X7R, 1.6 mm thick. Under DC bias: -15.7 % at 3.3 V (18.5 uF), -31.4 % at 5 V (15.1 uF) | OK, see the droop below |
| Samsung CL31B106KLHNNNE | C18, C40, C41 | 10 uF 10 %, 35 V, X7R, 1.6 mm thick. Under DC bias: -15 % at 5 V (8.5 uF), -53 % at 12 V (4.7 uF) | OK, but weaker at 12 V than the TDK CGA5L1X7R1V106K160AE first chosen (6.0 uF at 12 V) |

Switch-over droop with the real capacitance, dV = t_FSW x I / C, with t_FSW = 5 us and I = 1 A:

| Rail | C per pair, nominal | C per pair, under bias | Droop | Lowest output |
| --- | --- | --- | --- | --- |
| 3.3 V | 44 uF | 37.1 uF | 0.135 V (was 0.114 V) | 3.00 - 0.135 = 2.87 V |
| 5 V | 44 uF | 30.2 uF | 0.166 V (was 0.114 V) | 4.52 - 0.166 = 4.35 V |
| 12 V | 20 uF | 9.3 uF | no switch-over: the 12 V rail has one source | - |

The loss under bias comes with every 22 uF 1206 X7R part; the Murata part first chosen was not compared (its curve needs Murata's own tool). The 12 V pair is 9.3 uF instead of 12.1 uF with the TDK part; nothing in the design depends on that value.

## 3. Not bought

MH1-MH4 are mounting holes and the logo is artwork.

## 4. Not used: parts list for JLCPCB assembly

Kept in case a later run is machine-assembled. It is not the plan for this order. LCSC numbers were checked on Dec 27 2026.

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

## 5. Changes against the draft `V1_BOM.csv` (as made for the JLCPCB assembly list)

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

Decided Dec 27 and already in section 2: D5, D6 = SMBJ13A with R61, R65 = 220 kΩ (M9, changelog 78); the JLCPCB list in section 4 and its CSV files predate that. Open decisions from the review that would change this list: R38, R41 to 1.5 kΩ (m1); a 120 Ω CAN terminator (M4); D3 and R7 not fitted (m6).
