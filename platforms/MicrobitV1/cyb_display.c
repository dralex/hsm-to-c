/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * BBC micro:bit v1: the 5x5 display - pictures, glyphs, scrolling, animations
 *
 * Copyright (C) 2026 Alexey Fedoseev <aleksey@fedoseev.net>
 *
 * This program is free software; you can redistribute it and/or
 * modify it under the terms of the GNU Lesser General Public
 * License as published by the Free Software Foundation; either
 * version 3 of the License, or (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
 * Lesser General Public License for more details.
 *
 * You should have received a copy of the GNU Lesser General Public License
 * along with this program. If not, see https://www.gnu.org/licenses/
 *
 * ----------------------------------------------------------------------------- */

#include <string.h>

#include "cyb_board.h"
#include "cyb_display.h"
#include "cyb_font.h"
#include "cyb_nrf51.h"
#include "cyb_serial.h"
#include "cyb_timer.h"
#include "sm.h"

#define SIZE 5
#define PIXELS (SIZE * SIZE)
#define ROWS 3
#define COLUMNS 9
#define ROW_PIN 13UL
#define COLUMN_PIN 4UL
#define ROW_PINS (((1UL << ROWS) - 1UL) << ROW_PIN)
#define COLUMN_PINS (((1UL << COLUMNS) - 1UL) << COLUMN_PIN)
#define NO_LED 0xFFU
/* A row lit for ROW_US microseconds: the frame of 9 ms, 111 Hz */
#define ROW_US 3000UL
#define TIMER_PRESCALER 4UL
#define LEVELS 10
#define FULL (LEVELS - 1)
#define NUMBER_SIZE 12U
#define FAULT_DELAY 4000UL

/* The matrix of the board: column, row -> x, y */
static const uint8_t leds[COLUMNS][ROWS][2] = {
    {{0, 0}, {4, 2}, {2, 4}},
    {{2, 0}, {0, 2}, {4, 4}},
    {{4, 0}, {2, 2}, {0, 4}},
    {{4, 3}, {1, 0}, {0, 1}},
    {{3, 3}, {3, 0}, {1, 1}},
    {{2, 3}, {3, 4}, {2, 1}},
    {{1, 3}, {1, 4}, {3, 1}},
    {{0, 3}, {NO_LED, NO_LED}, {4, 1}},
    {{1, 2}, {NO_LED, NO_LED}, {3, 2}},
};

/* The time a row is on at a level, about doubled a level */
static const uint16_t on_us[LEVELS] = {0, 30, 60, 120, 240, 480, 960, 1500, 2200, ROW_US};

typedef enum { IDLE, SCROLL, ANIMATE } Mode;

static volatile uint32_t row_columns[ROWS];
static volatile unsigned row;
static volatile unsigned level = FULL;
static CybImage shown;
static int enabled;

static Mode mode;
static char text[CYB_SCROLL_SIZE];
static const char *cursor;
static unsigned long period;
static unsigned long last_step;
static uint32_t glyph;
static unsigned glyph_column;
static int gap;
static unsigned tail;

static CybImage pixel_bit(int x, int y)
{
    return 1UL << (PIXELS - 1 - (SIZE * y + x));
}

static int inside(int x, int y)
{
    return x >= 0 && x < SIZE && y >= 0 && y < SIZE;
}

void TIMER2_IRQHandler(void)
{
    if (NRF_TIMER2->EVENTS_COMPARE[1]) {
        NRF_TIMER2->EVENTS_COMPARE[1] = 0;
        NRF_GPIO->OUTSET = COLUMN_PINS;
    }
    if (NRF_TIMER2->EVENTS_COMPARE[0]) {
        NRF_TIMER2->EVENTS_COMPARE[0] = 0;
        NRF_GPIO->OUTSET = COLUMN_PINS;
        NRF_GPIO->OUTCLR = ROW_PINS;
        row = (row + 1) % ROWS;
        if (level > 0 && row_columns[row]) {
            NRF_GPIO->OUTSET = 1UL << (ROW_PIN + row);
            NRF_GPIO->OUTCLR = row_columns[row];
        }
        /* beyond the row at the full level: never reached */
        NRF_TIMER2->CC[1] = level == FULL ? ROW_US + 1UL : on_us[level];
    }
}

static void masks(CybImage image, uint32_t columns[ROWS])
{
    for (unsigned r = 0; r < ROWS; r++) {
        columns[r] = 0;
        for (unsigned c = 0; c < COLUMNS; c++) {
            uint8_t x = leds[c][r][0];
            uint8_t y = leds[c][r][1];
            if (x != NO_LED && (image & pixel_bit(x, y))) {
                columns[r] |= 1UL << (COLUMN_PIN + c);
            }
        }
    }
}

#ifdef CYB_EMULATOR
static void print_image(CybImage image)
{
    char line[PIXELS + SIZE];
    size_t n = 0;
    for (int y = 0; y < SIZE; y++) {
        for (int x = 0; x < SIZE; x++) {
            line[n++] = (image & pixel_bit(x, y)) ? '#' : '.';
        }
        line[n++] = y + 1 < SIZE ? '/' : '\0';
    }
    hal_print("DISPLAY ");
    hal_println(line);
}
#endif

static void apply(CybImage image)
{
    uint32_t columns[ROWS];
    image &= (1UL << PIXELS) - 1UL;
    if (image == shown) {
        return;
    }
    shown = image;
    masks(image, columns);
    for (unsigned r = 0; r < ROWS; r++) {
        row_columns[r] = columns[r];
    }
#ifdef CYB_EMULATOR
    print_image(image);
#endif
}

static void pins_on(void)
{
    NRF_GPIO->OUTCLR = ROW_PINS;
    NRF_GPIO->OUTSET = COLUMN_PINS;
    for (unsigned r = 0; r < ROWS; r++) {
        NRF_GPIO->PIN_CNF[ROW_PIN + r] = GPIO_PIN_CNF_DIR_Output | GPIO_PIN_CNF_INPUT_Disconnect;
    }
    for (unsigned c = 0; c < COLUMNS; c++) {
        NRF_GPIO->PIN_CNF[COLUMN_PIN + c] = GPIO_PIN_CNF_DIR_Output |
                                           GPIO_PIN_CNF_INPUT_Disconnect;
    }
}

void cyb_display_init(void)
{
    shown = 0;
    mode = IDLE;
    hal_display_on();
}

void hal_display_on(void)
{
    if (enabled) {
        return;
    }
    pins_on();
    NRF_TIMER2->TASKS_STOP = 1;
    NRF_TIMER2->TASKS_CLEAR = 1;
    NRF_TIMER2->MODE = TIMER_MODE_Timer;
    NRF_TIMER2->BITMODE = TIMER_BITMODE_32Bit;
    NRF_TIMER2->PRESCALER = TIMER_PRESCALER;
    NRF_TIMER2->CC[0] = ROW_US;
    NRF_TIMER2->CC[1] = ROW_US + 1UL;
    NRF_TIMER2->SHORTS = TIMER_SHORTS_COMPARE0_CLEAR;
    NRF_TIMER2->INTENSET = TIMER_INTEN_COMPARE(0) | TIMER_INTEN_COMPARE(1);
    NVIC_SetPriority(TIMER2_IRQn, CYB_PRIORITY_DISPLAY);
    NVIC_ClearPendingIRQ(TIMER2_IRQn);
    NVIC_EnableIRQ(TIMER2_IRQn);
    NRF_TIMER2->TASKS_START = 1;
    enabled = 1;
}

void hal_display_off(void)
{
    if (!enabled) {
        return;
    }
    NRF_TIMER2->TASKS_STOP = 1;
    NVIC_DisableIRQ(TIMER2_IRQn);
    NRF_GPIO->OUTCLR = ROW_PINS;
    for (unsigned c = 0; c < COLUMNS; c++) {
        NRF_GPIO->PIN_CNF[COLUMN_PIN + c] = GPIO_PIN_CNF_INPUT_Disconnect;
    }
    enabled = 0;
}

/* The next character of the UTF-8 text; a broken sequence is one '?' */
static const char *next_char(const char *s, unsigned long *code)
{
    unsigned char c = (unsigned char)*s++;
    unsigned extra;
    unsigned long value;
    if (c < 0x80U) {
        *code = c;
        return s;
    }
    if (c >= 0xC2U && c <= 0xDFU) {
        extra = 1;
        value = c & 0x1FU;
    } else if (c >= 0xE0U && c <= 0xEFU) {
        extra = 2;
        value = c & 0x0FU;
    } else if (c >= 0xF0U && c <= 0xF4U) {
        extra = 3;
        value = c & 0x07U;
    } else {
        while (((unsigned char)*s & 0xC0U) == 0x80U) {
            s++;
        }
        *code = '?';
        return s;
    }
    for (unsigned i = 0; i < extra; i++) {
        if (((unsigned char)*s & 0xC0U) != 0x80U) {
            *code = '?';
            return s;
        }
        value = (value << 6) | ((unsigned char)*s++ & 0x3FU);
    }
    *code = value;
    return s;
}

static uint32_t find_glyph(unsigned long code)
{
    unsigned low = 0;
    unsigned high = cyb_font_count;
    while (low < high) {
        unsigned middle = (low + high) / 2;
        if (cyb_font_codes[middle] < code) {
            low = middle + 1;
        } else {
            high = middle;
        }
    }
    if (low < cyb_font_count && cyb_font_codes[low] == code) {
        return cyb_font_glyphs[low];
    }
    return code == '?' ? 0 : find_glyph('?');
}

CybImage hal_image(const char *picture)
{
    CybImage image = 0;
    int pixel = 0;
    for (; *picture && pixel < PIXELS; picture++) {
        char c = *picture;
        if (c == ' ' || c == '\t' || c == '\r' || c == '\n' || c == ':' || c == '|') {
            continue;
        }
        if (c == '#') {
            image |= 1UL << (PIXELS - 1 - pixel);
        }
        pixel++;
    }
    return image;
}

CybImage hal_image_shift(CybImage image, int dx, int dy)
{
    CybImage moved = 0;
    for (int y = 0; y < SIZE; y++) {
        for (int x = 0; x < SIZE; x++) {
            if ((image & pixel_bit(x, y)) && inside(x + dx, y + dy)) {
                moved |= pixel_bit(x + dx, y + dy);
            }
        }
    }
    return moved;
}

CybImage hal_image_symbol(const char *ch)
{
    unsigned long code;
    if (*ch == '\0') {
        return 0;
    }
    (void)next_char(ch, &code);
    uint32_t g = find_glyph(code);
    return hal_image_shift(CYB_GLYPH_IMAGE(g), (int)(SIZE - CYB_GLYPH_WIDTH(g)) / 2, 0);
}

static void still(void)
{
    mode = IDLE;
}

void hal_display_image(CybImage image)
{
    still();
    apply(image);
}

void hal_display_show(const char *picture)
{
    hal_display_image(hal_image(picture));
}

void hal_display_symbol(const char *ch)
{
    hal_display_image(hal_image_symbol(ch));
}

void hal_display_clear(void)
{
    hal_display_image(0);
}

void hal_display_pixel(int x, int y, int on)
{
    if (!inside(x, y)) {
        return;
    }
    still();
    apply(on ? shown | pixel_bit(x, y) : shown & ~pixel_bit(x, y));
}

int hal_display_get_pixel(int x, int y)
{
    return inside(x, y) && (shown & pixel_bit(x, y)) != 0;
}

void hal_display_stop(void)
{
    still();
}

void hal_display_brightness(int value)
{
    level = value < 0 ? 0U : value > FULL ? (unsigned)FULL : (unsigned)value;
}

static void start(Mode next, const char *s, unsigned long ms)
{
    strncpy(text, s, sizeof(text) - 1);
    text[sizeof(text) - 1] = '\0';
    cursor = text;
    period = ms ? ms : CYB_SCROLL_MS;
    last_step = hal_time();
    mode = next;
}

/* The next column of the scrolled text, 0 after its end: bit 4 - y */
static int next_column(uint32_t *column)
{
    if (glyph_column < CYB_GLYPH_WIDTH(glyph)) {
        *column = 0;
        for (int y = 0; y < SIZE; y++) {
            if (CYB_GLYPH_IMAGE(glyph) & pixel_bit((int)glyph_column, y)) {
                *column |= 1UL << (SIZE - 1 - y);
            }
        }
        glyph_column++;
        gap = 1;
        return 1;
    }
    if (gap) {
        gap = 0;
        *column = 0;
        return 1;
    }
    if (*cursor == '\0') {
        return 0;
    }
    unsigned long code;
    cursor = next_char(cursor, &code);
    glyph = find_glyph(code);
    glyph_column = 0;
    return next_column(column);
}

/* A column in from the right; 0 when the text has left */
static int scroll_step(void)
{
    uint32_t column = 0;
    if (!next_column(&column)) {
        if (tail == 0) {
            return 0;
        }
        tail--;
    }
    CybImage image = hal_image_shift(shown, -1, 0);
    for (int y = 0; y < SIZE; y++) {
        if (column & (1UL << (SIZE - 1 - y))) {
            image |= pixel_bit(SIZE - 1, y);
        }
    }
    apply(image);
    return 1;
}

void hal_display_scroll(const char *s, unsigned long step_ms)
{
    apply(0);
    start(SCROLL, s, step_ms);
    glyph = 0;
    glyph_column = 0;
    gap = 0;
    tail = SIZE - 1;
}

/* The next frame; 0 after the last */
static int animate_step(void)
{
    unsigned long code;
    if (*cursor == '\0') {
        return 0;
    }
    cursor = next_char(cursor, &code);
    uint32_t g = find_glyph(code);
    apply(hal_image_shift(CYB_GLYPH_IMAGE(g), (int)(SIZE - CYB_GLYPH_WIDTH(g)) / 2, 0));
    return 1;
}

void hal_display_animate(const char *symbols, unsigned long frame_ms)
{
    start(ANIMATE, symbols, frame_ms);
    if (!animate_step()) {
        apply(0);
    }
}

void hal_display_number(long n)
{
    char digits[NUMBER_SIZE];
    size_t i = sizeof(digits);
    unsigned long magnitude = n < 0 ? 0UL - (unsigned long)n : (unsigned long)n;
    digits[--i] = '\0';
    do {
        digits[--i] = (char)('0' + magnitude % 10UL);
        magnitude /= 10UL;
    } while (magnitude > 0);
    if (n < 0) {
        digits[--i] = '-';
    }
    if (digits[i + 1] == '\0') {
        hal_display_symbol(digits + i);
    } else {
        hal_display_scroll(digits + i, 0);
    }
}

void cyb_display_update(void)
{
    unsigned long now = hal_time();
    while (mode != IDLE && now - last_step >= period) {
        last_step += period;
        if (!(mode == SCROLL ? scroll_step() : animate_step())) {
            mode = IDLE;
            cyb_board_dispatch(DISPLAY_DONE_SIG);
            return;
        }
    }
}

void cyb_display_fault(void)
{
    uint32_t columns[ROWS];
    masks(CYB_GLYPH_IMAGE(find_glyph(0x2639UL)), columns);
    pins_on();
    for (;;) {
        for (unsigned r = 0; r < ROWS; r++) {
            NRF_GPIO->OUTSET = 1UL << (ROW_PIN + r);
            NRF_GPIO->OUTCLR = columns[r];
            for (volatile unsigned long i = 0; i < FAULT_DELAY; i++) {
            }
            NRF_GPIO->OUTSET = COLUMN_PINS;
            NRF_GPIO->OUTCLR = ROW_PINS;
        }
    }
}
