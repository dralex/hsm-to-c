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

#include "cyb_board.h"
#include "cyb_nrf51.h"
#include "cyb_pins.h"
#include "cyb_serial.h"
#include "cyb_clock.h"
#include "sm.h"

#define PINS 21
#define NO_PIN 0xFFU
#define NO_AIN (-1)
#define PADS 3
#define CHANNELS 3
#define TONE_CHANNEL 0
#define PERIOD_COMPARE 3
#define ANALOG_MAX 1023L
#define ANALOG_STEPS 1024UL
#define SERVO_MIN_US 500UL
#define SERVO_RANGE_US 2000UL
#define SERVO_DEGREES 180L
#define US_PER_S 1000000UL
#define TIMER_PRESCALER 4UL     /* 1 MHz */
#define TOUCH_STABLE_MS 20UL

typedef enum { FREE, INPUT, OUTPUT, PWM, TONE, TOUCH } Use;

/* The edge connector: the GPIO and the analog input of a pin */
static const uint8_t gpio[PINS] = {3, 2, 1, 4, 5, 17, 12, 11, 18, 10, 6, 26, 20, 23, 22, 21, 16,
                                   NO_PIN, NO_PIN, 0, 30};
static const int8_t ain[PINS] = {4, 3, 2, 5, 6, NO_AIN, NO_AIN, NO_AIN, NO_AIN, NO_AIN, 7,
                                 NO_AIN, NO_AIN, NO_AIN, NO_AIN, NO_AIN, NO_AIN, NO_AIN, NO_AIN,
                                 NO_AIN, NO_AIN};

static Use use[PINS];
static uint8_t pulls[PINS];
static int reference = CYB_REF_DEFAULT;

/* The PWM channels: the pin and the time it is high in a period */
static struct {
    int pin;
    unsigned long high_us;
} channels[CHANNELS];

static struct {
    int pin;
    unsigned long hz;
    unsigned long ms;
    unsigned long start;
    CybSignal done;             /* raised when ms has passed */
} tone = {-1, 0, 0, 0, CYB_EMPTY_SIG};

static const CybSignal pad_down[PADS] = {PIN0_DOWN_SIG, PIN1_DOWN_SIG, PIN2_DOWN_SIG};
static const CybSignal pad_up[PADS] = {PIN0_UP_SIG, PIN1_UP_SIG, PIN2_UP_SIG};
static struct {
    int raw;
    unsigned long raw_since;
    int touched;
} pads[PADS];

#ifdef CYB_EMULATOR
static int levels[PINS];
static int analog[PINS];
static int touches[PADS];

void cyb_pins_simulate_level(int pin, int level)
{
    if (pin >= 0 && pin < PINS) {
        levels[pin] = level != 0;
    }
}

void cyb_pins_simulate_touch(int pad, int touched)
{
    if (pad >= 0 && pad < PADS) {
        touches[pad] = touched != 0;
    }
}

void cyb_pins_simulate_analog(int pin, int value)
{
    if (pin >= 0 && pin < PINS) {
        analog[pin] = value;
    }
}

static void report(const char *what, int pin, long value)
{
    hal_print(what);
    hal_print(" ");
    hal_print_int(pin);
    hal_print(" ");
    hal_print_int(value);
    hal_println("");
}
#endif

static int valid(int pin)
{
    return pin >= 0 && pin < PINS && gpio[pin] != NO_PIN;
}

static void level(int pin, int high)
{
    if (high) {
        NRF_GPIO->OUTSET = 1UL << gpio[pin];
    } else {
        NRF_GPIO->OUTCLR = 1UL << gpio[pin];
    }
}

static void output(int pin)
{
    NRF_GPIO->PIN_CNF[gpio[pin]] = GPIO_PIN_CNF_DIR_Output | GPIO_PIN_CNF_INPUT_Disconnect;
}

static uint32_t pull_bits(int pin)
{
    return pulls[pin] == CYB_PULL_UP ? GPIO_PIN_CNF_PULL_Pullup :
           pulls[pin] == CYB_PULL_DOWN ? GPIO_PIN_CNF_PULL_Pulldown : 0UL;
}

static void task_pin(unsigned channel, int pin, uint32_t compare)
{
    NRF_GPIOTE->CONFIG[channel] = GPIOTE_CONFIG_MODE_Task |
                                  ((uint32_t)gpio[pin] << GPIOTE_CONFIG_PSEL_Pos) |
                                  GPIOTE_CONFIG_POLARITY_Toggle | GPIOTE_CONFIG_OUTINIT_High;
    NRF_PPI->CH[2 * channel].EEP = (uint32_t)&NRF_TIMER1->EVENTS_COMPARE[compare];
    NRF_PPI->CH[2 * channel].TEP = (uint32_t)&NRF_GPIOTE->TASKS_OUT[channel];
    NRF_PPI->CHENSET = 1UL << (2 * channel);
}

