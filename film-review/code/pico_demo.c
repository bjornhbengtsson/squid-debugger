// The code shown in the design review film (section FIRMWARE CONTROLLER).
// One pass through what the Pico does: power the target, identify it over SWD, read its log, read one CAN frame.
// Pins: docs/01. Rules: docs/04. The film takes its lines from between the "film:" markers, so what is on screen is
// what compiles here (Pico SDK 2.x) and what test/ checks against simulated chips. It has not run on the board yet.
#include <stdio.h>
#include "pico/stdlib.h"
#include "hardware/adc.h"
#include "hardware/spi.h"
#include "hardware/uart.h"

enum { SWCLK = 2, SWDIO = 3, UART_TX = 8, UART_RX = 9, CAN_SCK = 10, CAN_MOSI = 11, CAN_MISO = 12, CAN_CS = 13,
       EN_3V3 = 16, CAN_INT = 20, CAN_RST = 21, ADC_3V3 = 26 };

// ---- SWD, bit by bit. Least significant bit first; the target samples SWDIO on the rising edge of SWCLK.
static void swd_out(uint32_t bits, int n) {
    for (; n--; bits >>= 1) {
        gpio_put(SWCLK, 0);
        gpio_put(SWDIO, bits & 1);
        sleep_us(1);
        gpio_put(SWCLK, 1);
        sleep_us(1);
    }
}

static uint32_t swd_in(int n) {
    uint32_t bits = 0;
    for (int i = 0; i < n; i++) {
        gpio_put(SWCLK, 0);
        sleep_us(1);
        bits |= (uint32_t)gpio_get(SWDIO) << i;
        gpio_put(SWCLK, 1);
        sleep_us(1);
    }
    return bits;
}

static void swd_connect(void) {
    gpio_put(SWCLK, 1);
    gpio_put(SWDIO, 1);
    gpio_set_dir(SWCLK, GPIO_OUT);
    gpio_set_dir(SWDIO, GPIO_OUT);
    swd_out(0xFFFFFFFF, 32), swd_out(0xFFFFFFFF, 32);   // line reset: at least 50 ones
    swd_out(0xE79E, 16);                                // switch the port from JTAG to SWD
    swd_out(0xFFFFFFFF, 32), swd_out(0xFFFFFFFF, 32);
    swd_out(0, 8);                                      // idle
}

// ---- MCP2515
static void can_write(uint8_t reg, uint8_t value) {
    uint8_t m[3] = {0x02, reg, value};
    gpio_put(CAN_CS, 0);
    spi_write_blocking(spi1, m, 3);
    gpio_put(CAN_CS, 1);
}

static void can_start(void) {
    spi_init(spi1, 10 * 1000 * 1000);                   // the chip's limit; mode 0 is the SDK default
    gpio_set_function(CAN_SCK, GPIO_FUNC_SPI);
    gpio_set_function(CAN_MOSI, GPIO_FUNC_SPI);
    gpio_set_function(CAN_MISO, GPIO_FUNC_SPI);
    gpio_init(CAN_CS), gpio_put(CAN_CS, 1), gpio_set_dir(CAN_CS, GPIO_OUT);
    gpio_init(CAN_INT);
    gpio_init(CAN_RST), gpio_put(CAN_RST, 0), gpio_set_dir(CAN_RST, GPIO_OUT);
    sleep_ms(1);
    gpio_put(CAN_RST, 1);                               // wakes in configuration mode
    sleep_ms(5);
    can_write(0x2A, 0x00);                              // CNF1..3: 500 kbps from 16 MHz, 16 quanta, sampled at 75 %
    can_write(0x29, 0xAC);
    can_write(0x28, 0x03);
    can_write(0x60, 0x60);                              // RXB0CTRL: take every frame
    can_write(0x2B, 0x01);                              // CANINTE: INT goes low when buffer 0 is full
    can_write(0x0F, 0x00);                              // CANCTRL: normal mode
}

int main(void) {
    stdio_init_all();
    gpio_init(EN_3V3), gpio_set_dir(EN_3V3, GPIO_OUT);  // low: rail off
    gpio_init(SWCLK), gpio_init(SWDIO);                 // inputs until the rail is up
    adc_init(), adc_gpio_init(ADC_3V3);

    // film: power
    gpio_put(EN_3V3, 1);               // rail on
    sleep_ms(10);                      // soft start 4 ms
    adc_select_input(0);               // GP26
    float v = adc_read() * 3.3f / 4096 * 1.499f;
    if (v < 3.0f) gpio_put(EN_3V3, 0); // fault: off
    // film: end
    printf("3.3 V rail: %.2f V\n", v);
    if (v < 3.0f) return 1;

    // film: swd
    swd_connect();                     // select SWD
    swd_out(0xA5, 8);                  // read IDCODE
    gpio_set_dir(SWDIO, GPIO_IN);      // let go of SWDIO
    swd_in(1);                         // turnaround
    uint32_t ack = swd_in(3);          // 1 = OK
    uint32_t id = swd_in(32);          // F103: 0x1BA01477
    // film: end
    uint32_t parity = swd_in(1);
    swd_in(1);
    bool good = ack == 1 && parity == (uint32_t)__builtin_parity(id);
    printf("SWD ack %lu, IDCODE %08lX, %s\n", (unsigned long)ack, (unsigned long)id, good ? "good" : "bad");

    // film: uart
    uart_init(uart1, 115200);
    gpio_set_function(UART_TX, GPIO_FUNC_UART);
    gpio_set_function(UART_RX, GPIO_FUNC_UART);
    while (uart_is_readable(uart1))
        putchar(uart_getc(uart1));     // target log to PC
    // film: end

    can_start();
    while (gpio_get(CAN_INT)) tight_loop_contents();
    // film: can
    uint8_t cmd = 0x90, f[13];         // read RX buffer 0
    gpio_put(CAN_CS, 0);
    spi_write_blocking(spi1, &cmd, 1);
    spi_read_blocking(spi1, 0, f, 13);
    gpio_put(CAN_CS, 1);               // clears the flag
    uint16_t can_id = f[0] << 3 | f[1] >> 5;
    // film: end
    printf("CAN id %03X, %d bytes, first %02X\n", can_id, f[4] & 15, f[5]);
    return 0;
}
