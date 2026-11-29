/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * The Linux console: the trace of the machine on the standard output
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

#ifdef __cplusplus
extern "C" {
#endif

/* The trace of the console (cyb_console.c): the names, or the identifiers
   and the transitions taken with --session */
void cyb_trace_enter(const char *id, const char *name);
void cyb_trace_exit(const char *id, const char *name);
void cyb_trace_fire(const char *id);
void cyb_trace_event(const char *name);

#ifdef __cplusplus
}
#endif

#define CYB_TRACE_ENTER(id, name) cyb_trace_enter((id), (name))
#define CYB_TRACE_EXIT(id, name)  cyb_trace_exit((id), (name))
#define CYB_TRACE_FIRE(id)        cyb_trace_fire(id)
#define CYB_TRACE_EVENT(name)     cyb_trace_event(name)

#endif
