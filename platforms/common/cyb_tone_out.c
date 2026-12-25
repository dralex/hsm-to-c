/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * The tone of a pin: DONE of an instance when it has played its time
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

#include "cyb_tone_out.h"

void cyb_tone_out_play(unsigned index, unsigned long hz, unsigned long ms)
{
    const CybToneOutConfig *c = &cyb_tone_out_config[index];
    if (hz == 0) {
        cyb_tone_out_stop(index);
        return;
    }
    cyb_pins_tone(c->pin, hz, ms, c->DONE);
}

void cyb_tone_out_stop(unsigned index)
{
    if (cyb_pins_sounding(cyb_tone_out_config[index].pin)) {
        hal_pin_tone_stop();
    }
}
