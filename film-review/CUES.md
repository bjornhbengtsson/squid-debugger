# Cue sheet

4:30.40 long, 24 fps, 1920 x 1080. The camera moves for about 0.7 s before and 0.95 s after each section starts.

## 0:00.00 to 0:02.80  Opening: logo

- 0:00.00  Black, one strip of light walks across the logo

## 0:02.80 to 0:07.20  Opening: back

- 0:02.80  Pull back, the back parts land in layers

## 0:07.20 to 0:10.40  Opening: name

- 0:07.20  Light passes over 'Squid Debugger V1'

## 0:10.40 to 0:12.60  Opening: flip

- 0:10.40  Camera goes around the edge of the board

## 0:12.60 to 0:17.40  Opening: front

- 0:12.60  Front parts land, the Pico last

## 0:17.40 to 0:30.90  FOUR-RAIL BENCH INPUT

- 0:19.00  Current leaves the four jacks

## 0:30.90 to 0:40.90  SQUIDSAT BUS INTERFACES

- 0:32.15  Cable 1 lights up: OBC Rev2
- 0:32.85  Cable 2 lights up: EPS V0.5
- 0:33.55  Cable 3 lights up: DANT Rev1
- 0:34.25  Cable 4 lights up: Backplane V0
- 0:34.95  Cable 5 lights up: Connector V1.5

## 0:40.90 to 0:55.90  SQUID STANDARD DEBUG PORT

- 0:41.80  Current reaches the port

## 0:55.90 to 1:09.90  TRANSIENT CLAMP

- 0:57.40  Schematic starts drawing itself
- 1:00.50  Current starts. 5 V passes, D5 does nothing
- 1:02.80  Hot-plug spike, about 10 V: D5 stays off
- 1:05.40  ESD or surge above 14.4 V: D5 conducts
- 1:07.00  Spike over: D5 turns off by itself

## 1:09.90 to 1:30.40  ELECTRONIC FUSE

- 1:11.40  Schematic starts drawing itself
- 1:14.50  Current starts. Normal load passes
- 1:16.70  Short circuit: held at 0.90 A
- 1:18.50  Too hot: output off
- 1:19.80  Retries every 95 ms while shorted
- 1:20.90  Retry pulse
- 1:22.00  Short removed: recovers by itself
- 1:24.61  Input below 3.52 V: output off
- 1:26.67  Input above 3.84 V: output on again

## 1:30.40 to 1:45.40  AUXILIARY SUPPLY

- 1:31.90  Schematic starts drawing itself
- 1:35.00  Current starts. USB alone powers the control logic
- 1:37.80  12 V arrives: the highest input takes over
- 1:41.20  12 V removed: USB carries on, no interruption

## 1:45.40 to 2:00.40  USB FALLBACK SUPPLY

- 1:46.90  Schematic starts drawing itself
- 1:50.00  Current starts. USB feeds the 5 V and 3.3 V rails
- 1:52.80  5 V rail shorted: held at 0.40 A, D1 lights
- 1:56.40  Short removed: D1 off, normal load again

## 2:00.40 to 2:19.40  SOURCE SELECTION

- 2:01.90  Schematic starts drawing itself
- 2:05.80  Current starts, bench supply selected
- 2:08.00  Bench supply sags
- 2:09.00  Switches to USB (amber to blue)
- 2:11.40  Bench supply recovers to 4.60 V, stays on USB
- 2:15.00  Bench supply rises again
- 2:15.33  Switches back to bench (blue to amber)

## 2:19.40 to 2:34.90  OVERVOLTAGE CUT-OFF

- 2:20.90  Schematic starts drawing itself
- 2:24.00  Current starts. OV1 sits at 0.92 V, below the 1.06 V limit
- 2:26.40  Bench supply turned up too far
- 2:27.75  Above 5.75 V: input disconnected
- 2:31.13  Back below the limit: input reconnects

## 2:34.90 to 2:59.90  FIRMWARE CONTROLLER

- 2:36.40  Schematic starts drawing itself
- 2:39.50  Current starts. Power: 3.3 V rail on, then measured
- 2:44.10  SWD: reads the target MCU's ID
- 2:49.50  UART: passes the target's log to the PC
- 2:53.70  SPI: reads a CAN frame from the controller

## 2:59.90 to 3:13.90  RAIL CONTROL

- 3:01.40  Schematic starts drawing itself
- 3:04.50  Current starts. Pico absent or GP17 low: DIS high, rail off
- 3:07.30  GP17 high: Q2 pulls DIS low, rail on

## 3:13.90 to 3:26.90  MANUAL OVERRIDE

- 3:15.40  Schematic starts drawing itself
- 3:18.50  Current starts. Default: DIS high, rail off
- 3:20.90  SW1 position 2 closed: DIS low, rail on

## 3:26.90 to 3:40.90  RAIL TELEMETRY

- 3:28.40  Schematic starts drawing itself
- 3:31.50  Current starts. Rail rises: the Pico reads half of it
- 3:34.10  5 V confirmed
- 3:36.30  Mux switched: ST low tells the Pico it is on USB

## 3:40.90 to 3:55.90  CAN INTERFACE

- 3:42.40  Schematic starts drawing itself
- 3:45.50  Current starts. Joins the bus as a node: sends and receives
- 3:50.30  Silent mode: listens, transmits nothing

## 3:55.90 to 4:10.40  STATUS INDICATORS

- 3:57.40  Schematic starts drawing itself
- 4:00.50  Current starts. UART idle: lines sit high, so D2 and D3 stay lit
- 4:03.00  USB overcurrent: FLG goes low, D1 lights
- 4:05.80  UART traffic: D2 and D3 flicker

## 4:10.40 to 4:22.40  FOUR-LAYER STACK-UP

- 4:10.60  The four copper layers part
- 4:14.40  Layer 1 lights up
- 4:15.80  Layer 2 lights up
- 4:17.20  Layer 3 lights up
- 4:18.60  Layer 4 lights up

## 4:22.40 to 4:30.40  SQUID DEBUGGER V1

- 4:22.20  Layers close
- 4:24.00  Board whole again, current runs, last line on screen
- 4:29.60  Fade to black

