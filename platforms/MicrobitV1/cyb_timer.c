/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * BBC micro:bit v1: the timer, the time events on the 1 ms tick of TIMER0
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

#include <stddef.h>

#include "cyb_board.h"
#include "cyb_nrf51.h"
#include "cyb_timer.h"
#include "cyb_trace.h"
#include "sm.h"

/* TIMER0 counts microseconds: 16 MHz / 2^4 */
#define TIMER_PRESCALER 4UL
#define TIMER_US_PER_MS 1000UL

/* The periodic events in the order they are dispatched when due together */
static const unsigned long periods[] = {CYB_TICK_MS, 1000UL, 60000UL, 3600000UL};
static const CybSignal ticks[] = {TIME_TICK_SIG, TIME_TICK_1S_SIG, TIME_TICK_1M_SIG,
                                  TIME_TICK_1H_SIG};
#define TICK_COUNT (sizeof(periods) / sizeof(periods[0]))

/* The milliseconds of TIMER0 */
static volatile unsigned long tick_ms;
/* The time of the events dispatched; the differences survive the wrap */
static unsigned long due[TICK_COUNT];
static unsigned long now;
static unsigned long timer_due;
static int timer_running;
#ifdef CYB_VIRTUAL_CLOCK
/* every loop action sees each millisecond: a release is not taken after the
   state it was made in */
static unsigned long pending;
static int moved;
#endif

void TIMER0_IRQHandler(void)
{
    if (NRF_TIMER0->EVENTS_COMPARE[0]) {
        NRF_TIMER0->EVENTS_COMPARE[0] = 0;
        tick_ms++;
    }
}

static unsigned long current(void)
{
#ifdef CYB_VIRTUAL_CLOCK
    return now;
#else
    return tick_ms;
#endif
}

static void dispatch(CybSignal sig)
{
    if (the_sm_finished) {
        return;
    }
    if (sm_signal_used(sig)) {
        CYB_TRACE_EVENT(sm_signal_name(sig));
    }
    SIGNAL_DISPATCH(&the_sm, sig);
}

/* The time to the next due event; every due time is not before now */
static unsigned long next_delay(void)
{
    unsigned long delay = due[0] - now;
    for (size_t i = 1; i < TICK_COUNT; i++) {
        if (due[i] - now < delay) {
            delay = due[i] - now;
        }
    }
    if (timer_running && timer_due - now < delay) {
        delay = timer_due - now;
    }
    return delay;
}

static void fire(void)
{
    for (size_t i = 0; i < TICK_COUNT; i++) {
        if (due[i] == now) {
            due[i] += periods[i];
            dispatch(ticks[i]);
        }
    }
    if (timer_running && timer_due == now) {
        timer_running = 0;
        dispatch(TIMER_ELAPSED_SIG);
    }
}

static void advance_to(unsigned long target)
{
    unsigned long delay;
    while ((delay = next_delay()) <= target - now) {
        now += delay;
        fire();
    }
    now = target;
}

void cyb_timer_init(void)
{
    now = 0;
    tick_ms = 0;
#ifdef CYB_VIRTUAL_CLOCK
    pending = 0;
    moved = 0;
#endif
    for (size_t i = 0; i < TICK_COUNT; i++) {
        due[i] = periods[i];
    }
    timer_running = 0;
    /* the tick also wakes the loop in the emulator build */
    NRF_TIMER0->TASKS_STOP = 1;
    NRF_TIMER0->TASKS_CLEAR = 1;
    NRF_TIMER0->MODE = TIMER_MODE_Timer;
    NRF_TIMER0->BITMODE = TIMER_BITMODE_32Bit;
    NRF_TIMER0->PRESCALER = TIMER_PRESCALER;
    NRF_TIMER0->CC[0] = TIMER_US_PER_MS;
    NRF_TIMER0->SHORTS = TIMER_SHORTS_COMPARE0_CLEAR;
    NRF_TIMER0->INTENSET = TIMER_INTEN_COMPARE(0);
    NVIC_SetPriority(TIMER0_IRQn, CYB_PRIORITY_TICK);
    NVIC_ClearPendingIRQ(TIMER0_IRQn);
    NVIC_EnableIRQ(TIMER0_IRQn);
    NRF_TIMER0->TASKS_START = 1;
}

void cyb_timer_update(void)
{
#ifdef CYB_VIRTUAL_CLOCK
    moved = pending > 0;
    if (moved) {
        pending--;
        advance_to(now + 1UL);
    }
#else
    advance_to(tick_ms);
#endif
}

#ifdef CYB_VIRTUAL_CLOCK
void cyb_timer_advance(unsigned long ms)
{
    pending += ms;
}

int cyb_timer_stepping(void)
{
    return pending > 0 || moved;
}
#endif

void hal_timer_start(unsigned long ms)
{
    /* the clock is never behind the time of the loop */
    timer_due = current() + ms;
    timer_running = 1;
}

void hal_timer_stop(void)
{
    timer_running = 0;
}

unsigned long hal_timer_left(void)
{
    unsigned long elapsed = current() - now;
    if (!timer_running || timer_due - now <= elapsed) {
        return 0;
    }
    return timer_due - now - elapsed;
}

unsigned long hal_time(void)
{
    return current();
}
