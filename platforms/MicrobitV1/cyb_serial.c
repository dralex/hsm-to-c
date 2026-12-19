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

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "cyb_board.h"
#include "cyb_config.h"
#include "cyb_nrf51.h"
#include "cyb_serial.h"
#include "cyb_clock.h"
#include "cyb_trace.h"
#include "sm.h"

/* UART0 to the interface chip */
#define PIN_TX 24UL
#define PIN_RX 25UL
#define END_OF_INPUT '\x04'

/* The receive ring; near its end the interrupt stops taking the bytes */
#define RING_SIZE 128U
#define RING_RESERVE 8U
#define LINE_SIZE 64U
#define NUMBER_SIZE 12U

static volatile unsigned char ring[RING_SIZE];
static volatile unsigned ring_head;     /* written by the interrupt */
static volatile unsigned ring_tail;     /* read by the loop */
static volatile unsigned ring_lines;    /* the line ends in the ring */
static volatile int ring_paused;

static char line[LINE_SIZE];
static size_t line_length;
static int running = 1;
#ifdef CYB_SESSION
static int ready_due = 1;      /* READY not printed since the last line */
#endif

static const char *const errors[] = {"", "too deep", "no true branch"};

static unsigned ring_used(void)
{
    return (ring_head - ring_tail) % RING_SIZE;
}

static int line_end(unsigned char c)
{
    return c == '\n' || c == '\r' || c == END_OF_INPUT;
}

void UART0_IRQHandler(void)
{
    if (NRF_UART0->EVENTS_ERROR) {
        NRF_UART0->EVENTS_ERROR = 0;
        NRF_UART0->ERRORSRC = NRF_UART0->ERRORSRC;
    }
    while (NRF_UART0->EVENTS_RXDRDY) {
        if (ring_used() >= RING_SIZE - RING_RESERVE) {
            /* the byte waits in the UART: the sender of the emulator waits too */
            NRF_UART0->INTENCLR = UART_INTEN_RXDRDY;
            ring_paused = 1;
            return;
        }
        NRF_UART0->EVENTS_RXDRDY = 0;
        unsigned char c = (unsigned char)NRF_UART0->RXD;
        ring[ring_head % RING_SIZE] = c;
        ring_head = (ring_head + 1) % RING_SIZE;
        if (line_end(c)) {
            ring_lines++;
        }
    }
}

static void put(char c)
{
    NRF_UART0->EVENTS_TXDRDY = 0;
    NRF_UART0->TXD = (unsigned char)c;
    (void)cyb_board_wait_event(&NRF_UART0->EVENTS_TXDRDY);
}

void cyb_serial_write(const char *data, size_t length)
{
    for (size_t i = 0; i < length; i++) {
        put(data[i]);
    }
}

static void write_text(const char *s)
{
    cyb_serial_write(s, strlen(s));
}

static void print_build(void)
{
    write_text("# cyberiada " CYB_BUILD "\n");
}

static void on_error(CybHsm *const me, int code)
{
    (void)me;
    write_text("ERROR ");
    if (code > 0 && (size_t)code < sizeof(errors) / sizeof(errors[0])) {
        write_text(errors[code]);
    } else {
        hal_print_int(code);
    }
    write_text("\n");
}

static void setup(void)
{
    NRF_GPIO->OUTSET = 1UL << PIN_TX;
    NRF_GPIO->PIN_CNF[PIN_TX] = GPIO_PIN_CNF_DIR_Output | GPIO_PIN_CNF_INPUT_Disconnect;
    NRF_GPIO->PIN_CNF[PIN_RX] = 0;
    NRF_UART0->PSELTXD = PIN_TX;
    NRF_UART0->PSELRXD = PIN_RX;
    NRF_UART0->BAUDRATE = UART_BAUDRATE_115200;
    NRF_UART0->CONFIG = 0;
    NRF_UART0->ENABLE = UART_ENABLE_Enabled;
    NRF_UART0->TASKS_STARTTX = 1;
}

void cyb_serial_init(void)
{
    setup();
    /* printf and the trace go out in their order */
    setvbuf(stdout, NULL, _IONBF, 0);
    CybHsm_on_error = &on_error;
    NRF_UART0->EVENTS_RXDRDY = 0;
    NRF_UART0->EVENTS_ERROR = 0;
    NRF_UART0->INTENSET = UART_INTEN_RXDRDY | UART_INTEN_ERROR;
    NVIC_SetPriority(UART0_IRQn, CYB_PRIORITY_SERIAL);
    NVIC_ClearPendingIRQ(UART0_IRQn);
    NVIC_EnableIRQ(UART0_IRQn);
    NRF_UART0->TASKS_STARTRX = 1;
#ifndef CYB_EMULATOR
    /* the emulator prints it on ? only: a scenario output stays the same */
    print_build();
#endif
}

