/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * The digital inputs: a port of the board, its level and its changes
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

#ifndef CYB_DIGITAL_IN_H
#define CYB_DIGITAL_IN_H

#include "cyb_pins.h"
#include "hsm.h"

#ifdef __cplusplus
extern "C" {
#endif

/* An instance: its parameters and the signals of its events (cyb_parts.c) */
typedef struct {
    int pin;
    int pull;
    unsigned long stableMs;
    CybSignal RISE, FALL, CHANGED;
} CybDigitalInConfig;

/* The run-time data of an instance */
typedef struct {
    int raw;                    /* the level read */
    unsigned long raw_since;
    int level;                  /* the level that held */
    int known;                  /* a level has held since the start */
} CybDigitalInState;

extern const CybDigitalInConfig cyb_digital_in_config[];
extern CybDigitalInState cyb_digital_in_state[];
extern const char *const cyb_digital_in_ids[];
extern const unsigned cyb_digital_in_count;

void cyb_digital_in_init(void);
void cyb_digital_in_scan(void);
/* a console: the level of the line @<id> <value> */
void cyb_digital_in_input(unsigned index, long value);

#ifdef __cplusplus
}
#endif

#endif
