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

#include <stdint.h>
#include <string.h>

#include "cyb_board.h"
#include "cyb_nrf51.h"
#include "cyb_radio.h"
#include "cyb_serial.h"
#include "cyb_clock.h"
#include "sm.h"

/* The frame of the DAL: the length, the version, the group, the protocol */
#define FRAME_SIZE 32U
#define FRAME_HEADER 3U
#define FRAME_VERSION 1U
#define PROTOCOL_DATAGRAM 1U
#define PAYLOAD_SIZE (FRAME_SIZE - FRAME_HEADER)
/* The air of the DAL */
#define BASE_ADDRESS 0x75626974UL           /* "uBit" */
#define FREQUENCY_BAND 7UL                  /* 2407 MHz */
#define PCNF0_LENGTH_8_BITS 0x00000008UL
#define PCNF1_WHITEN_BALEN4 0x02040000UL
#define CRC_TWO_BYTES 2UL
#define CRC_INIT 0xFFFFUL
#define CRC_POLY 0x11021UL
#define WHITENING_IV 0x18UL
#define SHORTS_ADDRESS_RSSISTART (1UL << 4)
#define GROUPS 256
/* The packets of MakeCode: the type, the time, the serial, the data */
#define TYPE_NUMBER 0U
#define TYPE_VALUE 1U
#define TYPE_STRING 2U
#define TYPE_DOUBLE 4U
#define TYPE_DOUBLE_VALUE 5U
#define OFFSET_TIME 1U
#define OFFSET_SERIAL 5U
#define OFFSET_DATA 9U
#define INT32_SIZE 4U
#define DOUBLE_SIZE 8U
#define STRING_MAX 19U
#define NAME_MAX 8U
#define BYTE_BITS 8U

#define POWER_LEVELS 8

_Static_assert(CYB_RADIO_GROUP >= 0 && CYB_RADIO_GROUP < GROUPS, "the radio group is 0..255");
_Static_assert(CYB_RADIO_POWER >= 0 && CYB_RADIO_POWER < POWER_LEVELS, "the radio power is 0..7");

typedef struct {
    uint8_t length;             /* the payload length */
    uint8_t payload[PAYLOAD_SIZE];
    int rssi;
} Packet;

static Packet queue[CYB_RADIO_QUEUE];
static volatile unsigned queue_head;   /* written by the interrupt */
static volatile unsigned queue_tail;   /* read by the loop */
static int group = CYB_RADIO_GROUP;
static int power = CYB_RADIO_POWER;
static int on;

/* The packet of the last RADIO_RECEIVED */
static struct {
    int type;
    long number;
    long time;
    long sender;
    int rssi;
    char text[STRING_MAX + 1];
    char name[NAME_MAX + 1];
} received;

static void push(const uint8_t *payload, unsigned length, int rssi)
{
    unsigned next = (queue_head + 1U) % CYB_RADIO_QUEUE;
    if (next == queue_tail % CYB_RADIO_QUEUE || length > PAYLOAD_SIZE) {
        return;                 /* the newer ones are dropped */
    }
    Packet *p = &queue[queue_head % CYB_RADIO_QUEUE];
    p->length = (uint8_t)length;
    memcpy(p->payload, payload, length);
    p->rssi = rssi;
    queue_head = next;
}

#ifndef CYB_EMULATOR
static const uint8_t powers[POWER_LEVELS] = {0xD8, 0xEC, 0xF0, 0xF4, 0xF8, 0xFC, 0x00, 0x04};
static uint8_t rx_frame[FRAME_SIZE + 1];

void RADIO_IRQHandler(void)
{
    if (!NRF_RADIO->EVENTS_END) {
        return;
    }
    NRF_RADIO->EVENTS_END = 0;
    unsigned length = rx_frame[0];
    if (NRF_RADIO->CRCSTATUS == 1 && length >= FRAME_HEADER && length <= FRAME_SIZE &&
        rx_frame[2] == (uint8_t)group && rx_frame[3] == PROTOCOL_DATAGRAM) {
        push(&rx_frame[1 + FRAME_HEADER], length - FRAME_HEADER, -(int)NRF_RADIO->RSSISAMPLE);
    }
    NRF_RADIO->TASKS_START = 1;
}

