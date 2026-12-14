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

#include <Arduino.h>
#include <string.h>

#include "cyb_serial.h"
#include "sm.h"

/* A longer line is cut */
#define LINE_SIZE 64

static char line[LINE_SIZE];
static size_t line_length;

/* The build line, from the flash: a recording knows the program it reads */
static void print_build(void)
{
    Serial.print(F("# cyberiada " CYB_BUILD "\n"));
}

void cyb_serial_init(void)
{
    Serial.begin(CYB_SERIAL_BAUD);
    line_length = 0;
    print_build();
}

static void handle(char *text)
{
    char *end = text + strlen(text);
    while (end > text && (end[-1] == ' ' || end[-1] == '\t')) {
        *--end = '\0';
    }
    while (*text == ' ' || *text == '\t') {
        text++;
    }
    if (*text == '\0' || *text == '#') {
        return;
    }
    if (strcmp(text, "?") == 0) {
        print_build();
        return;
    }
    CybSignal sig = sm_signal_by_name(text);
    if (sig == CYB_EMPTY_SIG) {
        hal_print("unknown event: ");
        hal_println(text);
        return;
    }
    if (!the_sm_finished) {
        SIGNAL_DISPATCH(&the_sm, sig);
    }
}

void cyb_serial_update(void)
{
    while (Serial.available() > 0) {
        int c = Serial.read();
        if (c != '\r' && c != '\n') {
            if (line_length < LINE_SIZE - 1) {
                line[line_length++] = (char)c;
            }
            continue;
        }
        line[line_length] = '\0';
        line_length = 0;
        handle(line);
        return;          /* a line a pass, as the console */
    }
}

void hal_print(const char *s)
{
    Serial.print(s);
}

void hal_print_int(long v)
{
    Serial.print(v);
}

void hal_println(const char *s)
{
    Serial.print(s);
    Serial.print('\n');  /* not println(): one line end on every platform */
}
