/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * Arduino Uno: the push buttons - down, up, clicks, long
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

#include "cyb_button.h"
#include "cyb_clock.h"
#include "sm.h"

/* pulled up and pressed low, or pulled down outside and pressed high */
static int level(unsigned i)
{
    const CybButtonConfig *c = &cyb_button_config[i];
    return (digitalRead(c->pin) == HIGH) == (c->activeHigh != 0);
}

void cyb_button_init(void)
{
    unsigned long now = hal_time();
    for (unsigned i = 0; i < cyb_button_count; i++) {
        CybButtonState *s = &cyb_button_state[i];
        const CybButtonConfig *c = &cyb_button_config[i];
        pinMode(c->pin, c->activeHigh ? INPUT : INPUT_PULLUP);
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