static void disable(void)
{
    NRF_RADIO->EVENTS_DISABLED = 0;
    NRF_RADIO->TASKS_DISABLE = 1;
    (void)cyb_board_wait_event(&NRF_RADIO->EVENTS_DISABLED);
}

static void receive(void)
{
    NRF_RADIO->PACKETPTR = (uint32_t)rx_frame;
    NRF_RADIO->EVENTS_READY = 0;
    NRF_RADIO->TASKS_RXEN = 1;
    (void)cyb_board_wait_event(&NRF_RADIO->EVENTS_READY);
    NRF_RADIO->EVENTS_END = 0;
    NRF_RADIO->TASKS_START = 1;
}
#endif

/* Starts the receiver with the settings of the DAL */
static void start(void)
{
    if (on) {
        return;
    }
    on = 1;
#ifndef CYB_EMULATOR
    NRF_RADIO->TXPOWER = powers[power];
    NRF_RADIO->FREQUENCY = FREQUENCY_BAND;
    NRF_RADIO->MODE = RADIO_MODE_MODE_Nrf_1Mbit;
    NRF_RADIO->BASE0 = BASE_ADDRESS;
    NRF_RADIO->PREFIX0 = (uint32_t)group;
    NRF_RADIO->TXADDRESS = 0;
    NRF_RADIO->RXADDRESSES = 1;
    NRF_RADIO->PCNF0 = PCNF0_LENGTH_8_BITS;
    NRF_RADIO->PCNF1 = PCNF1_WHITEN_BALEN4 | FRAME_SIZE;
    NRF_RADIO->CRCCNF = CRC_TWO_BYTES;
    NRF_RADIO->CRCINIT = CRC_INIT;
    NRF_RADIO->CRCPOLY = CRC_POLY;
    NRF_RADIO->DATAWHITEIV = WHITENING_IV;
    NRF_RADIO->SHORTS = SHORTS_ADDRESS_RSSISTART;
    NRF_RADIO->INTENSET = RADIO_INTEN_END;
    NVIC_SetPriority(RADIO_IRQn, CYB_PRIORITY_RADIO);
    NVIC_ClearPendingIRQ(RADIO_IRQn);
    NVIC_EnableIRQ(RADIO_IRQn);
    receive();
#endif
}

void cyb_radio_init(void)
{
    if (sm_signal_used(RADIO_RECEIVED_SIG)) {
        start();
    }
}

void hal_radio_off(void)
{
    if (!on) {
        return;
    }
    on = 0;
#ifndef CYB_EMULATOR
    NVIC_DisableIRQ(RADIO_IRQn);
    disable();
#endif
}

void hal_radio_group(int value)
{
    start();
    group = value < 0 ? 0 : value % GROUPS;
#ifndef CYB_EMULATOR
    disable();
    NRF_RADIO->PREFIX0 = (uint32_t)group;
    receive();
#endif
}

void hal_radio_power(int level)
{
    start();
    power = level < 0 ? 0 : level >= POWER_LEVELS ? POWER_LEVELS - 1 : level;
#ifndef CYB_EMULATOR
    disable();
    NRF_RADIO->TXPOWER = powers[power];
    receive();
#endif
}

static void put32(uint8_t *at, uint32_t value)
{
    for (unsigned i = 0; i < INT32_SIZE; i++) {
        at[i] = (uint8_t)(value >> (BYTE_BITS * i));
    }
}

static uint32_t get32(const uint8_t *at)
{
    uint32_t value = 0;
    for (unsigned i = 0; i < INT32_SIZE; i++) {
        value |= (uint32_t)at[i] << (BYTE_BITS * i);
    }
    return value;
}

