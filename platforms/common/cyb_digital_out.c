/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * The digital outputs over the pins of a platform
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

#include "cyb_digital_out.h"
#include "cyb_pins.h"

void cyb_digital_out_write(unsigned index, int value)
{
    if (index < cyb_digital_out_count) {
        cyb_digital_out_state[index].level = value != 0;
        hal_pin_write(cyb_digital_out_config[index].pin, value != 0);
    }
}

void cyb_digital_out_toggle(unsigned index)
{
    if (index < cyb_digital_out_count) {
        cyb_digital_out_write(index, !cyb_digital_out_state[index].level);
    }
}