/* TIMER1 drives the tone or else the PWM channels; set up anew on a change */
static void restart(void)
{
    int running = 0;
    NRF_TIMER1->TASKS_STOP = 1;
    NRF_TIMER1->TASKS_CLEAR = 1;
    NRF_PPI->CHENCLR = (1UL << (2 * CHANNELS)) - 1UL;
    for (unsigned k = 0; k < CHANNELS; k++) {
        NRF_GPIOTE->CONFIG[k] = 0;
    }
    NRF_TIMER1->MODE = TIMER_MODE_Timer;
    NRF_TIMER1->BITMODE = TIMER_BITMODE_32Bit;
    NRF_TIMER1->PRESCALER = TIMER_PRESCALER;
    if (tone.pin >= 0) {
        /* a toggle every half period */
        NRF_TIMER1->CC[TONE_CHANNEL] = US_PER_S / 2UL / tone.hz;
        NRF_TIMER1->SHORTS = TIMER_SHORTS_COMPARE0_CLEAR;
        task_pin(TONE_CHANNEL, tone.pin, TONE_CHANNEL);
        running = 1;
    } else {
        NRF_TIMER1->CC[PERIOD_COMPARE] = CYB_PWM_PERIOD_US;
        NRF_TIMER1->SHORTS = TIMER_SHORTS_COMPARE3_CLEAR;
        for (unsigned k = 0; k < CHANNELS; k++) {
            int pin = channels[k].pin;
            if (pin < 0) {
                continue;
            }
            if (channels[k].high_us == 0 || channels[k].high_us >= CYB_PWM_PERIOD_US) {
                level(pin, channels[k].high_us != 0);
                continue;
            }
            /* high from the period start, low at the compare of the channel */
            NRF_TIMER1->CC[k] = channels[k].high_us;
            task_pin(k, pin, k);
            NRF_PPI->CH[2 * k + 1].EEP = (uint32_t)&NRF_TIMER1->EVENTS_COMPARE[PERIOD_COMPARE];
            NRF_PPI->CH[2 * k + 1].TEP = (uint32_t)&NRF_GPIOTE->TASKS_OUT[k];
            NRF_PPI->CHENSET = 1UL << (2 * k + 1);
            running = 1;
        }
    }
    if (running) {
        NRF_TIMER1->TASKS_START = 1;
    }
}

/* The pin leaves its PWM channel or its tone */
static void release(int pin)
{
    int changed = 0;
    for (unsigned k = 0; k < CHANNELS; k++) {
        if (channels[k].pin == pin) {
            channels[k].pin = -1;
            changed = 1;
        }
    }
    if (tone.pin == pin) {
        tone.pin = -1;
        changed = 1;
    }
    if (changed) {
        restart();
    }
}

void cyb_pins_init(void)
{
    for (unsigned k = 0; k < CHANNELS; k++) {
        channels[k].pin = -1;
    }
    tone.pin = -1;
    for (int i = 0; i < PADS; i++) {
        pads[i].raw = pads[i].touched = 0;
        pads[i].raw_since = hal_time();
    }
}

void hal_pin_write(int pin, int value)
{
    if (!valid(pin)) {
        return;
    }
    release(pin);
    use[pin] = OUTPUT;
    level(pin, value != 0);
    output(pin);
#ifdef CYB_EMULATOR
    report("PIN", pin, value != 0);
#endif
}

int hal_pin_read(int pin)
{
    if (!valid(pin)) {
        return 0;
    }
    if (use[pin] != INPUT) {
        release(pin);
        use[pin] = INPUT;
        NRF_GPIO->PIN_CNF[gpio[pin]] = pull_bits(pin);
    }
#ifdef CYB_EMULATOR
    return levels[pin];
#else
    return (int)((NRF_GPIO->IN >> gpio[pin]) & 1UL);
#endif
}

void hal_pin_pull(int pin, int pull)
{
    if (!valid(pin)) {
        return;
    }
    pulls[pin] = (uint8_t)pull;
    if (use[pin] == INPUT) {
        NRF_GPIO->PIN_CNF[gpio[pin]] = pull_bits(pin);
    }
}

int hal_pin_analog_read(int pin)
{
    if (!valid(pin) || ain[pin] == NO_AIN) {
        return -1;
    }
    release(pin);
    use[pin] = INPUT;
#ifdef CYB_EMULATOR
    return analog[pin];
#else
    int value = -1;
    /* a third of the input to a third of the supply, or the input to the band gap */
    uint32_t scale = reference == CYB_REF_INTERNAL ?
                     ADC_CONFIG_INPSEL_AnalogInputNoPrescaling | ADC_CONFIG_REFSEL_VBG :
                     ADC_CONFIG_INPSEL_AnalogInputOneThirdPrescaling |
                     ADC_CONFIG_REFSEL_SupplyOneThirdPrescaling;
    NRF_ADC->CONFIG = ADC_CONFIG_RES_10bit | scale |
                      (1UL << (ADC_CONFIG_PSEL_Pos + (uint32_t)ain[pin]));
    NRF_ADC->ENABLE = ADC_ENABLE_Enabled;
    NRF_ADC->EVENTS_END = 0;
    NRF_ADC->TASKS_START = 1;
    if (cyb_board_wait_event(&NRF_ADC->EVENTS_END)) {
        value = (int)NRF_ADC->RESULT;
    }
    NRF_ADC->ENABLE = 0;
    return value;
#endif
}