/* The bytes of the whole UTF-8 characters that fit */
static unsigned fit(const char *s, unsigned limit)
{
    unsigned length = (unsigned)strlen(s);
    if (length <= limit) {
        return length;
    }
    while (limit > 0 && ((unsigned char)s[limit] & 0xC0U) == 0x80U) {
        limit--;
    }
    return limit;
}

static void send(uint8_t *payload, unsigned length)
{
    start();
    put32(&payload[OFFSET_TIME], (uint32_t)hal_time());
    put32(&payload[OFFSET_SERIAL], 0);
#ifdef CYB_EMULATOR
    static const char hex[] = "0123456789abcdef";
    hal_print("RADIO ");
    hal_print_int(group);
    hal_print(" ");
    for (unsigned i = 0; i < length; i++) {
        char pair[3] = {hex[payload[i] >> 4], hex[payload[i] & 0xFU], '\0'};
        hal_print(pair);
    }
    hal_println("");
#else
    uint8_t frame[FRAME_SIZE + 1];
    frame[0] = (uint8_t)(length + FRAME_HEADER);
    frame[1] = FRAME_VERSION;
    frame[2] = (uint8_t)group;
    frame[3] = PROTOCOL_DATAGRAM;
    memcpy(&frame[1 + FRAME_HEADER], payload, length);
    /* the interrupt would take the end of the transmission */
    NVIC_DisableIRQ(RADIO_IRQn);
    disable();
    NRF_RADIO->PACKETPTR = (uint32_t)frame;
    NRF_RADIO->EVENTS_READY = 0;
    NRF_RADIO->TASKS_TXEN = 1;
    (void)cyb_board_wait_event(&NRF_RADIO->EVENTS_READY);
    NRF_RADIO->EVENTS_END = 0;
    NRF_RADIO->TASKS_START = 1;
    (void)cyb_board_wait_event(&NRF_RADIO->EVENTS_END);
    disable();
    receive();
    NVIC_ClearPendingIRQ(RADIO_IRQn);
    NVIC_EnableIRQ(RADIO_IRQn);
#endif
}

void hal_radio_send_number(long value)
{
    uint8_t payload[OFFSET_DATA + INT32_SIZE];
    payload[0] = TYPE_NUMBER;
    put32(&payload[OFFSET_DATA], (uint32_t)value);
    send(payload, sizeof(payload));
}

void hal_radio_send_string(const char *s)
{
    uint8_t payload[OFFSET_DATA + 1 + STRING_MAX];
    unsigned length = fit(s, STRING_MAX);
    payload[0] = TYPE_STRING;
    payload[OFFSET_DATA] = (uint8_t)length;
    memcpy(&payload[OFFSET_DATA + 1], s, length);
    send(payload, OFFSET_DATA + 1 + length);
}

void hal_radio_send_value(const char *name, long value)
{
    uint8_t payload[OFFSET_DATA + INT32_SIZE + 1 + NAME_MAX];
    unsigned length = fit(name, NAME_MAX);
    payload[0] = TYPE_VALUE;
    put32(&payload[OFFSET_DATA], (uint32_t)value);
    payload[OFFSET_DATA + INT32_SIZE] = (uint8_t)length;
    memcpy(&payload[OFFSET_DATA + INT32_SIZE + 1], name, length);
    send(payload, OFFSET_DATA + INT32_SIZE + 1 + length);
}

/* A float64 of the packet cut to an integer */
static long whole(const uint8_t *at)
{
    double value;
    uint64_t bits = (uint64_t)get32(at) | ((uint64_t)get32(at + INT32_SIZE) << 32);
    memcpy(&value, &bits, sizeof(value));
    if (!(value == value)) {
        return 0;               /* NaN */
    }
    if (value >= 2147483647.0) {
        return 2147483647L;
    }
    if (value <= -2147483648.0) {
        return -2147483647L - 1L;
    }
    return (long)value;
}

