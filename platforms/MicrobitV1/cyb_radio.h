/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * BBC micro:bit v1: the radio - the packets of MakeCode and the DAL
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

#ifndef CYB_RADIO_H
#define CYB_RADIO_H

#include "cyb_config.h"

#ifdef __cplusplus
extern "C" {
#endif

/* The kinds of the packet received */
#define CYB_RADIO_NUMBER 0
#define CYB_RADIO_VALUE 1
#define CYB_RADIO_STRING 2

/* The group (0..255) and the power (0..7) at the start */
#ifndef CYB_RADIO_GROUP
#define CYB_RADIO_GROUP 0
#endif
#ifndef CYB_RADIO_POWER
#define CYB_RADIO_POWER 6
#endif

/* The packets waiting for the loop */
#ifndef CYB_RADIO_QUEUE
#define CYB_RADIO_QUEUE 4U
#endif

/* Starts the receiver when the diagram uses RADIO_RECEIVED */
void cyb_radio_init(void);
/* RADIO_RECEIVED for a queued packet, one a pass */
void cyb_radio_update(void);

/* The group, 0..255 */
void hal_radio_group(int group);
/* 0..7: -30, -20, -16, -12, -8, -4, 0, +4 dBm */
void hal_radio_power(int level);
/* Stops the receiver; any call starts it again */
void hal_radio_off(void);
void hal_radio_send_number(long value);
/* Cut to 19 bytes, whole characters */
void hal_radio_send_string(const char *s);
/* The name cut to 8 bytes */
void hal_radio_send_value(const char *name, long value);

/* The packet of the last RADIO_RECEIVED */
int hal_radio_type(void);
long hal_radio_number(void);
const char *hal_radio_string(void);
const char *hal_radio_name(void);
int hal_radio_rssi(void);
long hal_radio_sender(void);
long hal_radio_time(void);

#ifdef CYB_EMULATOR
/* The emulator: "<group> <hex>", a packet received (after the header of the
   DAL); 0 when malformed */
int cyb_radio_simulate(const char *line);
#endif

#ifdef __cplusplus
}
#endif

#endif
