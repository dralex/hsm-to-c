/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * BBC micro:bit v1: the motion sensor - acceleration, gestures, compass
 * (v1.3: MMA8653 and MAG3110, v1.5: LSM303AGR)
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

#ifndef CYB_MOTION_H
#define CYB_MOTION_H

#include "cyb_config.h"

#ifdef __cplusplus
extern "C" {
#endif

/* The period of the samples, ms */
#ifndef CYB_MOTION_PERIOD_MS
#define CYB_MOTION_PERIOD_MS 20UL
#endif
/* The span of every axis of the magnetometer before the heading, nT */
#ifndef CYB_COMPASS_SPAN_NT
#define CYB_COMPASS_SPAN_NT 30000L
#endif

/* Finds the sensor on the internal I2C bus */
void cyb_motion_init(void);
/* The samples when due, the gestures */
void cyb_motion_update(void);

/* The acceleration, mg, the axes of MakeCode */
int hal_accel_x(void);
int hal_accel_y(void);
int hal_accel_z(void);
int hal_accel_strength(void);
/* Degrees, -180..180 */
int hal_pitch(void);
int hal_roll(void);
/* 0..359 degrees from the magnetic north; -1 until calibrated */
int hal_compass_heading(void);
int hal_compass_calibrated(void);
void hal_compass_reset(void);
/* "MMA8653+MAG3110", "LSM303AGR", "none" ("emulator" in the emulator) */
const char *hal_motion_chip(void);

#ifdef CYB_EMULATOR
/* The emulator: the next samples, mg and nT */
void cyb_motion_simulate_accel(long x, long y, long z);
void cyb_motion_simulate_mag(long x, long y, long z);
#endif

#ifdef __cplusplus
}
#endif

#endif
