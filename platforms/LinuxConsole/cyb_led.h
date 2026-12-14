/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * the Linux console: the driver of the LEDs, an instance a part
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

#ifndef CYB_LED_H
#define CYB_LED_H

#ifdef __cplusplus
extern "C" {
#endif

/* An instance (cyb_parts.c) */
typedef struct {
    int pin;
    int activeLow;
} CybLedConfig;

/* The run-time data of an instance */
typedef struct {
    int on;
} CybLedState;

extern const CybLedConfig cyb_led_config[];
extern CybLedState cyb_led_state[];
extern const char *const cyb_led_ids[];
extern const unsigned cyb_led_count;

void cyb_led_init(void);
void cyb_led_set(unsigned index, int on);
void cyb_led_toggle(unsigned index);

#ifdef __cplusplus
}
#endif

#endif
