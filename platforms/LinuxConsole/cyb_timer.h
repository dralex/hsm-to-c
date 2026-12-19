/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * The timer parts: ELAPSED once or every period, dispatched by the clock
 *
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

#ifndef CYB_TIMER_H
#define CYB_TIMER_H

#include "hsm.h"

#ifdef __cplusplus
extern "C" {
#endif

/* An instance: the signal of its event (cyb_parts.c) */
typedef struct {
    CybSignal ELAPSED;
} CybTimerConfig;

/* The run-time data of an instance, zeroed: stopped */
typedef struct {
    unsigned long due;
    unsigned long period;       /* 0: once */
    int running;
} CybTimerState;

extern const CybTimerConfig cyb_timer_config[];
extern CybTimerState cyb_timer_state[];
extern const unsigned cyb_timer_count;

void cyb_timer_init(void);
void cyb_timer_start(unsigned index, unsigned long ms);
void cyb_timer_every(unsigned index, unsigned long ms);
void cyb_timer_stop(unsigned index);
unsigned long cyb_timer_left(unsigned index);

#ifdef __cplusplus
}
#endif

#endif
