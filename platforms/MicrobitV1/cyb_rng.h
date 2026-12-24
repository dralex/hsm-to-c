/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * BBC micro:bit v1: random numbers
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

#ifndef CYB_RNG_H
#define CYB_RNG_H

#ifdef __cplusplus
extern "C" {
#endif

/* Seeds the random numbers from the random generator of the chip */
void cyb_rng_init(void);

/* A uniform number of min..max */
long hal_random(long min, long max);

#ifdef CYB_EMULATOR
/* The emulator: the seed (the default 1) */
void cyb_rng_simulate_seed(unsigned long seed);
#endif

#ifdef __cplusplus
}
#endif

#endif
