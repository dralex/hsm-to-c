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

#ifndef CYB_SENSORS_H
#define CYB_SENSORS_H

#ifdef __cplusplus
extern "C" {
#endif

/* The temperature of the chip, degrees Celsius */
int hal_temperature(void);

#ifdef CYB_EMULATOR
/* The emulator: the temperature read (the default 20) */
void cyb_sensors_simulate_temperature(int celsius);
#endif

#ifdef __cplusplus
}
#endif

#endif
