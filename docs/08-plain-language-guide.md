# 8. Plain-language guide: what each sheet does

This is the "explain it to me" version of the schematic. No datasheet knowledge needed.
For the exact values and the math, see [03 Schematic guide](03-schematic-guide.md) and
[02 Power architecture](02-power-architecture.md).

The diagrams are kept narrow on purpose so they read on a phone.

**Words used everywhere below**

| Word | Means |
|---|---|
| **Rail** | One supply voltage line: 3V3, 5V, 5V RF or 12V |
| **Target** | The SquidSat board on the other end of the cable |
| **High / low** | About 3.3 V / about 0 V on a logic wire |
| **Pull-up / pull-down** | A weak resistor that sets a wire's default when nothing drives it |
| **Divider** | Two resistors that scale a voltage down by a fixed ratio |
| **Mux** | A chip that picks one of two power sources (here, the TPS2121) |

---

## The board in one picture

```
 Laptop ──USB──► Pico ──► SWD, CAN, UART ─┐
                  │                       │
                  │ on/off + measuring    ▼
 Bench supply ──► power switches ──► J1 cable
 (banana jacks)   (one per rail)          │
                                          ▼
                                     Target board
```

- The **Pico** is the brain. It talks to the laptop and to the target's chip.
- The **power switches** feed the target's four rails, but only when told to.
- Everything goes to the target through **one cable, J1**.

---

## Sheet 1: DebugBoard (the brain and the connectors)

**In one sentence:** the Pico, the CAN chips, the USB power parts and every connector.

```
 USB ─► Pico ─100Ω─► SWCLK, SWDIO, RESET ─► J1
         │   ◄─1k─── SWO (from target)
         │
         ├─SPI─► MCP2515 ─► TCAN330 ─► CAN_H/L
         │       (CAN brain) (CAN driver)
         │
         └─────► UART header P2 (+ TX/RX LEDs)

 USB 5V ─► MIC2544 ─┬─► 5V for target
           (0.4 A)  └─► buck ─► 3.3V
                         for target
```

| Part | Plain-language job |
|---|---|
| **Pico (U1)** | Runs the debugger program. USB to the laptop on one side, everything else on the other. |
| **Series resistors (100 Ω, 1 kΩ)** | Small "speed bumps" on every wire to the target. They limit current if one board is powered and the other isn't, and calm down ringing. |
| **MCP2515 (U6)** | The Pico has no CAN hardware, so this chip does CAN for it. The Pico talks to it over SPI. |
| **16 MHz crystal (Y1)** | The MCP2515's clock. |
| **TCAN330 (U2)** | Turns the CAN chip's logic signals into the two-wire CAN bus signal. Has a "listen only" mode for sniffing. |
| **MIC2544 (U4)** | A current limiter on USB power. It stops the target from pulling more than about 0.4 A, so the laptop never shuts the port off. Red LED D1 = it's limiting. |
| **AP63203 buck (U13)** | Turns USB's 5 V into 3.3 V, so USB can be a backup for the 3V3 rail. |
| **J1** | The 12-pin cable to the target: 4 power rails, ground, CAN, SWD. |
| **Banana jacks (TP1–TP5)** | Where the bench power supply plugs in. |
| **P3 / P4** | The same J1 signals on 0.1" pins, for clipping on probes. |

---

## Sheet 2: Muxes (bench inputs, always-on supply, 5V RF and 12V switches)

**In one sentence:** protects the banana jacks, makes a small always-on 3.3 V supply, and holds the
switches for the two bench-only rails.

### Bench inputs: TVS diodes D4–D7

```
 jack ──┬──► rest of the board
        │
       TVS   "pressure relief valve"
        │    does nothing normally,
       GND   dumps spikes to ground
```

Plugging a lead in, or touching a jack, can make a short voltage spike. The TVS ignores normal voltage and
only conducts during a spike, sending it to ground before it reaches the chips.

### Always-on supply (AUX) and the 2.5 V reference

```
 3V3 jack ─►|─┐
 5V  jack ─►|─┤
 5VRF jack─►|─┼─► VAUX ─► LDO ─► +3V3_AUX
 12V jack ─►|─┤         (U9)      │
 USB 5V ──►|──┘                   └─► 2.5 V ref
     diodes: "highest one wins"        (U10)
```

- **Why it exists:** the circuit that keeps every rail OFF needs power **before anything else is on**.
  So it takes power from every input at once.
- **The diodes (D8–D10):** one-way valves. Whichever input is highest powers VAUX. The others are shut off
  automatically and nothing flows backward between jacks.
- **The LDO (U9):** turns whatever VAUX is (about 3 to 12 V) into a steady 3.3 V.
- **The 2.5 V reference (U10 + R13):** a very accurate 2.5 V. The 3V3 and 5V muxes compare against it to
  decide "is the bench supply good enough to use?".

### 5V RF and 12V switches (U7, U8)

Same chip as the muxes on sheets 4 and 5, but with only one input (the bench jack). Here it's just a
protected on/off switch: current limit, soft start, overvoltage cut-off. USB can't supply these rails.

---

## Sheet 3: Power Control (the on/off switches and the meters)

**In one sentence:** the top half turns each rail on and off, the bottom half lets the Pico measure them.

### Rail Enable

```
 Pico says EN_x high ─┐
                      ├─► DIS_x LOW ─► rail ON
 DIP switch closed ───┘

 (neither) ─────────────► DIS_x HIGH ─► rail OFF
```

One rail, part by part:

