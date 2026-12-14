/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * Arduino Uno: the LCD 1602 displays on I2C (PCF8574)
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

#ifndef CYB_LCD1602_I2C_H
#define CYB_LCD1602_I2C_H

#ifdef __cplusplus
extern "C" {
#endif

#define CYB_LCD_ROWS 2
#define CYB_LCD_COLUMNS 16

/* An instance (cyb_parts.c) */
typedef struct {
    int address;
} CybLcd1602I2cConfig;

/* The run-time data of an instance: what the program wrote, what the display shows */
typedef struct {
    char rows[CYB_LCD_ROWS][CYB_LCD_COLUMNS + 1];
    char shown[CYB_LCD_ROWS][CYB_LCD_COLUMNS + 1];
} CybLcd1602I2cState;

extern const CybLcd1602I2cConfig cyb_lcd1602_i2c_config[];
extern CybLcd1602I2cState cyb_lcd1602_i2c_state[];
extern const char *const cyb_lcd1602_i2c_ids[];
extern const unsigned cyb_lcd1602_i2c_count;

void cyb_lcd1602_i2c_init(void);
/* the loop action: shows the changed rows */
void cyb_lcd1602_i2c_flush(void);
/* shows the changed rows of a display now */
void cyb_lcd1602_i2c_show(unsigned index);
void cyb_lcd1602_i2c_clear(unsigned index);
void cyb_lcd1602_i2c_print(unsigned index, int row, int col, const char *text);
/* value / 10^decimals right-aligned in a field of width, # when it does not fit */
void cyb_lcd1602_i2c_fixed(unsigned index, int row, int col, int width, long value,
                           int decimals);
void cyb_lcd1602_i2c_backlight(unsigned index, int on);

#ifdef __cplusplus
}
#endif

#endif
