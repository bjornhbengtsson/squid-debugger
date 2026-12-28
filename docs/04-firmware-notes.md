# 4. Firmware notes (Pico)

The hardware assumes the firmware follows these rules. The SquidSat firmware will live at [ASU-SDSL on GitHub](https://github.com/ASU-SDSL).

## Power control
- **Boot with every rail OFF.** `EN_3V3`, `EN_5V`, `EN_5VRF` and `EN_12V` (GP16–19) stay low or Hi-Z until the user
  asks for a rail. The 100 kΩ gate pull-downs already hold the rails off before the firmware runs.
- **Enable a rail:** drive `EN_x` high. Then confirm it on the ADC (GP26–28) after the soft-start time:
  ≈4 ms (3V3), ≈6 ms (5V), ≈15 ms (12V).
- **Read rail voltages:** V_rail = V_adc × 1.499 (3V3), × 2.0 (5V), × 5.7 (12V). 5V RF has no monitor.
- **Source status:** GP14 / GP15 (`PICO_ST_3V3/5V`): high = running from the bench PSU, low = running from USB.
  Disable the Pico's internal pulls on these pins: the line is driven through 100 kΩ.
- **Over-current looks like a low rail.** The bench-rail eFuses (0.9 A) have no fault line to the Pico. A limited or
  retrying rail shows up as `EN_x` high with the ADC reading low or pulsing every 95 ms. Report it and turn the rail off.
- The DIP switch can force rails on regardless of firmware. Report it if a rail is up but `EN_x` is low.

## Debug signals
- **MCU_RESET (GP4):** drive it **low or Hi-Z only, never actively high** (emulate open drain). The target has its
  own reset pull-up.
- **Keep SWCLK/SWDIO/SWO/UART Hi-Z until the target rail is confirmed up** (from the ADC, or by sensing the target),
  to avoid back-powering an unpowered target.
- Series resistors are fitted: 100 Ω (SWCLK, SWDIO, RESET, UART_TX) and 1 kΩ (SWO, UART_RX). The Pico-side nets are
  named `PICO_SWCLK` … `PICO_UART_RX`.

## CAN (MCP2515 on SPI1)
- SPI ≤ 10 MHz. Crystal 16 MHz.
- Pins: GP10 SCK, GP11 MOSI, GP12 MISO, GP13 CS, GP20 INT (active low), GP21 RESET (active low, 10 k pull-up).
- TCAN330: GP6 = S (high = silent / listen-only, good for sniffing), GP7 = SHDN (high = shutdown).
- No 120 Ω termination on the board: it is a plug on P4 pins 5 and 6. When to fit it: [bench procedure 7.3](07-bench-procedure.md#73-can-terminator).

## USB budget
USB 2.0 allows 500 mA. U4 limits the target's share at 0.40 A typical (0.32–0.48 A); the Pico's own ≈ 50–100 mA comes
on top, so the worst case slightly exceeds 500 mA. That 0.4 A is shared by `+5V_TGT` and the 3.3 V buck (about 0.5 A
at 3.3 V if 5 V is unloaded). Details: [2.10](02-power-architecture.md). Heavy targets belong on the bench PSU.

## Demo code
[`film-review/code/pico_demo.c`](../film-review/code/pico_demo.c) is the code shown in the design film. One pass: turn on
3.3 V and measure it, read the target's ID over SWD, print its UART log, read one CAN frame. It compiles with the Pico SDK
and passes a test against simulated chips (`film-review/code/test/run.sh`). **It has not run on a board**, and it is a
starting point, not the V1 firmware: no USB probe, no SWO, no 5 V, 5 V RF or 12 V control.

**Change this before running it on a board:** it waits 10 ms before checking the 3.3 V rail. The ADC filter (R50, R51, C42:
3.3 ms) is slower than that, so a good rail reads about 2.98 V, below the 3.0 V limit, and the demo turns it off. Use
`sleep_ms(40)`. The simulated rail has no filter, so the test does not show this.