```
        +3V3_AUX
           │
          4.7k  ← spring: holds DIS high (OFF)
           │
 DIS_x ────┼────► to the mux
           │
         [Q1]   ← switch to ground
           │
          GND

 EN_x ─100Ω─► Q1 gate
              │
             100k ← holds Q1 off if the
              │     Pico is unplugged
             GND
```

| Part | Plain-language job |
|---|---|
| **4.7k pull-up** | Holds DIS high, so the rail is **off by default**. Powered by AUX, so this works with no Pico. |
| **2N7002 (Q1–Q4)** | A switch. When the Pico sets EN high, it pulls DIS to ground: rail **on**. |
| **100 Ω gate resistor** | Softens the switching edge. |
| **100k pull-down** | Keeps the switch off while the Pico is booting, crashed or unplugged. |
| **DIP switch SW1** | Turns rails on by hand. For bench use with no laptop. |

**Rule:** rail ON = Pico EN **or** DIP switch. With neither, the rail stays off, always.

**How DIS turns the rail off:** DIS pushes the mux's overvoltage pins high through a diode. The mux thinks
its inputs are too high and disconnects. The diode only pushes one way, so the real overvoltage protection
still works when the rail is on.

### Rail Monitors

```
 rail ─► divider ─► Pico ADC   "did it come up?"
 mux ST ─► 100k ─► Pico GPIO   "PSU or USB?"
```

| Rail | 12V example |
|---|---|
| Divider | 470k over 100k |
| 12 V at the rail | becomes 2.11 V at the Pico pin |
| Firmware | measures 2.11 V, multiplies by 5.7, gets 12.0 V |

- The Pico can only measure 0 to 3.3 V, so the dividers scale each rail down.
- The 100 nF caps smooth out noise. The reading lags a few ms behind the real rail.
- 5V RF has no meter: the Pico ran out of ADC pins.
- The ST lines tell the Pico whether the 3V3 and 5V rails are on the bench supply (high) or USB (low).

---

## Sheets 4 and 5: 3V3 Mux and 5V Mux

**In one sentence:** each one picks bench supply or USB for its rail, and also limits current, ramps the
rail up gently, cuts off overvoltage and switches on/off.

```
 bench (via eFuse) ─► IN1 ┐
                          ├─ TPS2121 ─► OUT ─► J1
 USB-derived ───────► IN2 ┘    ▲
                               │
            DIS_x ──diode──► OV pins (off switch)
```

How it decides which source to use:

```
 bench ─► divider ─► PR1 ┐
                         ├─ compare
 2.5 V reference ──► CP2 ┘

 PR1 > 2.5 V  → use bench supply
 PR1 < 2.5 V  → switch to USB (in ~5 µs)
```

| Part group | Plain-language job |
|---|---|
| **PR1 divider** | "Is the bench supply good enough?" 3V3 switches to USB below 3.00 V, 5V below 4.52 V. |
| **Hysteresis resistor** | Adds a small gap between switch-down and switch-up voltages, so the mux doesn't flicker when the supply is right at the edge. |
| **4.7 V zener (D11, D13)** | Protects the PR1 pin if someone plugs 12 V into the wrong jack. |
| **OV dividers** | "Is this input too high?" If yes, that input is cut off. Also how DIS turns the rail off. |
| **BAT54A diodes (D12, D14)** | Let DIS force the OV pins high (off) without disturbing them when the rail is on. |
| **ILM resistor** | Backup current limit (the eFuse on sheet 6 is the main one). |
| **SS capacitor** | Soft start: the rail ramps up over a few ms instead of slamming on. |
| **Input / output caps** | Local energy storage. The output caps hold the rail up during the 5 µs switch-over. |

The two sheets are the same circuit. Only the resistor values differ (3.3 V vs 5 V thresholds).

---

## Sheet 6: Limiters (eFuses on the bench inputs)

**In one sentence:** a 0.9 A current limiter on each bench rail, so a shorted target can't overload the J1
cable (its contacts are rated 1 A).

```
 jack ─► TPS259621 eFuse ─► +x_LIM ─► mux IN1
          │
          ├─ ILM resistor: sets 0.9 A
          ├─ EN divider: turns on above ~2.4 V
          └─ OVCSEL: clamps output if input too high
```

What an eFuse is: a fuse that resets itself. On a short it holds the current at 0.9 A. If it gets too hot
it shuts off, then tries again every ~95 ms until the short is gone. Nothing to replace.

| Part | Plain-language job |
|---|---|
| **1.02k on ILM** | Sets the limit: 0.9 A. |
| **EN/UVLO divider** | Only turns on once the input is a real supply (above about 2.4 V; 12V: about 6.8 V). |
| **OVCSEL** | Picks the output clamp voltage: GND = 3.8 V, 402k = 5.7 V, open = 13.8 V. |
| **100 nF input cap** | Local filtering at the chip's input. |

The cost is about 0.1 V of drop at full current. Set the bench supply a little high if the target needs it.

---

## How the sheets connect

```
 banana jacks .............. sheet 1
      │
      ▼
 TVS clamps ──► AUX supply   sheet 2
      │             │
      ▼             ▼
 eFuses        on/off (DIS)  sheet 6 / 3
      │             │
      ▼             ▼
 muxes & switches ◄─┘        sheets 4,5,2
      │
      ├──► J1 ──► target
      │
      ▼
 meters ──► Pico ADC         sheet 3
 Pico EN ──► on/off          sheet 1 → 3
```

Sheets share wires by **net name**: a wire called `DIS_3V3` on sheet 3 is the same wire as `DIS_3V3` on
sheet 4, even though no line is drawn between them.
