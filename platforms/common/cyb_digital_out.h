/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * The digital outputs: a port of the board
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

#ifndef CYB_DIGITAL_OUT_H
#define CYB_DIGITAL_OUT_H

#ifdef __cplusplus
extern "C" {
#endif

/* An instance (cyb_parts.c) */
typedef struct {
    int pin;
} CybDigitalOutConfig;

/* The run-time data of an instance */
typedef struct {
    int level;                  /* the level written last */
} CybDigitalOutState;

extern const CybDigitalOutConfig cyb_digital_out_config[];
extern CybDigitalOutState cyb_digital_out_state[];
extern const char *const cyb_digital_out_ids[];
extern const unsigned cyb_digital_out_count;

/* an output from the first call */
void cyb_digital_out_write(unsigned index, int value);
void cyb_digital_out_toggle(unsigned index);

#ifdef __cplusplus
}
#endif

#endif
