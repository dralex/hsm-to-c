/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * The push buttons over the pins of a platform, a level counted when it has held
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

#include "cyb_button.h"
#include "cyb_pins.h"
#include "cyb_clock.h"
#include "sm.h"

static int level(unsigned i)
{
#ifdef CYB_SIMULATED
    return cyb_button_state[i].input;
#else
    const CybButtonConfig *c = &cyb_button_config[i];
    return hal_pin_read(c->pin) == (c->activeHigh != 0);
#endif
}

void cyb_button_init(void)
{
    unsigned long now = hal_time();
    for (unsigned i = 0; i < cyb_button_count; i++) {
        CybButtonState *s = &cyb_button_state[i];
        const CybButtonConfig *c = &cyb_button_config[i];
        /* the buttons A and B of the micro:bit have the pull-ups of the board too */
        hal_pin_pull(c->pin, c->activeHigh ? CYB_PULL_DOWN : CYB_PULL_UP);
        (void)hal_pin_read(c->pin);
        s->raw = s->down = 0;                   /* held at the start: down in stableMs */
        s->raw_since = s->down_since = now;
        s->long_sent = 0;
    }
}

static void dispatch(CybSignal sig)
{
    if (!the_sm_finished) {
        SIGNAL_DISPATCH(&the_sm, sig);
    }
}

void cyb_button_scan(void)
{
    unsigned long now = hal_time();
    for (unsigned i = 0; i < cyb_button_count; i++) {
        const CybButtonConfig *c = &cyb_button_config[i];
        CybButtonState *s = &cyb_button_state[i];
        int pressed = level(i);
        if (pressed != s->raw) {
            s->raw = pressed;
            s->raw_since = now;
        } else if (pressed != s->down && now - s->raw_since >= c->stableMs) {
            s->down = pressed;
            if (pressed) {
                s->down_since = now;
                s->long_sent = 0;
                dispatch(c->DOWN);
            } else {
                dispatch(c->UP);
                if (!s->long_sent) {
                    dispatch(c->CLICK);
                }
            }
        }
        if (s->down && !s->long_sent && now - s->down_since >= c->longMs) {
            s->long_sent = 1;
            dispatch(c->LONG);
        }
    }
}

int cyb_button_pressed(unsigned index)
{
    return index < cyb_button_count && cyb_button_state[index].down;
}

void cyb_button_input(unsigned index, long value)
{
    if (index < cyb_button_count) {
        cyb_button_state[index].input = value != 0;
    }
}
