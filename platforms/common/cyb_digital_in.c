/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * The digital inputs over the pins of a platform, a level counted when it has held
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
#include "cyb_digital_in.h"
#include "sm.h"

void cyb_digital_in_init(void)
{
    unsigned long now = hal_time();
    for (unsigned i = 0; i < cyb_digital_in_count; i++) {
        const CybDigitalInConfig *c = &cyb_digital_in_config[i];
        CybDigitalInState *s = &cyb_digital_in_state[i];
        hal_pin_pull(c->pin, c->pull);
        s->raw = s->level = hal_pin_read(c->pin);
        s->raw_since = now;
#ifdef CYB_SIMULATED
        s->known = 1;
#else
        s->known = 0;                           /* a pulled line takes its time to rise */
#endif
    }
}

static void dispatch(CybSignal sig)
{
    if (!the_sm_finished) {
        SIGNAL_DISPATCH(&the_sm, sig);
    }
}

void cyb_digital_in_scan(void)
{
    unsigned long now = hal_time();
    for (unsigned i = 0; i < cyb_digital_in_count; i++) {
        const CybDigitalInConfig *c = &cyb_digital_in_config[i];
        CybDigitalInState *s = &cyb_digital_in_state[i];
        int level = hal_pin_read(c->pin);
        if (level != s->raw) {
            s->raw = level;
            s->raw_since = now;
        } else if ((!s->known || level != s->level) && now - s->raw_since >= c->stableMs) {
            s->level = level;
            if (s->known) {
                dispatch(level ? c->RISE : c->FALL);
                dispatch(c->CHANGED);
            }
            s->known = 1;                       /* the level at the start raises nothing */
        }
    }
}

void cyb_digital_in_input(unsigned index, long value)
{
#ifdef CYB_SIMULATED
    if (index < cyb_digital_in_count) {
        (void)cyb_pins_simulate_level(cyb_digital_in_config[index].pin, value != 0);
    }
#else
    (void)index;
    (void)value;
#endif
}
