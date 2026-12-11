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

#include <Arduino.h>
#include <stddef.h>

#include "cyb_pins.h"

/* D0-D13, A0-A5 */
#define PINS 20
#define ANALOG_FIRST 14
#define ANALOG_PINS 6
#define ANALOG_MAX 1023
/* analogWrite() takes 0..255 */
#define PWM_SHIFT 2

static const int pwm_pins[] = {3, 5, 6, 9, 10, 11};
static unsigned char pulled_up[PINS];

static int valid(int pin)
{
    return pin >= 0 && pin < PINS;
}

void hal_pin_write(int pin, int value)
{
    if (valid(pin)) {
        pinMode(pin, OUTPUT);
        digitalWrite(pin, value ? HIGH : LOW);
    }
}

int hal_pin_read(int pin)
{
    if (!valid(pin)) {
        return 0;
    }
    pinMode(pin, pulled_up[pin] ? INPUT_PULLUP : INPUT);
    return digitalRead(pin) == HIGH;
}

void hal_pin_pull(int pin, int pull)
{
    if (valid(pin)) {
        pulled_up[pin] = pull == CYB_PULL_UP;
        pinMode(pin, pulled_up[pin] ? INPUT_PULLUP : INPUT);
    }
}

int hal_pin_analog_read(int pin)
{
    if (pin >= 0 && pin < ANALOG_PINS) {
        pin += ANALOG_FIRST;
    }
    if (pin < ANALOG_FIRST || pin >= ANALOG_FIRST + ANALOG_PINS) {
        return -1;
    }
    return analogRead(pin);
}

int hal_pin_analog_write(int pin, int value)
{
    for (size_t i = 0; i < sizeof(pwm_pins) / sizeof(pwm_pins[0]); i++) {
        if (pwm_pins[i] == pin) {
            if (value < 0) {
                value = 0;
            } else if (value > ANALOG_MAX) {
                value = ANALOG_MAX;
            }
            analogWrite(pin, value >> PWM_SHIFT);
            return 0;
        }
    }
    return -1;
}

void hal_analog_reference(int ref)
{
    analogReference(ref == CYB_REF_INTERNAL ? INTERNAL : DEFAULT);
}
