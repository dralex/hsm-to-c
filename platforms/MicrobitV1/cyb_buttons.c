/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * BBC micro:bit v1: the buttons A and B - down, up, clicks, long, A+B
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

#include "cyb_board.h"
#include "cyb_buttons.h"
#include "cyb_nrf51.h"
#include "cyb_timer.h"
#include "sm.h"

#define BUTTONS 2

typedef struct {
    unsigned long pin;
    CybSignal down_sig, up_sig, click_sig, long_sig;
    int raw;                    /* the level read */
    unsigned long raw_since;
    int down;                   /* the level that held */
    unsigned long down_since;
    int long_sent;
} Button;

static Button buttons[BUTTONS] = {
    {17UL, BUTTON_A_DOWN_SIG, BUTTON_A_UP_SIG, BUTTON_A_SIG, BUTTON_A_LONG_SIG, 0, 0, 0, 0, 0},
    {26UL, BUTTON_B_DOWN_SIG, BUTTON_B_UP_SIG, BUTTON_B_SIG, BUTTON_B_LONG_SIG, 0, 0, 0, 0, 0},
};
/* both buttons have been down together since they were last both up */
static int both;

#ifdef CYB_EMULATOR
static int simulated[BUTTONS];

void cyb_buttons_simulate(int button, int pressed)
{
    if (button >= 0 && button < BUTTONS) {
        simulated[button] = pressed != 0;
    }
}
#endif

static int pressed(const Button *b)
{
#ifdef CYB_EMULATOR
    return simulated[b - buttons];
#else
    return !((NRF_GPIO->IN >> b->pin) & 1UL);     /* pulled up, pressed low */
#endif
}

void cyb_buttons_init(void)
{
    unsigned long now = hal_time();
    for (int i = 0; i < BUTTONS; i++) {
        Button *b = &buttons[i];
        NRF_GPIO->PIN_CNF[b->pin] = 0;          /* input, the pull-up of the board */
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
        cyb_board_dispatch(b->down_sig);
        return;
    }
    cyb_board_dispatch(b->up_sig);
    if (both) {
        if (!other->down) {
            both = 0;
            cyb_board_dispatch(BUTTON_AB_SIG);
        }
    } else if (!b->long_sent) {
        cyb_board_dispatch(b->click_sig);
    }
}

void cyb_buttons_update(void)
{
    unsigned long now = hal_time();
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
            cyb_board_dispatch(b->long_sig);
        }
    }
}

int hal_button_pressed(int button)
{
    return button >= 0 && button < BUTTONS && buttons[button].down;
}
