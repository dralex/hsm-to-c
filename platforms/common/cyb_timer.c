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

#include <limits.h>

#include "cyb_clock.h"
#include "cyb_timer.h"
#include "sm.h"

/* a due time reached: the differences survive the wrap of the clock */
#define REACHED(due, now) ((unsigned long)((now) - (due)) <= ULONG_MAX / 2UL)

static int next(unsigned long now, unsigned long *delay)
{
    int any = 0;
    for (unsigned i = 0; i < cyb_timer_count; i++) {
        const CybTimerState *t = &cyb_timer_state[i];
        if (t->running && (!any || t->due - now < *delay)) {
            *delay = t->due - now;
            any = 1;
        }
    }
    return any;
}

static void fire(unsigned long now)
{
    for (unsigned i = 0; i < cyb_timer_count; i++) {
        CybTimerState *t = &cyb_timer_state[i];
        if (!t->running || !REACHED(t->due, now)) {
            continue;
        }
        /* before the dispatch: its actions may start the timer again */
        if (t->period) {
            t->due += t->period;
        } else {
            t->running = 0;
        }
        cyb_clock_dispatch(cyb_timer_config[i].ELAPSED);
    }
}

void cyb_timer_init(void)
{
    cyb_clock_attach(next, fire);
}

void cyb_timer_start(unsigned index, unsigned long ms)
{
    cyb_timer_state[index].due = hal_time() + ms;
    cyb_timer_state[index].period = 0;
    cyb_timer_state[index].running = 1;
}

void cyb_timer_every(unsigned index, unsigned long ms)
{
    cyb_timer_start(index, ms);
    cyb_timer_state[index].period = ms;
}

void cyb_timer_stop(unsigned index)
{
    cyb_timer_state[index].running = 0;
}

unsigned long cyb_timer_left(unsigned index)
{
    const CybTimerState *t = &cyb_timer_state[index];
    unsigned long now = hal_time();
    return t->running && !REACHED(t->due, now) ? t->due - now : 0;
}
