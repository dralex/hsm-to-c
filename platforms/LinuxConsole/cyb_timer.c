/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * The Linux console: the timer, the time events on a virtual or the wall clock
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

#define _POSIX_C_SOURCE 200809L

#include <stddef.h>
#include <time.h>

#include "cyb_timer.h"
#include "cyb_trace.h"
#include "sm.h"

/* The periodic events in the order they are dispatched when due together */
static const unsigned long periods[] = {CYB_TICK_MS, 1000UL, 60000UL, 3600000UL};
static const CybSignal ticks[] = {TIME_TICK_SIG, TIME_TICK_1S_SIG, TIME_TICK_1M_SIG,
                                  TIME_TICK_1H_SIG};
#define TICK_COUNT (sizeof(periods) / sizeof(periods[0]))

static unsigned long due[TICK_COUNT];
static unsigned long now;
static unsigned long timer_due;
static int timer_running;
static int realtime;
static struct timespec start;

static unsigned long wall(void)
{
    struct timespec ts;
    long long ms;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    ms = (long long)(ts.tv_sec - start.tv_sec) * 1000LL
        + (long long)(ts.tv_nsec - start.tv_nsec) / 1000000LL;
    return (unsigned long)ms;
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

static unsigned long next_due(void)
{
    unsigned long next = due[0];
    for (size_t i = 1; i < TICK_COUNT; i++) {
        if (due[i] < next) {
            next = due[i];
        }
    }
    if (timer_running && timer_due < next) {
        next = timer_due;
    }
    return next;
}

static void fire(void)
{
    for (size_t i = 0; i < TICK_COUNT; i++) {
        if (due[i] <= now) {
            due[i] += periods[i];
            dispatch(ticks[i]);
        }
    }
    if (timer_running && timer_due <= now) {
        timer_running = 0;
        dispatch(TIMER_ELAPSED_SIG);
    }
}

static void advance_to(unsigned long target)
{
    unsigned long next;
    while ((next = next_due()) <= target) {
        now = next;
        fire();
    }
    now = target;
}

void cyb_timer_init(void)
{
    clock_gettime(CLOCK_MONOTONIC, &start);
    now = 0;
    for (size_t i = 0; i < TICK_COUNT; i++) {
        due[i] = periods[i];
    }
    timer_running = 0;
}

void cyb_timer_update(void)
{
    if (realtime) {
        advance_to(wall());
    }
}

void cyb_timer_advance(unsigned long ms)
{
    advance_to(now + ms);
}

void cyb_timer_realtime(int on)
{
    realtime = on;
}

void hal_timer_start(unsigned long ms)
{
    timer_due = now + ms;
    timer_running = 1;
}

void hal_timer_stop(void)
{
    timer_running = 0;
}

unsigned long hal_timer_left(void)
{
    return timer_running ? timer_due - now : 0;
}

unsigned long hal_time(void)
{
    return now;
}
