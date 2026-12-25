/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * BBC micro:bit v1: the pins of the edge connector - digital, analog, PWM,
 * servo, tone, the touched pads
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

#include "cyb_config.h"

#ifdef __cplusplus
extern "C" {
#endif

#define CYB_PULL_NONE 0
#define CYB_PULL_UP 1
#define CYB_PULL_DOWN 2

#define CYB_REF_DEFAULT 0
#define CYB_REF_INTERNAL 1

/* The period of the PWM and the servos, us */
#ifndef CYB_PWM_PERIOD_US
#define CYB_PWM_PERIOD_US 20000UL
#endif

void cyb_pins_init(void);
/* The touched pads, the end of a tone */
void cyb_pins_update(void);

/* The pins are the numbers of the edge connector: 0-16, 19, 20 */
void hal_pin_write(int pin, int value);
int hal_pin_read(int pin);
void hal_pin_pull(int pin, int pull);
/* 0..1023 of the reference on P0-P4, P10; -1 on the others */
int hal_pin_analog_read(int pin);
/* CYB_REF_DEFAULT: the supply; CYB_REF_INTERNAL: 1.2 V; set by the next read */
void hal_analog_reference(int ref);
/* PWM 0..1023; 3 pins at most: -1 for a fourth */
int hal_pin_analog_write(int pin, int value);
/* A servo pulse of 0.5-2.5 ms for 0-180 degrees; -1 as above */
int hal_pin_servo(int pin, int degrees);
/* A square wave; TONE_DONE after ms (0: until stopped); the PWM pauses */
void hal_pin_tone(int pin, unsigned long hz, unsigned long ms);
void hal_pin_tone_stop(void);
/* The pad P0-P2 touched together with GND now, 0 or 1 */
int hal_pin_touched(int pin);
/* hal_pin_tone() raising done after ms: a part has its own event */
void cyb_pins_tone(int pin, unsigned long hz, unsigned long ms, CybSignal done);
/* 1 while the tone of the pin plays */
int cyb_pins_sounding(int pin);

#ifdef CYB_EMULATOR
/* the parts are simulated */
#define CYB_SIMULATED
/* The emulator: the level read on a pin, a touched pad, an analog value */
void cyb_pins_simulate_level(int pin, int level);
void cyb_pins_simulate_touch(int pad, int touched);
void cyb_pins_simulate_analog(int pin, int value);
#endif

#ifdef __cplusplus
}
#endif

#endif
