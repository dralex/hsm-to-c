/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * The Linux console: the pins of the @ lines, the outputs printed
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

#include "hsm.h"

#ifdef __cplusplus
extern "C" {
#endif

/* the parts are simulated, the devices tell their own lines */
#define CYB_SIMULATED
#define CYB_CONSOLE

#define CYB_PULL_NONE 0
#define CYB_PULL_UP 1
#define CYB_PULL_DOWN 2

#define CYB_REF_DEFAULT 0
#define CYB_REF_INTERNAL 1

/* The pins of both boards, any of them analog */
#define CYB_PINS 32

/* PIN <pin> <level> */
void hal_pin_write(int pin, int value);
/* the level of @PIN, 0 at the start */
int hal_pin_read(int pin);
void hal_pin_pull(int pin, int pull);
/* the value of @ANALOG, 0 at the start; -1 outside 0..CYB_PINS - 1 */
int hal_pin_analog_read(int pin);
/* PWM <pin> <value>; -1 outside 0..CYB_PINS - 1 */
int hal_pin_analog_write(int pin, int value);
/* REF DEFAULT, REF INTERNAL */
void hal_analog_reference(int ref);

/* SERVO <pin> <degrees>, 0..180; -1 outside 0..CYB_PINS - 1 */
int hal_pin_servo(int pin, int degrees);
/* TONE <pin> <hz> <ms>, then TONE <pin> off; one tone at a time, ms 0: until stopped */
void cyb_pins_tone(int pin, unsigned long hz, unsigned long ms, CybSignal done);
/* 1 while the tone of the pin plays */
int cyb_pins_sounding(int pin);
void hal_pin_tone_stop(void);
/* the level of @TOUCH, 0 at the start */
int hal_pin_touched(int pin);
/* The end of a tone */
void cyb_pins_update(void);

/* <what> <id> <value>: a line of a device */
void cyb_pins_report(const char *what, const char *id, long value);

/* The input: 0 for a pin or a value out of range */
int cyb_pins_simulate_level(int pin, int level);
int cyb_pins_simulate_analog(int pin, int value);
int cyb_pins_simulate_touch(int pin, int touched);

#ifdef __cplusplus
}
#endif

#endif
