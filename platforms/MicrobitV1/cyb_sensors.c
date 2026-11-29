/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * BBC micro:bit v1: the temperature of the chip, random numbers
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

#define SEED_BYTES 4U
#define BYTE_BITS 8U
#define QUARTERS 4L
#define EMULATOR_TEMPERATURE 20
#define EMULATOR_SEED 1UL

static uint32_t state;

#ifdef CYB_EMULATOR
static int temperature = EMULATOR_TEMPERATURE;

void cyb_sensors_simulate_temperature(int celsius)
{
    temperature = celsius;
}

void cyb_sensors_simulate_seed(unsigned long seed)
{
    state = (uint32_t)seed ? (uint32_t)seed : EMULATOR_SEED;
}
#endif

void cyb_sensors_init(void)
{
#ifdef CYB_EMULATOR
    state = EMULATOR_SEED;
#else
    NRF_RNG->CONFIG = RNG_CONFIG_DERCEN_Enabled;
    NRF_RNG->EVENTS_VALRDY = 0;
    NRF_RNG->TASKS_START = 1;
    state = 0;
    for (unsigned i = 0; i < SEED_BYTES; i++) {
        if (cyb_board_wait_event(&NRF_RNG->EVENTS_VALRDY)) {
            state = (state << BYTE_BITS) | (NRF_RNG->VALUE & 0xFFUL);
        }
    }
    NRF_RNG->TASKS_STOP = 1;
    if (state == 0) {
        state = 1;      /* xorshift never leaves 0 */
    }
#endif
}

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

static uint32_t next(void)
{
    state ^= state << 13;
    state ^= state >> 17;
    state ^= state << 5;
    return state;
}

long hal_random(long min, long max)
{
    if (max < min) {
        long swap = min;
        min = max;
        max = swap;
    }
    uint32_t range = (uint32_t)((unsigned long)max - (unsigned long)min) + 1U;
    if (range == 0) {
        return (long)((unsigned long)min + next());
    }
    /* the values beyond the last whole range are drawn again */
    uint32_t limit = UINT32_MAX - (UINT32_MAX % range + 1U) % range;
    uint32_t value;
    do {
        value = next();
    } while (value > limit);
    return (long)((unsigned long)min + value % range);
}
