/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * BBC micro:bit v1: the buttons A and B - down, up, clicks, long, A+B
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

#ifndef CYB_BUTTONS_H
#define CYB_BUTTONS_H

#include "cyb_config.h"

#ifdef __cplusplus
extern "C" {
#endif

#define CYB_BUTTON_A 0
#define CYB_BUTTON_B 1

/* A press held this long raises ..._LONG, ms */
#ifndef CYB_BUTTON_LONG_MS
#define CYB_BUTTON_LONG_MS 1500UL
#endif
/* A level counts when it has held this long, ms */
#ifndef CYB_BUTTON_STABLE_MS
#define CYB_BUTTON_STABLE_MS 20UL
#endif

void cyb_buttons_init(void);
void cyb_buttons_update(void);
/* 1 while the button is held */
int hal_button_pressed(int button);

#ifdef CYB_EMULATOR
/* The level of a button in the emulator: 1 pressed */
void cyb_buttons_simulate(int button, int pressed);
#endif

#ifdef __cplusplus
}
#endif

#endif