void cyb_serial_fault(const char *text)
{
    if (NRF_UART0->ENABLE != UART_ENABLE_Enabled) {
        setup();
    }
    write_text(text);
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
#ifdef CYB_EMULATOR
#ifndef CYB_SESSION
    write_text("> ");
    write_text(text);
    write_text("\n");
#endif
    if (*text == '+') {
        char *rest;
        unsigned long ms = strtoul(text + 1, &rest, 10);
        if (rest == text + 1 || *rest != '\0') {
            write_text("bad time step: ");
            write_text(text);
            write_text("\n");
        } else {
            cyb_clock_advance(ms);
        }
        return;
    }
    if (*text == '@') {
        if (!cyb_board_simulate(text + 1)) {
            write_text("unknown input: ");
            write_text(text);
            write_text("\n");
        }
        return;
    }
#endif
    if (strcmp(text, "?") == 0) {
        print_build();
        return;
    }
    CybSignal sig = sm_signal_by_name(text);
    if (sig == CYB_EMPTY_SIG) {
        write_text("unknown event: ");
        write_text(text);
        write_text("\n");
        return;
    }
    SIGNAL_DISPATCH(&the_sm, sig);
}

void cyb_serial_update(void)
{
#ifdef CYB_VIRTUAL_CLOCK
    if (cyb_clock_stepping()) {
        return;          /* the next line after the time step */
    }
#endif
#ifdef CYB_SESSION
    /* before the next line, as the console: the step of the last one is done */
    if (ready_due) {
        ready_due = 0;
        write_text("READY ");
        hal_print_int((long)hal_time());
        write_text("\n");
    }
#endif
    while (ring_used() > 0) {
        unsigned char c = ring[ring_tail % RING_SIZE];
        ring_tail = (ring_tail + 1) % RING_SIZE;
        if (ring_paused && ring_used() < RING_SIZE - RING_RESERVE) {
            ring_paused = 0;
            NRF_UART0->INTENSET = UART_INTEN_RXDRDY;
        }
        if (!line_end(c)) {
            if (line_length < LINE_SIZE - 1) {
                line[line_length++] = (char)c;
            }
            continue;
        }
        __disable_irq();
        ring_lines--;
        __enable_irq();
        line[line_length] = '\0';
        line_length = 0;
#ifdef CYB_EMULATOR
        if (c == END_OF_INPUT) {
            running = 0;
            return;
        }
#endif
        handle(line);
#ifdef CYB_SESSION
        ready_due = 1;
#endif
        return;          /* a line a pass, as the console */
    }
}

int cyb_serial_running(void)
{
    return running;
}

int cyb_serial_pending(void)
{
    return ring_lines > 0;
}

void hal_print(const char *s)
{
    write_text(s);
}

void hal_print_int(long v)
{
    char digits[NUMBER_SIZE];
    size_t i = sizeof(digits);
    unsigned long magnitude = v < 0 ? 0UL - (unsigned long)v : (unsigned long)v;
    digits[--i] = '\0';
    do {
        digits[--i] = (char)('0' + magnitude % 10UL);
        magnitude /= 10UL;
    } while (magnitude > 0);
    if (v < 0) {
        digits[--i] = '-';
    }
    write_text(digits + i);
}

void hal_println(const char *s)
{
    write_text(s);
    write_text("\n");
}

#ifdef CYB_TRACE_SERIAL
#ifdef CYB_SESSION
#define TRACE_NAME(id, name) ((void)(name), (id))
#else
#define TRACE_NAME(id, name) ((void)(id), (name))
#endif

void cyb_trace_enter(const char *id, const char *name)
{
    write_text("ENTER ");
    write_text(TRACE_NAME(id, name));
    write_text("\n");
}

void cyb_trace_exit(const char *id, const char *name)
{
    write_text("EXIT ");
    write_text(TRACE_NAME(id, name));
    write_text("\n");
}

void cyb_trace_fire(const char *id)
{
    write_text("FIRE ");
    write_text(id);
    write_text("\n");
}

void cyb_trace_event(const char *name)
{
    write_text("EVENT ");
    write_text(name);
    write_text("\n");
}
#endif
