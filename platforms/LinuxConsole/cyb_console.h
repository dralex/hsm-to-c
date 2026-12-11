/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * The Linux console: the events from the standard input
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

#ifndef CYB_CONSOLE_H
#define CYB_CONSOLE_H

#ifdef __cplusplus
extern "C" {
#endif

/* --realtime: the wall clock and a non-blocking input */
void cyb_console_args(int argc, char **argv);
void cyb_console_init(void);
/* One line of the input: an event name, +N (ms of the virtual clock), @ input of
   the pins and the buttons, # comment */
void cyb_console_update(void);
/* 0 after the end of the input */
int cyb_console_running(void);

#ifdef __cplusplus
}
#endif

#endif
