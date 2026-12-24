/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * BBC micro:bit v1: the board - the clock, the loop wait, the faults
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

#include <stdlib.h>
#include <string.h>

#include "cyb_board.h"
#include "cyb_motion.h"
#include "cyb_nrf51.h"
#include "cyb_parts.h"
#include "cyb_pins.h"
#include "cyb_radio.h"
#include "cyb_rng.h"
#include "cyb_sensors.h"
#include "cyb_serial.h"
#include "cyb_clock.h"
#include "sm.h"

/* The semihosting exit reasons */
#define SEMIHOST_SYS_EXIT 0x18UL
#define SEMIHOST_EXIT_OK 0x20026UL
#define SEMIHOST_EXIT_ERROR 0x20023UL

/* The display module shows the sad face, when the program has it */
void cyb_display_fault(void) __attribute__((weak));

void cyb_board_clock(void)
{
    NRF_CLOCK->EVENTS_HFCLKSTARTED = 0;
    NRF_CLOCK->TASKS_HFCLKSTART = 1;
    (void)cyb_board_wait_event(&NRF_CLOCK->EVENTS_HFCLKSTARTED);
}

int cyb_board_running(void)
{
#ifdef CYB_EMULATOR
    return !the_sm_finished && cyb_serial_running();
#else
    return 1;
#endif
}

void cyb_board_wait(void)
{
    /* the tick wakes the loop every millisecond */
#ifdef CYB_VIRTUAL_CLOCK
    if (cyb_clock_stepping()) {
        return;
    }
#endif
    if (!cyb_serial_pending()) {
        __WFI();
    }
}

void cyb_board_dispatch(CybSignal sig)
{
    if (!the_sm_finished) {
        SIGNAL_DISPATCH(&the_sm, sig);
    }
}

#ifdef CYB_EMULATOR
#define NAME_SIZE 32U
#define ARGUMENTS 4
#define RADIO_PREFIX 6U

/* "buttonA 1": the button instance buttonA pressed; "PIN 1 0", "TOUCH 0 1", "ANALOG 2 512",
   "TEMP 25", "SEED 7", "ACCEL 0 0 -1024", "MAG 20000 0 40000", "RADIO 1 00..." */
int cyb_board_simulate(const char *line)
{
    char name[NAME_SIZE];
    long args[ARGUMENTS];
    size_t length = 0;
    int count = 0;
    if (strncmp(line, "RADIO ", RADIO_PREFIX) == 0) {
        return cyb_radio_simulate(line + RADIO_PREFIX);
    }
    while (*line && *line != ' ' && length < sizeof(name) - 1) {
        name[length++] = *line++;
    }
    name[length] = '\0';
    while (*line) {
        char *rest;
        while (*line == ' ') {
            line++;
        }
        if (*line == '\0') {
            break;
        }
        if (count == ARGUMENTS) {
            return 0;
        }
        args[count++] = strtol(line, &rest, 0);
        if (rest == line) {
            return 0;
        }
        line = rest;
    }
    if (count == 2 && strcmp(name, "PIN") == 0) {
        cyb_pins_simulate_level((int)args[0], (int)args[1]);
    } else if (count == 2 && strcmp(name, "TOUCH") == 0) {
        cyb_pins_simulate_touch((int)args[0], (int)args[1]);
    } else if (count == 2 && strcmp(name, "ANALOG") == 0) {
        cyb_pins_simulate_analog((int)args[0], (int)args[1]);
    } else if (count == 1 && strcmp(name, "TEMP") == 0) {
        cyb_sensors_simulate_temperature((int)args[0]);
    } else if (count == 1 && strcmp(name, "SEED") == 0) {
        cyb_rng_simulate_seed((unsigned long)args[0]);
    } else if (count == 3 && strcmp(name, "ACCEL") == 0) {
        cyb_motion_simulate_accel(args[0], args[1], args[2]);
    } else if (count == 3 && strcmp(name, "MAG") == 0) {
        cyb_motion_simulate_mag(args[0], args[1], args[2]);
    } else if (count == 1) {
        return cyb_parts_input(name, args[0]);
    } else {
        return 0;
    }
    return 1;
}
#endif

int cyb_board_wait_event(volatile uint32_t *event)
{
    for (unsigned long i = 0; i < CYB_WAIT_LIMIT; i++) {
        if (*event) {
            *event = 0;
            return 1;
        }
    }
    return 0;
}

void cyb_board_exit(int status)
{
#ifdef CYB_EMULATOR
    register uint32_t r0 __asm__("r0") = SEMIHOST_SYS_EXIT;
    register uint32_t r1 __asm__("r1") = status == 0 ? SEMIHOST_EXIT_OK : SEMIHOST_EXIT_ERROR;
    __asm__ volatile("bkpt 0xab" : : "r"(r0), "r"(r1) : "memory");
#else
    (void)status;
#endif
    for (;;) {
        __WFI();
    }
}

void cyb_board_fault(void)
{
    __disable_irq();
    cyb_serial_fault("ERROR hard fault\n");
#ifdef CYB_EMULATOR
    cyb_board_exit(1);
#else
    if (cyb_display_fault) {
        cyb_display_fault();
    }
    for (;;) {
    }
#endif
}
