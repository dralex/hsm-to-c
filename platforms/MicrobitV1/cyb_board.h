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

#ifndef CYB_BOARD_H
#define CYB_BOARD_H

#include <stdint.h>

#include "hsm.h"

#ifdef __cplusplus
extern "C" {
#endif

/* The interrupt priorities (0 the most urgent, 3 the least) */
#define CYB_PRIORITY_TICK    1UL
#define CYB_PRIORITY_DISPLAY 1UL
#define CYB_PRIORITY_SERIAL  2UL
#define CYB_PRIORITY_RADIO   2UL

/* The limit of a busy wait on a peripheral, in polls: about 25 ms */
#define CYB_WAIT_LIMIT 100000UL

/* Starts the 16 MHz crystal; called by the reset */
void cyb_board_clock(void);
/* 0 when the loop ends: in the emulator build after the machine or the input */
int cyb_board_running(void);
/* Sleeps until an interrupt unless a serial line waits */
void cyb_board_wait(void);
/* Waits for the event register to be set, then clears it; 0 on the time limit */
int cyb_board_wait_event(volatile uint32_t *event);
/* The emulator build leaves QEMU with the status; the board stays */
void cyb_board_exit(int status) __attribute__((noreturn));
/* Dispatches the event of a HAL module unless the machine has finished */
void cyb_board_dispatch(CybSignal sig);
#ifdef CYB_EMULATOR
/* An input line of the emulator after '@': NAME VALUE...; 0 when unknown */
int cyb_board_simulate(const char *line);
#endif
/* Prints ERROR hard fault, shows the sad face and stops */
void cyb_board_fault(void) __attribute__((noreturn));

#ifdef __cplusplus
}
#endif

#endif
