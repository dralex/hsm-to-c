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

#include "cyb_board.h"
#include "cyb_buttons.h"
#include "cyb_nrf51.h"
#include "cyb_serial.h"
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
/* "A 1": the button A pressed; "B 0": B released */
int cyb_board_simulate(const char *line)
{
    char *rest;
    if ((line[0] == 'A' || line[0] == 'B') && line[1] == ' ') {
        long value = strtol(line + 2, &rest, 10);
        if (rest != line + 2 && *rest == '\0') {
            cyb_buttons_simulate(line[0] == 'A' ? CYB_BUTTON_A : CYB_BUTTON_B, (int)value);
            return 1;
        }
    }
    return 0;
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
