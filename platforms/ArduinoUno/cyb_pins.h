/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * Arduino Uno: the pins - digital, analog, PWM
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

#ifndef CYB_PINS_H
#define CYB_PINS_H

#ifdef __cplusplus
extern "C" {
#endif

#define CYB_PULL_NONE 0
#define CYB_PULL_UP 1
#define CYB_PULL_DOWN 2

#define CYB_REF_DEFAULT 0
#define CYB_REF_INTERNAL 1

/* The pins are the numbers of the core: D0-D13 0-13, A0-A5 14-19 */
void hal_pin_write(int pin, int value);
int hal_pin_read(int pin);
/* CYB_PULL_DOWN is none: the chip has no pull-down */
void hal_pin_pull(int pin, int pull);
/* 0..1023 of the reference on A0-A5 (0-5 or 14-19); -1 on the others */
int hal_pin_analog_read(int pin);
/* PWM 0..1023 on 3, 5, 6, 9, 10, 11; -1 on the others */
int hal_pin_analog_write(int pin, int value);
/* CYB_REF_DEFAULT: the supply; CYB_REF_INTERNAL: 1.1 V; set by the next read */
void hal_analog_reference(int ref);

#ifdef __cplusplus
}
#endif

#endif