void hal_analog_reference(int ref)
{
    reference = ref == CYB_REF_INTERNAL ? CYB_REF_INTERNAL : CYB_REF_DEFAULT;
#ifdef CYB_EMULATOR
    hal_print("REF ");
    hal_println(reference == CYB_REF_INTERNAL ? "INTERNAL" : "DEFAULT");
#endif
}

/* The channel of the pin, else a free one; -1 when none */
static int channel(int pin)
{
    int free = -1;
    for (int k = 0; k < CHANNELS; k++) {
        if (channels[k].pin == pin) {
            return k;
        }
        if (channels[k].pin < 0 && free < 0) {
            free = k;
        }
    }
    return free;
}

static int pulse(int pin, unsigned long high_us)
{
    if (!valid(pin)) {
        return -1;
    }
    int k = channel(pin);
    if (k < 0) {
        return -1;
    }
    if (tone.pin == pin) {
        tone.pin = -1;
    }
    channels[k].pin = pin;
    channels[k].high_us = high_us;
    use[pin] = PWM;
    output(pin);
    restart();
    return 0;
}

int hal_pin_analog_write(int pin, int value)
{
    long v = value < 0 ? 0 : value > ANALOG_MAX ? ANALOG_MAX : value;
    unsigned long high = v == ANALOG_MAX ? CYB_PWM_PERIOD_US :
                         (unsigned long)v * CYB_PWM_PERIOD_US / ANALOG_STEPS;
    int result = pulse(pin, high);
#ifdef CYB_EMULATOR
    if (result == 0) {
        report("PWM", pin, v);
    }
#endif
    return result;
}

int hal_pin_servo(int pin, int degrees)
{
    long d = degrees < 0 ? 0 : degrees > SERVO_DEGREES ? SERVO_DEGREES : degrees;
    int result = pulse(pin, SERVO_MIN_US + (unsigned long)d * SERVO_RANGE_US / SERVO_DEGREES);
#ifdef CYB_EMULATOR
    if (result == 0) {
        report("SERVO", pin, d);
    }
#endif
    return result;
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
    for (unsigned k = 0; k < CHANNELS; k++) {
        if (channels[k].pin == pin) {
            channels[k].pin = -1;
        }
    }
    tone.pin = pin;
    tone.hz = hz;
    tone.ms = ms;
    tone.start = hal_time();
    tone.done = done;
    use[pin] = TONE;
    level(pin, 0);
    output(pin);
    restart();
#ifdef CYB_EMULATOR
    hal_print("TONE ");
    hal_print_int(pin);
    hal_print(" ");
    hal_print_int((long)hz);
    hal_print(" ");
    hal_print_int((long)ms);
    hal_println("");
#endif
}

void hal_pin_tone(int pin, unsigned long hz, unsigned long ms)
{
    cyb_pins_tone(pin, hz, ms, TONE_DONE_SIG);
}

int cyb_pins_sounding(int pin)
{
    return tone.pin >= 0 && tone.pin == pin;
}

static void end_tone(void)
{
#ifdef CYB_EMULATOR
    hal_print("TONE ");
    hal_print_int(tone.pin);
    hal_println(" off");
#endif
    level(tone.pin, 0);
    tone.pin = -1;
    restart();
}

void hal_pin_tone_stop(void)
{
    if (tone.pin >= 0) {
        end_tone();
    }
}

static int touched(int pad)
{
#ifdef CYB_EMULATOR
    return touches[pad];
#else
    return !((NRF_GPIO->IN >> gpio[pad]) & 1UL);    /* pulled up by the board */
#endif
}

/* The pad an input with no pull but the one of the board */
static void listen(int pad)
{
    use[pad] = TOUCH;
    NRF_GPIO->PIN_CNF[gpio[pad]] = 0;
}

int hal_pin_touched(int pin)
{
    if (pin < 0 || pin >= PADS) {
        return 0;
    }
    if (use[pin] != TOUCH) {
        release(pin);
        listen(pin);
    }
    return touched(pin);
}

void cyb_pins_update(void)
{
    unsigned long now = hal_time();
    if (tone.pin >= 0 && tone.ms > 0 && now - tone.start >= tone.ms) {
        end_tone();
        cyb_board_dispatch(tone.done);
    }
    for (int pad = 0; pad < PADS; pad++) {
        if (!sm_signal_used(pad_down[pad]) && !sm_signal_used(pad_up[pad])) {
            continue;
        }
        if (use[pad] == FREE) {
            listen(pad);
        }
        if (use[pad] != TOUCH) {
            continue;
        }
        int level = touched(pad);
        if (level != pads[pad].raw) {
            pads[pad].raw = level;
            pads[pad].raw_since = now;
        } else if (level != pads[pad].touched && now - pads[pad].raw_since >= TOUCH_STABLE_MS) {
            pads[pad].touched = level;
            cyb_board_dispatch(level ? pad_down[pad] : pad_up[pad]);
        }
    }
}
