/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * BBC micro:bit v1: the trace on the serial port (TRACE=1, the emulator
 * build), else none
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

#ifndef CYB_TRACE_H
#define CYB_TRACE_H

#ifdef CYB_TRACE_SERIAL

#ifdef __cplusplus
extern "C" {
#endif

/* The lines of the Linux console (cyb_serial.c): the names, or the identifiers
   and the transitions taken in the session mode (CYB_SESSION) */
void cyb_trace_enter(const char *id, const char *name);
void cyb_trace_exit(const char *id, const char *name);
void cyb_trace_fire(const char *id);
void cyb_trace_event(const char *name);

#ifdef __cplusplus
}
#endif

#define CYB_TRACE_ENTER(id, name) cyb_trace_enter((id), (name))
#define CYB_TRACE_EXIT(id, name)  cyb_trace_exit((id), (name))
#ifdef CYB_SESSION
#define CYB_TRACE_FIRE(id)        cyb_trace_fire(id)
#else
#define CYB_TRACE_FIRE(id)        ((void)0)
#endif
#define CYB_TRACE_EVENT(name)     cyb_trace_event(name)

#else

#define CYB_TRACE_ENTER(id, name) ((void)0)
#define CYB_TRACE_EXIT(id, name)  ((void)0)
#define CYB_TRACE_FIRE(id)        ((void)0)
#define CYB_TRACE_EVENT(name)     ((void)0)

#endif

#endif
