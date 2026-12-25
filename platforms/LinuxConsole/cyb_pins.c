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

#include <stdio.h>

#include "cyb_clock.h"
#include "cyb_pins.h"
#include "sm.h"

#define ANALOG_MAX 1023
#define SERVO_DEGREES 180

static int levels[CYB_PINS];
static int values[CYB_PINS];
static int touches[CYB_PINS];
static struct {
    int pin;
    unsigned long ms;
    unsigned long start;
    CybSignal done;
} tone = {-1, 0, 0, CYB_EMPTY_SIG};

static int valid(int pin)
{
    return pin >= 0 && pin < CYB_PINS;
}

void hal_pin_write(int pin, int value)
{
    if (valid(pin)) {
        printf("PIN %d %d\n", pin, value != 0);
    }
}

int hal_pin_read(int pin)
{
    return valid(pin) ? levels[pin] : 0;
}

void hal_pin_pull(int pin, int pull)
{
    (void)pin;
    (void)pull;
}

int hal_pin_analog_read(int pin)
{
    return valid(pin) ? values[pin] : -1;
}

int hal_pin_analog_write(int pin, int value)
{
    if (!valid(pin)) {
        return -1;
    }
    printf("PWM %d %d\n", pin, value);
    return 0;
}

void hal_analog_reference(int ref)
{
    printf("REF %s\n", ref == CYB_REF_INTERNAL ? "INTERNAL" : "DEFAULT");
}

int hal_pin_servo(int pin, int degrees)
{
    if (!valid(pin)) {
        return -1;
    }
    printf("SERVO %d %d\n", pin, degrees < 0 ? 0 : degrees > SERVO_DEGREES ? SERVO_DEGREES : degrees);
    return 0;
}

void cyb_pins_tone(int pin, unsigned long hz, unsigned long ms, CybSignal done)
{
    if (!valid(pin)) {
        return;
    }
    if (hz == 0) {
        hal_pin_tone_stop();
        return;
    }
    tone.pin = pin;
    tone.ms = ms;
    tone.start = hal_time();
    tone.done = done;
    printf("TONE %d %lu %lu\n", pin, hz, ms);
}

int cyb_pins_sounding(int pin)
{
    return tone.pin >= 0 && tone.pin == pin;
}

void hal_pin_tone_stop(void)
{
    if (tone.pin >= 0) {
        printf("TONE %d off\n", tone.pin);
        tone.pin = -1;
    }
}

int hal_pin_touched(int pin)
{
    return valid(pin) ? touches[pin] : 0;
}

void cyb_pins_update(void)
{
    if (tone.pin >= 0 && tone.ms > 0 && hal_time() - tone.start >= tone.ms) {
        hal_pin_tone_stop();
        if (!the_sm_finished) {
            SIGNAL_DISPATCH(&the_sm, tone.done);
        }
    }
}

void cyb_pins_report(const char *what, const char *id, long value)
{
    printf("%s %s %ld\n", what, id, value);
}

int cyb_pins_simulate_level(int pin, int level)
{
    if (!valid(pin)) {
        return 0;
    }
    levels[pin] = level != 0;
    return 1;
}

int cyb_pins_simulate_analog(int pin, int value)
{
    if (!valid(pin) || value < 0 || value > ANALOG_MAX) {
        return 0;
    }
    values[pin] = value;
    return 1;
}

int cyb_pins_simulate_touch(int pin, int touched)
{
    if (!valid(pin)) {
        return 0;
    }
    touches[pin] = touched != 0;
    return 1;
}
