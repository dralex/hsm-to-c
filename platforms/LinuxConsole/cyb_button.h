/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * the Linux console: the driver of the push buttons, an instance a part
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

#ifndef CYB_BUTTON_H
#define CYB_BUTTON_H

#include "hsm.h"

#ifdef __cplusplus
extern "C" {
#endif

/* An instance: its parameters and the signals of its events (cyb_parts.c) */
typedef struct {
    int pin;
    unsigned long longMs;
    unsigned long stableMs;
    int activeHigh;
    CybSignal DOWN, UP, CLICK, LONG;
} CybButtonConfig;

/* The run-time data of an instance */
typedef struct {
    int input;                  /* the level of the @ lines of a console */
    int raw;                    /* the level read */
    unsigned long raw_since;
    int down;                   /* the level that held */
    unsigned long down_since;
    int long_sent;
} CybButtonState;

extern const CybButtonConfig cyb_button_config[];
extern CybButtonState cyb_button_state[];
extern const char *const cyb_button_ids[];
extern const unsigned cyb_button_count;

void cyb_button_init(void);
void cyb_button_scan(void);
int cyb_button_pressed(unsigned index);
/* a console: the level of the line @<id> <value> */
void cyb_button_input(unsigned index, long value);

#ifdef __cplusplus
}
#endif

#endif
