/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * BBC micro:bit v1: the temperature of the chip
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

#include <stdint.h>

#include "cyb_board.h"
#include "cyb_nrf51.h"
#include "cyb_sensors.h"

#define QUARTERS 4L
#define EMULATOR_TEMPERATURE 20

#ifdef CYB_EMULATOR
static int temperature = EMULATOR_TEMPERATURE;

void cyb_sensors_simulate_temperature(int celsius)
{
    temperature = celsius;
}
#endif

int hal_temperature(void)
{
#ifdef CYB_EMULATOR
    return temperature;
#else
    static int last_temperature;
    NRF_TEMP->EVENTS_DATARDY = 0;
    NRF_TEMP->TASKS_START = 1;
    if (cyb_board_wait_event(&NRF_TEMP->EVENTS_DATARDY)) {
        long quarters = (long)(int32_t)NRF_TEMP->TEMP;
        last_temperature = (int)((quarters + (quarters >= 0 ? QUARTERS / 2 : -QUARTERS / 2)) /
                                 QUARTERS);
    }
    NRF_TEMP->TASKS_STOP = 1;
    return last_temperature;
#endif
}
