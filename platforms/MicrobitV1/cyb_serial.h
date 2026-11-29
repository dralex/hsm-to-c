/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * BBC micro:bit v1: the USB serial port - the prints, the events by name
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

#ifndef CYB_SERIAL_H
#define CYB_SERIAL_H

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

void cyb_serial_init(void);
/* One line of the input: an event name, # comment; in the emulator build
   also +N (ms of the virtual clock) and EOT (the end) */
void cyb_serial_update(void);
/* 0 after EOT in the emulator build */
int cyb_serial_running(void);
/* 1 when a whole line waits */
int cyb_serial_pending(void);
void cyb_serial_write(const char *data, size_t length);
/* Prints with the interrupts off, the port set up anew */
void cyb_serial_fault(const char *text);

void hal_print(const char *s);
void hal_print_int(long v);
void hal_println(const char *s);

#ifdef __cplusplus
}
#endif

#endif
