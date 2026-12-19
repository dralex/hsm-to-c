/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * BBC micro:bit v1: the clock, the time events on the 1 ms tick of TIMER0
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

#ifndef CYB_CLOCK_H
#define CYB_CLOCK_H

#include "cyb_config.h"
#include "hsm.h"

#ifdef __cplusplus
extern "C" {
#endif

/* The period of TIME_TICK, ms */
#ifndef CYB_TICK_MS
#define CYB_TICK_MS 100UL
#endif

void cyb_clock_init(void);
void cyb_clock_update(void);

#ifdef CYB_VIRTUAL_CLOCK
/* The virtual clock of the emulator build: N ms more to run, a millisecond a
   pass of the loop as on the board, dispatching the events due on the way */
void cyb_clock_advance(unsigned long ms);
/* 1 while the virtual clock runs a step: it has time to run or moved in this
   pass (the loop actions after the clock see the millisecond first) */
int cyb_clock_stepping(void);
#endif

/* The timer parts (cyb_timer.h): next() gives the delay from now to the first
   one due, 0 returned for none; fire() dispatches those due by now, after the ticks */
void cyb_clock_attach(int (*next)(unsigned long now, unsigned long *delay),
                      void (*fire)(unsigned long now));
/* A time event: traced where the platform traces, not after the end of the machine */
void cyb_clock_dispatch(CybSignal sig);
/* The milliseconds since the start */
unsigned long hal_time(void);

#ifdef __cplusplus
}
#endif

#endif
