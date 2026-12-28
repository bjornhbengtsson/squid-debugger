"""Every word and number on screen, one entry per shot. Sources are beside each entry.
Shot length comes from the word count, so there is always time to read."""

A, B, X = "amber", "ice", "red"
# The film opens with the first 17.4 s of the assembly film, up to the finished board. (beat, seconds, action, frame there)
OPENING = [
    ("logo", 2.8, "Black. One strip of light walks across the SDSL logo on the bare back", 1),
    ("back", 4.4, "Pull back to the mantis. The back parts land in layers", 2),
    ("name", 3.2, "Light passes over 'Squid Debugger V1' and the two names", 5),
    ("flip", 2.2, "Around the edge of the board to the bare front", 7),
    ("front", 4.8, "The front parts land, the Pico last. The camera keeps moving into the review", 10),
]
CHAIN = ("JACK", "TVS", "eFUSE", "POWER MUX", "DEBUG PORT")

SHOTS = [
 dict(id="inputs", title="FOUR-RAIL BENCH INPUT", line="Five banana jacks accept every SquidSat bus rail.",
      rows=[("Rails", "3.3 V / 5 V / 5 V RF / 12 V"), ("Limit per rail", "0.90 A typ"), ("USB fallback", "3.3 V and 5 V only, 0.40 A total")],
      tags=[("TP3", "+3V3"), ("TP1", "+5V"), ("TP4", "+5V RF"), ("TP2", "+12V"), ("TP5", "GND")],
      source="docs/02 sections 2.1, 2.9"),
 dict(id="bus", title="SQUIDSAT BUS INTERFACES", line="One debugger supplies, flashes and monitors the avionics.",
      note="Through an adapter cable to each board's debug or bus connector.", rows=[], tags=[],
      boards={"OBC2": ("OBC Rev2", "RP2350B", "SWD + CAN"), "EPS05": ("EPS V0.5", "STM32F103", "SWD + CAN"),
              "DANT": ("DANT Rev1", "STM32F103", "SWD + CAN"), "BACK": ("Backplane V0", "SWD header", "4 rails + CAN"),
              "CONN": ("Connector V1.5", "Payload ports", "4 rails + CAN")},
      source="squidsat-showcase PcbDoc netlists: OBC P1, EPS P3, DANT P1, backplane J5 and J1, connector J2 to J6"),
 dict(id="port", title="SQUID STANDARD DEBUG PORT", line="Power, debug and bus in a single 12-pin cable.",
      rows=[("Connector", "J1, JST-GH, 1 A per contact"), ("Power", "3V3 / 5V / 12V / 5V RF"), ("Debug", "SWCLK SWDIO SWO RESET"), ("Bus", "CAN_H CAN_L")],
      note="Pin order v1.0-draft. Breakouts: P3 power, P4 signals.", tags=[("J1", "J1"), ("P3", "P3"), ("P4", "P4")], source="docs/01, Debug Port"),
 dict(id="tvs", title="TRANSIENT CLAMP", line="A TVS diode absorbs hot-plug and ESD spikes at the jack.", chain=1,
      rows=[("Device", "D5  SMBJ13A"), ("Stand-off", "13.0 V"), ("Breakdown", "14.4 to 15.9 V"), ("Clamp", "21.5 V at full pulse")],
      graph="tvs", tags=[("TP1", "TP1  +5V"), ("D5", "D5")], source="docs/02 section 2.7"),
 dict(id="efuse", title="ELECTRONIC FUSE", line="Limits current, locks out undervoltage, clamps overvoltage.", chain=2,
      rows=[("Device", "U15  TPS259621"), ("Current limit", "0.90 A  (0.83 to 0.97)"), ("UVLO", "on 3.84 V, off 3.52 V"), ("Output clamp", "5.7 V within 5 \u00b5s")],
      graph="limit", tags=[("U15", "U15"), ("R63", "R63 limit set", "L"), ("R62", "R61 / R62 UVLO")], source="docs/02 section 2.9, docs/03 sheet 6"),
 dict(id="aux", title="AUXILIARY SUPPLY", line="Diode-ORed from every input, so the control logic is always alive.",
      rows=[("Diode-OR", "D8 to D10, 5 inputs"), ("LDO", "U9  TLV70433, 3.3 V"), ("Reference", "U10  LM4040, 2.5 V \u00b10.2 %")],
      tags=[("D8", "D8 to D10", "LD"), ("U9", "U9", "L"), ("U10", "U10")], source="docs/02 section 2.6"),
 dict(id="usb", title="USB FALLBACK SUPPLY", line="Current-limited so a shorted target cannot drop the host port.",
      rows=[("Limiter", "U4  MIC2544, 0.40 A"), ("Buck", "U13  AP63203, 3.3 V"), ("Not available", "5 V RF, 12 V")],
      tags=[("U4", "U4"), ("U13", "U13", "L"), ("D1", "D1 fault", "L")], source="docs/02 sections 2.1, 2.10"),
 dict(id="mux", title="SOURCE SELECTION", line="The power mux prefers the bench supply and falls back to USB.", chain=3,
      rows=[("Device", "U5  TPS2121"), ("Bench", "PR1 > 2.5 V reference"), ("USB", "PR1 < 2.5 V reference"), ("Switchover", "about 5 \u00b5s")],
      tags=[("U5", "U5")], legend=[(A, "Bench +5V"), (B, "USB VBUS")], source="docs/02 section 2.2"),
 dict(id="hyst", title="SWITCHOVER HYSTERESIS", line="R25 feeds status back to PR1, so a marginal supply cannot chatter.",
      rows=[("5 V rail", "4.52 V fall, 4.70 V rise"), ("3.3 V rail", "3.00 V fall, 3.12 V rise"), ("Band", "179 mV / 122 mV")],
      graph="hyst", tags=[("R25", "R25, back side", "LD"), ("U5", "U5")], source="docs/02 section 2.3"),
 dict(id="ovp", title="OVERVOLTAGE CUT-OFF", line="Each mux input shuts off when its OV divider passes the reference.",
      rows=[("3.3 V", "trips at 3.83 V"), ("5 V, 5 V RF", "trips at 5.75 V"), ("12 V", "trips at 13.6 V")],
      graph="ovp", tags=[("U3", "U3"), ("U5", "U5"), ("U7", "U7"), ("U8", "U8")], source="docs/02 section 2.4"),
 dict(id="rail", title="RAIL CONTROL", line="Every rail is off by default, even with the Pico removed.",
      rows=[("Default", "DIS high, output Hi-Z"), ("Enable", "EN high, 2N7002 pulls DIS low"), ("Soft start", "about 800 V/s")],
      tags=[("Q3", "Q1 to Q4, back side", "L"), ("U5", "U5"), ("U3", "U3"), ("U7", "U7"), ("U8", "U8")], source="docs/02 sections 2.2, 2.5"),
 dict(id="dip", title="MANUAL OVERRIDE", line="A DIP switch forces rails on for bench use without a laptop.",
      rows=[("Switch", "SW1, 4 positions"), ("Action", "shorts DIS to GND"), ("Order", "3V3 / 5V / 5V RF / 12V")],
      tags=[("SW1", "SW1")], source="docs/02 section 2.5"),
 dict(id="pico", title="FIRMWARE CONTROLLER", line="A Raspberry Pi Pico runs the probe, the rails and the bus.",
      rows=[("MCU", "U1  RP2040"), ("SWD", "GP2 to GP5"), ("CAN over SPI", "GP10 to GP13"), ("Rail enable", "GP16 to GP19")],
      note="Firmware boots with every rail off.", tags=[("U1", "U1")], source="docs/01 pin map, docs/04"),
 dict(id="adc", title="RAIL TELEMETRY", line="Firmware confirms each rail and its source before driving signals.",
      rows=[("3.3 V", "ADC \u00d7 1.499"), ("5 V", "ADC \u00d7 2.0"), ("12 V", "ADC \u00d7 5.7"), ("Source", "ST high = bench, low = USB")],
      tags=[("R52", "R50 to R55, back side", "L")], source="docs/02 section 2.8"),
 dict(id="can", title="CAN INTERFACE", line="Joins the satellite bus as a node, or listens silently.",
      rows=[("Controller", "U6  MCP2515, 16 MHz"), ("Transceiver", "U2  TCAN330G, 5 Mbps rated"), ("Silent mode", "GP6 high, listen only")],
      tags=[("U6", "U6"), ("U2", "U2"), ("Y1", "Y1")], source="docs/03 sheet 1, docs/04"),
 dict(id="led", title="STATUS INDICATORS", line="Three red LEDs report USB overcurrent and UART traffic.",
      rows=[("D1", "USB limiter fault"), ("D2", "UART TX activity"), ("D3", "UART RX activity")],
      tags=[("D1", "D1  FAULT"), ("D2", "D2  TX", "LD"), ("D3", "D3  RX")], source="docs/03 sheet 1"),
 dict(id="stack", title="FOUR-LAYER STACK-UP", line="Each signal layer sits 0.21 mm from an unbroken ground plane.",
      rows=[("Build", "SIG / GND / GND / SIG"), ("Thickness", "1.6 mm, FR-4"), ("Copper", "1 oz outer, 0.5 oz inner")],
      layers=["L1  SIGNAL", "L2  GND", "L3  GND", "L4  SIGNAL"], tags=[], source="design/V1_LAYOUT.md, V1_ORDERING.md"),
 dict(id="live", title="SQUID DEBUGGER V1", line="Built to debug the full SquidSat bus.",
      note="Four protected rails. SWD, UART and CAN. One board.", rows=[], tags=[], source="README.md"),
]


def seconds(s):
    """3.3 words a second, plus 2.5 s for the picture to land."""
    text = [s["title"], s["line"], s.get("note", "")] + [f"{a} {b}" for a, b in s["rows"]]
    text += [" ".join(v) for v in s.get("boards", {}).values()] + s.get("layers", [])
    words = sum(1 for t in text for w in t.split() if w not in ("/", "to"))
    return round((2.5 + words / 3.3 + (1.5 if s.get("graph") else 0)) * 2) / 2
