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

#ifndef CYB_TONE_OUT_H
#define CYB_TONE_OUT_H

#include "cyb_pins.h"
#include "hsm.h"

#ifdef __cplusplus
extern "C" {
#endif

/* An instance: its parameters and the signals of its events (cyb_parts.c) */
typedef struct {
    int pin;
    CybSignal DONE;
} CybToneOutConfig;

extern const CybToneOutConfig cyb_tone_out_config[];
extern const char *const cyb_tone_out_ids[];
extern const unsigned cyb_tone_out_count;

/* A square wave of hz, 0: stop; DONE after ms, 0: until stopped */
void cyb_tone_out_play(unsigned index, unsigned long hz, unsigned long ms);
/* The tone of this pin alone */
void cyb_tone_out_stop(unsigned index);

#ifdef __cplusplus
}
#endif

#endif
