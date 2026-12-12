/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * Arduino Uno: the USB serial port - the prints, the events by name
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

#include "cyb_config.h"

#ifdef __cplusplus
extern "C" {
#endif

/* The speed of the port, baud */
#ifndef CYB_SERIAL_BAUD
#define CYB_SERIAL_BAUD 115200UL
#endif

void cyb_serial_init(void);
/* One line of the input: an event name, # comment */
void cyb_serial_update(void);

void hal_print(const char *s);
void hal_print_int(long v);
void hal_println(const char *s);

#ifdef __cplusplus
}
#endif

#endif
