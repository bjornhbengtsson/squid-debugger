// Runs ../pico_demo.c against models of the 3.3 V rail, an STM32F103 debug port, a talking UART and an MCP2515.
//   sh run.sh
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "mock/mock.h"
#define NEED(c, why) do { if (!(c)) { printf("FAIL: %s\n", why); exit(1); } } while (0)
uart_inst_t uart1_; spi_inst_t spi1_;
static bool out[30], dir[30]; static int func[30];
static double now, on_at = -1; static uint channel; static bool adc_pin;
static double rail(void) { double fail = getenv("SHORT") ? 0.4 : 3.3; return on_at < 0 ? 0 : fmin(fail, (now - on_at) * 800); }  // 800 V/s

// --- SW-DP: samples on the rising edge, changes its output after the rising edge (ARM IHI 0031)
static int ones, state, count, ack_bits; static uint32_t shift; static uint64_t reply; static bool drives, level; static uint16_t last16;
static bool selected, reset_ok; int id_reads;
static void swclk_rise(void) {
    NEED(rail() > 3.0, "SWD driven before the rail is up");
    bool b = dir[3] ? out[3] : (drives ? level : 1);
    NEED(!(dir[3] && drives), "both sides drive SWDIO");
    if (state == 2) {                                   // turnaround done, then ACK, data, parity
        if (count == 0) drives = 1;
        if (count < 36) level = reply >> count & 1; else drives = 0, state = 0, ones = 0;
        count++; return;
    }
    last16 = last16 >> 1 | b << 15;
    if (last16 == 0xE79E) selected = 1;
    if (b) { if (++ones >= 50) reset_ok = selected, state = 0, count = 0; }
    else { if (ones >= 50) { count = 0; state = 0; ones = 0; return; } ones = 0; }
    if (!reset_ok) return;
    if (state == 0 && b && ones < 50) { state = 1; shift = 1; count = 1; return; }
    if (state == 1) {
        shift |= (uint32_t)b << count++;
        if (count == 8) {
            NEED(shift == 0xA5, "request is not a read of IDCODE");
            uint32_t id = 0x1BA01477; reply = 1 | (uint64_t)id << 3 | (uint64_t)__builtin_parity(id) << 35; state = 2; count = 0; id_reads++;
        }
    }
}
// --- MCP2515 registers behind SPI
static uint8_t reg[128], rx[13] = {0x24, 0x60, 0, 0, 3, 0xCA, 0xFE, 0x01}; static int byte_n; static uint8_t op, addr; static bool config;
static uint8_t can_byte(uint8_t in) {
    NEED(!out[13] && dir[13], "SPI without chip select");
    uint8_t o = 0; int n = byte_n++;
    if (n == 0) op = in;
    else if (op == 0x02) { if (n == 1) addr = in; else { NEED(config || addr == 0x0F || addr > 0x2A, "CNF written outside configuration mode"); reg[addr++ & 127] = in; if (reg[0x0F] >> 5 == 0 && addr == 0x10) config = 0; } }
    else if (op == 0x90) o = rx[n - 1];
    else NEED(0, "unknown MCP2515 instruction");
    return o;
}
static bool rx_full(void) { return !config && reg[0x2B] & 1 && reg[0x2A] == 0 && reg[0x29] == 0xAC && reg[0x28] == 3; }
static bool taken;
// --- pins
bool stdio_init_all(void) { return 1; }
void gpio_init(uint p) { dir[p] = out[p] = 0; func[p] = 0; }
void gpio_set_dir(uint p, bool d) { dir[p] = d; if (p <= 3 && d) NEED(rail() > 3.0, "debug pin driven before the rail is up"); }
void gpio_set_function(uint p, int f) { func[p] = f; if (p == 8) NEED(rail() > 3.0, "UART driven before the rail is up"); }
void gpio_put(uint p, bool v) {
    bool rose = v && !out[p]; out[p] = v;
    if (p == 16 && dir[16]) on_at = v ? now : -1;
    if (p == 2 && rose && dir[2]) swclk_rise();
    if (p == 13) { if (rose && op == 0x90 && byte_n == 14) taken = 1; if (rose) byte_n = 0; }
    if (p == 21 && rose) config = 1, reg[0x0F] = 0x87;
}
bool gpio_get(uint p) { if (p == 3) { NEED(!dir[3], "reading SWDIO while driving it"); return drives ? level : 1; } if (p == 20) return !(rx_full() && !taken); return out[p]; }
void sleep_ms(uint32_t t) { now += t * 1e-3; }
void sleep_us(uint64_t t) { now += t * 1e-6; }
void tight_loop_contents(void) { static int n; NEED(++n < 1000, "no CAN interrupt"); }
void adc_init(void) {} void adc_gpio_init(uint p) { adc_pin = p == 26; } void adc_select_input(uint c) { channel = c; }
uint16_t adc_read(void) { NEED(adc_pin && channel == 0, "wrong ADC input"); return rail() * 100 / 149.9 / 3.3 * 4096; }
uint uart_init(uart_inst_t *u, uint b) { NEED(b == 115200, "baud"); return b; }
static const char *log_ = "boot ok\n";
bool uart_is_readable(uart_inst_t *u) { return func[9] == GPIO_FUNC_UART && *log_; }
char uart_getc(uart_inst_t *u) { return *log_++; }
uint spi_init(spi_inst_t *s, uint b) { NEED(b <= 10000000, "SPI too fast"); return b; }
int spi_write_blocking(spi_inst_t *s, const uint8_t *d, size_t n) { NEED(func[10] == 1 && func[11] == 1 && func[12] == 1, "SPI pins"); for (size_t i = 0; i < n; i++) can_byte(d[i]); return n; }
int spi_read_blocking(spi_inst_t *s, uint8_t t, uint8_t *d, size_t n) { for (size_t i = 0; i < n; i++) d[i] = can_byte(t); return n; }
int demo_main(void);
int main(void) {
    int r = demo_main();
    if (getenv("SHORT")) { NEED(r == 1 && !out[16] && !id_reads, "a shorted rail must be switched off, with no SWD"); puts("PASS shorted rail"); return 0; }
    NEED(r == 0 && id_reads == 1 && taken && !*log_ && gpio_get(20), "not everything ran");
    puts("PASS normal run"); return 0;
}
