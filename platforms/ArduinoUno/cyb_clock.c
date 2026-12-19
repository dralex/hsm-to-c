/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * Arduino Uno: the clock, the time events on millis()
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

#include <Arduino.h>
#include <stddef.h>

#include "cyb_clock.h"
#include "sm.h"

/* The periodic events in the order they are dispatched when due together */
static const unsigned long periods[] = {CYB_TICK_MS, 1000UL, 60000UL, 3600000UL};
static const CybSignal ticks[] = {TIME_TICK_SIG, TIME_TICK_1S_SIG, TIME_TICK_1M_SIG,
                                  TIME_TICK_1H_SIG};
#define TICK_COUNT (sizeof(periods) / sizeof(periods[0]))

/* The starts of the current periods; the differences survive the wrap of millis() */
static unsigned long starts[TICK_COUNT];
/* the timer parts, when the program has them */
static int (*timers_next)(unsigned long now, unsigned long *delay);
static void (*timers_fire)(unsigned long now);

void cyb_clock_dispatch(CybSignal sig)
{
    if (!the_sm_finished) {
        SIGNAL_DISPATCH(&the_sm, sig);
    }
}

void cyb_clock_init(void)
{
    unsigned long now = millis();
    for (size_t i = 0; i < TICK_COUNT; i++) {
        starts[i] = now;
    }
}

void cyb_clock_update(void)
{
    unsigned long now = millis();
    for (size_t i = 0; i < TICK_COUNT; i++) {
        if (now - starts[i] >= periods[i]) {
            starts[i] += periods[i];
            cyb_clock_dispatch(ticks[i]);
        }
    }
    if (timers_fire) {
        timers_fire(now);
    }
}

void cyb_clock_attach(int (*next)(unsigned long now, unsigned long *delay),
                      void (*fire)(unsigned long now))
{
    timers_next = next;
    timers_fire = fire;
}

unsigned long hal_time(void)
{
    return millis();
}
