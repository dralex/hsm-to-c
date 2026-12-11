/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * Arduino Uno: the buttons A (D2) and B (D3) - down, up, clicks, long, A+B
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

#include "cyb_buttons.h"
#include "cyb_timer.h"
#include "sm.h"

#define BUTTONS 2

typedef struct {
    int pin;
    CybSignal down_sig, up_sig, click_sig, long_sig;
    int raw;                    /* the level read */
    unsigned long raw_since;
    int down;                   /* the level that held */
    unsigned long down_since;
    int long_sent;
} Button;

static Button buttons[BUTTONS] = {
    {CYB_BUTTON_A_PIN, BUTTON_A_DOWN_SIG, BUTTON_A_UP_SIG, BUTTON_A_SIG, BUTTON_A_LONG_SIG,
     0, 0, 0, 0, 0},
    {CYB_BUTTON_B_PIN, BUTTON_B_DOWN_SIG, BUTTON_B_UP_SIG, BUTTON_B_SIG, BUTTON_B_LONG_SIG,
     0, 0, 0, 0, 0},
};
/* both buttons have been down together since they were last both up */
static int both;
/* idle unless the diagram uses a button event: the pins stay free */
static int active;

static int used(void)
{
    for (int i = 0; i < BUTTONS; i++) {
        const Button *b = &buttons[i];
        if (sm_signal_used(b->down_sig) || sm_signal_used(b->up_sig) ||
            sm_signal_used(b->click_sig) || sm_signal_used(b->long_sig)) {
            return 1;
        }
    }
    return sm_signal_used(BUTTON_AB_SIG);
}

static int pressed(const Button *b)
{
    return digitalRead(b->pin) == LOW;          /* pulled up, pressed low */
}

static void dispatch(CybSignal sig)
{
    if (!the_sm_finished) {
        SIGNAL_DISPATCH(&the_sm, sig);
    }
}

void cyb_buttons_init(void)
{
    unsigned long now = hal_time();
    active = used();
    if (!active) {
        return;
    }
    for (int i = 0; i < BUTTONS; i++) {
        Button *b = &buttons[i];
        pinMode(b->pin, INPUT_PULLUP);
        b->raw = b->down = 0;                   /* held at the start: down in 20 ms */
        b->raw_since = b->down_since = now;
        b->long_sent = 0;
    }
    both = 0;
}

static void change(Button *b, Button *other, unsigned long now)
{
    b->down = b->raw;
    if (b->down) {
        b->down_since = now;
        b->long_sent = 0;
        if (other->down) {
            both = 1;
        }
        dispatch(b->down_sig);
        return;
    }
    dispatch(b->up_sig);
    if (both) {
        if (!other->down) {
            both = 0;
            dispatch(BUTTON_AB_SIG);
        }
    } else if (!b->long_sent) {
        dispatch(b->click_sig);
    }
}

void cyb_buttons_update(void)
{
    unsigned long now = hal_time();
    if (!active) {
        return;
    }
    for (int i = 0; i < BUTTONS; i++) {
        Button *b = &buttons[i];
        int level = pressed(b);
        if (level != b->raw) {
            b->raw = level;
            b->raw_since = now;
        } else if (level != b->down && now - b->raw_since >= CYB_BUTTON_STABLE_MS) {
            change(b, &buttons[BUTTONS - 1 - i], now);
        }
    }
    for (int i = 0; i < BUTTONS; i++) {
        Button *b = &buttons[i];
        if (b->down && !b->long_sent && !both && now - b->down_since >= CYB_BUTTON_LONG_MS) {
            b->long_sent = 1;
            dispatch(b->long_sig);
        }
    }
}

int hal_button_pressed(int button)
{
    return button >= 0 && button < BUTTONS && buttons[button].down;
}