/* The text at the offset: its length, then the bytes */
static int text(const Packet *p, unsigned offset, char *out, unsigned limit)
{
    if (p->length <= offset) {
        return 0;
    }
    unsigned length = p->payload[offset];
    if (length > limit || offset + 1U + length > p->length) {
        return 0;
    }
    memcpy(out, &p->payload[offset + 1], length);
    out[length] = '\0';
    return 1;
}

/* The packet decoded into received; 0 for a type not understood */
static int decode(const Packet *p)
{
    if (p->length < OFFSET_DATA) {
        return 0;
    }
    unsigned type = p->payload[0];
    received.text[0] = received.name[0] = '\0';
    received.number = 0;
    switch (type) {
    case TYPE_NUMBER:
    case TYPE_VALUE:
        if (p->length < OFFSET_DATA + INT32_SIZE) {
            return 0;
        }
        received.number = (long)(int32_t)get32(&p->payload[OFFSET_DATA]);
        if (type == TYPE_VALUE &&
            !text(p, OFFSET_DATA + INT32_SIZE, received.name, NAME_MAX)) {
            return 0;
        }
        received.type = type == TYPE_NUMBER ? CYB_RADIO_NUMBER : CYB_RADIO_VALUE;
        break;
    case TYPE_DOUBLE:
    case TYPE_DOUBLE_VALUE:
        if (p->length < OFFSET_DATA + DOUBLE_SIZE) {
            return 0;
        }
        received.number = whole(&p->payload[OFFSET_DATA]);
        if (type == TYPE_DOUBLE_VALUE &&
            !text(p, OFFSET_DATA + DOUBLE_SIZE, received.name, NAME_MAX)) {
            return 0;
        }
        received.type = type == TYPE_DOUBLE ? CYB_RADIO_NUMBER : CYB_RADIO_VALUE;
        break;
    case TYPE_STRING:
        if (!text(p, OFFSET_DATA, received.text, STRING_MAX)) {
            return 0;
        }
        received.type = CYB_RADIO_STRING;
        break;
    default:
        return 0;
    }
    received.time = (long)(int32_t)get32(&p->payload[OFFSET_TIME]);
    received.sender = (long)(int32_t)get32(&p->payload[OFFSET_SERIAL]);
    received.rssi = p->rssi;
    return 1;
}

void cyb_radio_update(void)
{
    while (queue_tail != queue_head) {
        Packet *p = &queue[queue_tail % CYB_RADIO_QUEUE];
        int understood = decode(p);
        queue_tail = (queue_tail + 1U) % CYB_RADIO_QUEUE;
        if (understood) {
            cyb_board_dispatch(RADIO_RECEIVED_SIG);
            return;             /* one a pass */
        }
    }
}

int hal_radio_type(void)
{
    return received.type;
}

long hal_radio_number(void)
{
    return received.number;
}

const char *hal_radio_string(void)
{
    return received.text;
}

const char *hal_radio_name(void)
{
    return received.name;
}

int hal_radio_rssi(void)
{
    return received.rssi;
}

long hal_radio_sender(void)
{
    return received.sender;
}

long hal_radio_time(void)
{
    return received.time;
}

#ifdef CYB_EMULATOR
#define EMULATOR_RSSI (-50)

static int nibble(char c)
{
    return c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 :
           c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1;
}

int cyb_radio_simulate(const char *line)
{
    uint8_t payload[PAYLOAD_SIZE];
    unsigned length = 0;
    int value = 0;
    while (*line >= '0' && *line <= '9') {
        value = value * 10 + (*line++ - '0');
    }
    if (*line++ != ' ') {
        return 0;
    }
    while (line[0] && line[1] && length < sizeof(payload)) {
        int high = nibble(line[0]);
        int low = nibble(line[1]);
        if (high < 0 || low < 0) {
            return 0;
        }
        payload[length++] = (uint8_t)(high << 4 | low);
        line += 2;
    }
    if (*line) {
        return 0;
    }
    if (on && value == group) {
        push(payload, length, EMULATOR_RSSI);
    }
    return 1;
}
#endif
