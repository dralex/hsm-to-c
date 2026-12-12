/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * The Linux console: the timer, the time events on a virtual or the wall clock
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

#include "cyb_config.h"

#ifdef __cplusplus
extern "C" {
#endif

/* The period of TIME_TICK, ms */
#ifndef CYB_TICK_MS
#define CYB_TICK_MS 100UL
#endif

void cyb_timer_init(void);
void cyb_timer_update(void);

/* The virtual clock: move it, dispatching the events due on the way */
void cyb_timer_advance(unsigned long ms);
/* Nonzero: the wall clock, moved by cyb_timer_update() */
void cyb_timer_realtime(int on);

/* The one-shot timer: TIMER_ELAPSED when it runs out */
void hal_timer_start(unsigned long ms);
void hal_timer_stop(void);
unsigned long hal_timer_left(void);
/* The milliseconds since the start */
unsigned long hal_time(void);

#ifdef __cplusplus
}
#endif

#endif
