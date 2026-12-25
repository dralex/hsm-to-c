/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * The pads touched together with GND: DOWN and UP of an instance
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

#ifndef CYB_TOUCH_IN_H
#define CYB_TOUCH_IN_H

#include "cyb_pins.h"
#include "hsm.h"

#ifdef __cplusplus
extern "C" {
#endif

/* An instance: its parameters and the signals of its events (cyb_parts.c) */
typedef struct {
    int pin;
    unsigned long stableMs;
    CybSignal DOWN, UP;
} CybTouchInConfig;

/* The run-time data of an instance */
typedef struct {
    int raw;                    /* the state read */
    unsigned long raw_since;
    int touched;                /* the state that held */
} CybTouchInState;

extern const CybTouchInConfig cyb_touch_in_config[];
extern CybTouchInState cyb_touch_in_state[];
extern const char *const cyb_touch_in_ids[];
extern const unsigned cyb_touch_in_count;

void cyb_touch_in_init(void);
void cyb_touch_in_scan(void);
/* a console: the state of the line @<id> <value> */
void cyb_touch_in_input(unsigned index, long value);
int cyb_touch_in_touched(unsigned index);

#ifdef __cplusplus
}
#endif

#endif
