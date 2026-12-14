/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * micro:bit: the LEDs on the edge pins, lit high or low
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

#include "cyb_led.h"
#include "cyb_pins.h"

static void show(unsigned index)
{
    const CybLedConfig *c = &cyb_led_config[index];
    hal_pin_write(c->pin, (cyb_led_state[index].on != 0) != (c->activeLow != 0));
}

void cyb_led_init(void)
{
    for (unsigned i = 0; i < cyb_led_count; i++) {
        cyb_led_state[i].on = 0;
        show(i);
    }
}

void cyb_led_set(unsigned index, int on)
{
    if (index < cyb_led_count) {
        cyb_led_state[index].on = on != 0;
        show(index);
    }
}

void cyb_led_toggle(unsigned index)
{
    if (index < cyb_led_count) {
        cyb_led_set(index, !cyb_led_state[index].on);
    }
}
