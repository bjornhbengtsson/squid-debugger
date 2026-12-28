// Host stand-ins for the few SDK calls the demo makes. Chip models are in ../sim.c.
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
typedef unsigned int uint;
typedef struct { int n; } uart_inst_t, spi_inst_t;
extern uart_inst_t uart1_; extern spi_inst_t spi1_;
#define uart1 (&uart1_)
#define spi1 (&spi1_)
enum { GPIO_IN = 0, GPIO_OUT = 1, GPIO_FUNC_SPI = 1, GPIO_FUNC_UART = 2 };
bool stdio_init_all(void);
void gpio_init(uint), gpio_put(uint, bool), gpio_set_dir(uint, bool), gpio_set_function(uint, int);
bool gpio_get(uint);
void sleep_ms(uint32_t), sleep_us(uint64_t), tight_loop_contents(void);
void adc_init(void), adc_gpio_init(uint), adc_select_input(uint);
uint16_t adc_read(void);
uint uart_init(uart_inst_t *, uint), spi_init(spi_inst_t *, uint);
bool uart_is_readable(uart_inst_t *);
char uart_getc(uart_inst_t *);
int spi_write_blocking(spi_inst_t *, const uint8_t *, size_t), spi_read_blocking(spi_inst_t *, uint8_t, uint8_t *, size_t);
