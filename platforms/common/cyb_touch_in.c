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

#include "cyb_clock.h"
#include "cyb_touch_in.h"
#include "sm.h"

void cyb_touch_in_init(void)
{
    unsigned long now = hal_time();
    for (unsigned i = 0; i < cyb_touch_in_count; i++) {
        (void)hal_pin_touched(cyb_touch_in_config[i].pin);  /* the pad an input */
        cyb_touch_in_state[i].raw_since = now;
    }
}

void cyb_touch_in_scan(void)
{
    unsigned long now = hal_time();
    for (unsigned i = 0; i < cyb_touch_in_count; i++) {
        const CybTouchInConfig *c = &cyb_touch_in_config[i];
        CybTouchInState *s = &cyb_touch_in_state[i];
        int touched = hal_pin_touched(c->pin);
        if (touched != s->raw) {
            s->raw = touched;
            s->raw_since = now;
        } else if (touched != s->touched && now - s->raw_since >= c->stableMs) {
            s->touched = touched;
            if (!the_sm_finished) {
                SIGNAL_DISPATCH(&the_sm, touched ? c->DOWN : c->UP);
            }
        }
    }
}

void cyb_touch_in_input(unsigned index, long value)
{
#ifdef CYB_SIMULATED
    if (index < cyb_touch_in_count) {
        (void)cyb_pins_simulate_touch(cyb_touch_in_config[index].pin, value != 0);
    }
#else
    (void)index;
    (void)value;
#endif
}

int cyb_touch_in_touched(unsigned index)
{
    return cyb_touch_in_state[index].touched;
}
