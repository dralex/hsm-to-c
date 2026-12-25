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

#define _POSIX_C_SOURCE 200809L

#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifndef _WIN32
#include <sys/select.h>
#endif

#include "cyb_config.h"
#include "cyb_console.h"
#include "cyb_parts.h"
#include "cyb_pins.h"
#include "cyb_clock.h"
#include "cyb_trace.h"
#include "sm.h"

/* The wait for the input in the real time mode, ms */
#ifndef CYB_POLL_MS
#define CYB_POLL_MS 10L
#endif
#define LINE_SIZE 256
/* the id of an instance in an @ line */
#define NAME_CHARS 63
#define TEXT(x) #x
#define WIDTH(x) TEXT(x)

static int realtime;
static int session;
static int running = 1;

static const char *const errors[] = {"", "too deep", "no true branch"};

static void on_error(CybHsm *const me, int code)
{
    (void)(me);
    if (code > 0 && (size_t)code < sizeof(errors) / sizeof(errors[0])) {
        printf("ERROR %s\n", errors[code]);
    } else {
        printf("ERROR %d\n", code);
    }
}

void cyb_console_args(int argc, char **argv)
{
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--realtime") == 0) {
#ifdef _WIN32
            /* no wait for the standard input there: the virtual clock only */
            fprintf(stderr, "%s: no --realtime on Windows\n", argv[0]);
            exit(2);
#else
            realtime = 1;
#endif
        } else if (strcmp(argv[i], "--session") == 0) {
            session = 1;
        } else if (strcmp(argv[i], "--help") == 0) {
            printf("usage: %s [--realtime] [--session]\n"
                   "The input: an event name a line, +N to advance the clock by N ms, "
                   "@<id> 1, @<id> 0 to press and release the button <id>, "
                   "@PIN <pin> <level>, @TOUCH <pin> 1, @ANALOG <pin> <value> for the inputs, "
                   "? for the build line, # comment.\n", argv[0]);
            exit(0);
        } else {
            fprintf(stderr, "%s: unknown argument %s\n", argv[0], argv[i]);
            exit(2);
        }
    }
}

void cyb_console_init(void)
{
#ifdef _WIN32
    /* _IOLBF is a full buffer there: the editor would wait for the lines */
    setvbuf(stdout, NULL, _IONBF, 0);
#else
    setvbuf(stdout, NULL, _IOLBF, 0);
#endif
    CybHsm_on_error = &on_error;
    cyb_clock_realtime(realtime);
}

/* The @ line without @: 0 when unknown or malformed */
static int simulate(const char *text)
{
    char name[NAME_CHARS + 1];
    int pin, value, used = 0;
    if (sscanf(text, "ANALOG %d %d%n", &pin, &value, &used) == 2 && text[used] == '\0') {
        return cyb_pins_simulate_analog(pin, value);
    }
    if (sscanf(text, "PIN %d %d%n", &pin, &value, &used) == 2 && text[used] == '\0') {
        return cyb_pins_simulate_level(pin, value);
    }
    if (sscanf(text, "TOUCH %d %d%n", &pin, &value, &used) == 2 && text[used] == '\0') {
        return cyb_pins_simulate_touch(pin, value);
    }
    if (sscanf(text, "%" WIDTH(NAME_CHARS) "s %d%n", name, &value, &used) == 2 && text[used] == '\0') {
        return cyb_parts_input(name, value);
    }
    return 0;
}

static void handle(char *line)
{
    char *end = line + strlen(line);
    while (end > line && isspace((unsigned char)end[-1])) {
        *--end = '\0';
    }
    while (isspace((unsigned char)*line)) {
        line++;
    }
    if (*line == '\0' || *line == '#') {
        return;
    }
    if (!session) {
        printf("> %s\n", line);
    }
    if (*line == '+') {
        char *rest;
        unsigned long ms = strtoul(line + 1, &rest, 10);
        if (rest == line + 1 || *rest != '\0') {
            printf("bad time step: %s\n", line);
        } else if (realtime) {
            printf("time steps need the virtual clock\n");
        } else {
            cyb_clock_advance(ms);
        }
        return;
    }
    if (*line == '@') {
        if (!simulate(line + 1)) {
            printf("unknown input: %s\n", line);
        }
        return;
    }
    if (strcmp(line, "?") == 0) {
        /* on ? only: a scenario output stays the same from commit to commit */
        printf("# cyberiada %s\n", CYB_BUILD);
        return;
    }
    CybSignal sig = sm_signal_by_name(line);
    if (sig == CYB_EMPTY_SIG) {
        printf("unknown event: %s\n", line);
        return;
    }
    SIGNAL_DISPATCH(&the_sm, sig);
}

void cyb_console_update(void)
{
    char line[LINE_SIZE];
    if (!running) {
        return;
    }
    if (session) {
        printf("READY %lu\n", hal_time());
    }
#ifndef _WIN32
    if (realtime) {
        fd_set set;
        struct timeval wait = {0, CYB_POLL_MS * 1000L};
        FD_ZERO(&set);
        FD_SET(0, &set);
        if (select(1, &set, NULL, NULL, &wait) <= 0) {
            return;
        }
    }
#endif
    if (fgets(line, sizeof(line), stdin) == NULL) {
        running = 0;
        return;
    }
    handle(line);
}

int cyb_console_running(void)
{
    return running;
}

void cyb_trace_enter(const char *id, const char *name)
{
    printf("ENTER %s\n", session ? id : name);
}

void cyb_trace_exit(const char *id, const char *name)
{
    printf("EXIT %s\n", session ? id : name);
}

void cyb_trace_fire(const char *id)
{
    if (session) {
        printf("FIRE %s\n", id);
    }
}

void cyb_trace_event(const char *name)
{
    printf("EVENT %s\n", name);
}
