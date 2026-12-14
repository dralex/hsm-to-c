/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * Linux console: the LCD 1602 displays - a line LCD <row> |<text>| a changed row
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

#include <stdio.h>
#include <string.h>

#include "cyb_lcd1602_i2c.h"

static void device_init(unsigned index)
{
    (void)index;
}

static void device_row(unsigned index, int row, const char *text)
{
    if (cyb_lcd1602_i2c_count > 1) {
        printf("LCD %s %d |%s|\n", cyb_lcd1602_i2c_ids[index], row, text);
    } else {
        printf("LCD %d |%s|\n", row, text);
    }
}

static void blank(char *row)
{
    memset(row, ' ', CYB_LCD_COLUMNS);
    row[CYB_LCD_COLUMNS] = '\0';
}

/* the character c before the position *at of a field: 0 when there is no room */
static int put(char *field, int *at, char c)
{
    if (*at == 0) {
        return 0;
    }
    field[--*at] = c;
    return 1;
}

void cyb_lcd1602_i2c_init(void)
{
    for (unsigned i = 0; i < cyb_lcd1602_i2c_count; i++) {
        for (int row = 0; row < CYB_LCD_ROWS; row++) {
            blank(cyb_lcd1602_i2c_state[i].rows[row]);
            blank(cyb_lcd1602_i2c_state[i].shown[row]);
        }
        device_init(i);
    }
}

void cyb_lcd1602_i2c_clear(unsigned index)
{
    if (index < cyb_lcd1602_i2c_count) {
        for (int row = 0; row < CYB_LCD_ROWS; row++) {
            blank(cyb_lcd1602_i2c_state[index].rows[row]);
        }
    }
}

void cyb_lcd1602_i2c_print(unsigned index, int row, int col, const char *text)
{
    if (index >= cyb_lcd1602_i2c_count || row < 0 || row >= CYB_LCD_ROWS || col < 0) {
        return;
    }
    for (; col < CYB_LCD_COLUMNS && *text; col++, text++) {
        cyb_lcd1602_i2c_state[index].rows[row][col] = *text;
    }
}

void cyb_lcd1602_i2c_fixed(unsigned index, int row, int col, int width, long value,
                           int decimals)
{
    char field[CYB_LCD_COLUMNS + 1];
    unsigned long rest = value < 0 ? 0UL - (unsigned long)value : (unsigned long)value;
    int at = width, digits = 0, fits = 1;
    if (width < 1 || width > CYB_LCD_COLUMNS) {
        return;
    }
    memset(field, ' ', width);
    field[width] = '\0';
    do {
        if (decimals > 0 && digits == decimals) {
            fits = put(field, &at, '.');
        }
        fits = fits && put(field, &at, (char)('0' + rest % 10));
        rest /= 10;
        digits++;
    } while (fits && (rest > 0 || digits <= decimals));
    if (fits && value < 0) {
        fits = put(field, &at, '-');
    }
    if (!fits) {
        memset(field, '#', width);
    }
    cyb_lcd1602_i2c_print(index, row, col, field);
}

void cyb_lcd1602_i2c_show(unsigned index)
{
    CybLcd1602I2cState *s;
    if (index >= cyb_lcd1602_i2c_count) {
        return;
    }
    s = &cyb_lcd1602_i2c_state[index];
    for (int row = 0; row < CYB_LCD_ROWS; row++) {
        if (strcmp(s->rows[row], s->shown[row]) != 0) {
            memcpy(s->shown[row], s->rows[row], sizeof(s->shown[row]));
            device_row(index, row, s->shown[row]);
        }
    }
}

void cyb_lcd1602_i2c_flush(void)
{
    for (unsigned i = 0; i < cyb_lcd1602_i2c_count; i++) {
        cyb_lcd1602_i2c_show(i);
    }
}

void cyb_lcd1602_i2c_backlight(unsigned index, int on)
{
    (void)index;
    (void)on;
}
