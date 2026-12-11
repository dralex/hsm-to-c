/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * BBC micro:bit v1: the nRF51822 registers the HAL uses, named as in the
 * Nordic MDK (not the MDK: do not include both)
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

#ifndef CYB_NRF51_H
#define CYB_NRF51_H

#include <stddef.h>
#include <stdint.h>

#define CYB__I volatile const uint32_t
#define CYB_IO volatile uint32_t

/* The interrupt numbers */
typedef enum {
    POWER_CLOCK_IRQn = 0,
    RADIO_IRQn = 1,
    UART0_IRQn = 2,
    SPI0_TWI0_IRQn = 3,
    SPI1_TWI1_IRQn = 4,
    GPIOTE_IRQn = 6,
    ADC_IRQn = 7,
    TIMER0_IRQn = 8,
    TIMER1_IRQn = 9,
    TIMER2_IRQn = 10,
    RTC0_IRQn = 11,
    TEMP_IRQn = 12,
    RNG_IRQn = 13,
    ECB_IRQn = 14,
    CCM_AAR_IRQn = 15,
    WDT_IRQn = 16,
    RTC1_IRQn = 17,
    QDEC_IRQn = 18,
    LPCOMP_IRQn = 19,
    SWI0_IRQn = 20,
    SWI1_IRQn = 21,
    SWI2_IRQn = 22,
    SWI3_IRQn = 23,
    SWI4_IRQn = 24,
    SWI5_IRQn = 25
} IRQn_Type;

typedef struct {
    CYB_IO TASKS_HFCLKSTART;
    CYB_IO TASKS_HFCLKSTOP;
    CYB_IO TASKS_LFCLKSTART;
    CYB_IO TASKS_LFCLKSTOP;
    CYB_IO TASKS_CAL;
    CYB_IO TASKS_CTSTART;
    CYB_IO TASKS_CTSTOP;
    CYB__I RESERVED0[57];
    CYB_IO EVENTS_HFCLKSTARTED;
    CYB_IO EVENTS_LFCLKSTARTED;
    CYB__I RESERVED1;
    CYB_IO EVENTS_DONE;
    CYB_IO EVENTS_CTTO;
    CYB__I RESERVED2[124];
    CYB_IO INTENSET;
    CYB_IO INTENCLR;
    CYB__I RESERVED3[63];
    CYB__I HFCLKRUN;
    CYB__I HFCLKSTAT;
    CYB__I RESERVED4;
    CYB__I LFCLKRUN;
    CYB__I LFCLKSTAT;
    CYB__I LFCLKSRCCOPY;
    CYB__I RESERVED5[62];
    CYB_IO LFCLKSRC;
    CYB__I RESERVED6[7];
    CYB_IO CTIV;
    CYB__I RESERVED7[5];
    CYB_IO XTALFREQ;
} NRF_CLOCK_Type;

typedef struct {
    CYB__I RESERVED0[321];
    CYB_IO OUT;
    CYB_IO OUTSET;
    CYB_IO OUTCLR;
    CYB__I IN;
    CYB_IO DIR;
    CYB_IO DIRSET;
    CYB_IO DIRCLR;
    CYB__I RESERVED1[120];
    CYB_IO PIN_CNF[32];
} NRF_GPIO_Type;

typedef struct {
    CYB_IO TASKS_OUT[4];
    CYB__I RESERVED0[60];
    CYB_IO EVENTS_IN[4];
    CYB__I RESERVED1[27];
    CYB_IO EVENTS_PORT;
    CYB__I RESERVED2[97];
    CYB_IO INTENSET;
    CYB_IO INTENCLR;
    CYB__I RESERVED3[129];
    CYB_IO CONFIG[4];
} NRF_GPIOTE_Type;

typedef struct {
    CYB_IO EN;
    CYB_IO DIS;
} PPI_TASKS_CHG_Type;

typedef struct {
    CYB_IO EEP;
    CYB_IO TEP;
} PPI_CH_Type;

typedef struct {
    PPI_TASKS_CHG_Type TASKS_CHG[4];
    CYB__I RESERVED0[312];
    CYB_IO CHEN;
    CYB_IO CHENSET;
    CYB_IO CHENCLR;
    CYB__I RESERVED1;
    PPI_CH_Type CH[16];
    CYB__I RESERVED2[156];
    CYB_IO CHG[4];
} NRF_PPI_Type;

typedef struct {
    CYB_IO TASKS_START;
    CYB_IO TASKS_STOP;
    CYB_IO TASKS_COUNT;
    CYB_IO TASKS_CLEAR;
    CYB_IO TASKS_SHUTDOWN;
    CYB__I RESERVED0[11];
    CYB_IO TASKS_CAPTURE[4];
    CYB__I RESERVED1[60];
    CYB_IO EVENTS_COMPARE[4];
    CYB__I RESERVED2[44];
    CYB_IO SHORTS;
    CYB__I RESERVED3[64];
    CYB_IO INTENSET;
    CYB_IO INTENCLR;
    CYB__I RESERVED4[126];
    CYB_IO MODE;
    CYB_IO BITMODE;
    CYB__I RESERVED5;
    CYB_IO PRESCALER;
    CYB__I RESERVED6[11];
    CYB_IO CC[4];
} NRF_TIMER_Type;

typedef struct {
    CYB_IO TASKS_STARTRX;
    CYB_IO TASKS_STOPRX;
    CYB_IO TASKS_STARTTX;
    CYB_IO TASKS_STOPTX;
    CYB__I RESERVED0[3];
    CYB_IO TASKS_SUSPEND;
    CYB__I RESERVED1[56];
    CYB_IO EVENTS_CTS;
    CYB_IO EVENTS_NCTS;
    CYB_IO EVENTS_RXDRDY;
    CYB__I RESERVED2[4];
    CYB_IO EVENTS_TXDRDY;
    CYB__I RESERVED3;
    CYB_IO EVENTS_ERROR;
    CYB__I RESERVED4[7];
    CYB_IO EVENTS_RXTO;
    CYB__I RESERVED5[46];
    CYB_IO SHORTS;
    CYB__I RESERVED6[64];
    CYB_IO INTENSET;
    CYB_IO INTENCLR;
    CYB__I RESERVED7[93];
    CYB_IO ERRORSRC;
    CYB__I RESERVED8[31];
    CYB_IO ENABLE;
    CYB__I RESERVED9;
    CYB_IO PSELRTS;
    CYB_IO PSELTXD;
    CYB_IO PSELCTS;
    CYB_IO PSELRXD;
    CYB__I RXD;
    CYB_IO TXD;
    CYB__I RESERVED10;
    CYB_IO BAUDRATE;
    CYB__I RESERVED11[17];
    CYB_IO CONFIG;
} NRF_UART_Type;

typedef struct {
    CYB_IO TASKS_STARTRX;
    CYB__I RESERVED0;
    CYB_IO TASKS_STARTTX;
    CYB__I RESERVED1[2];
    CYB_IO TASKS_STOP;
    CYB__I RESERVED2;
    CYB_IO TASKS_SUSPEND;
    CYB_IO TASKS_RESUME;
    CYB__I RESERVED3[56];
    CYB_IO EVENTS_STOPPED;
    CYB_IO EVENTS_RXDREADY;
    CYB__I RESERVED4[4];
    CYB_IO EVENTS_TXDSENT;
    CYB__I RESERVED5;
    CYB_IO EVENTS_ERROR;
    CYB__I RESERVED6[4];
    CYB_IO EVENTS_BB;
    CYB__I RESERVED7[3];
    CYB_IO EVENTS_SUSPENDED;
    CYB__I RESERVED8[45];
    CYB_IO SHORTS;
    CYB__I RESERVED9[64];
    CYB_IO INTENSET;
    CYB_IO INTENCLR;
    CYB__I RESERVED10[110];
    CYB_IO ERRORSRC;
    CYB__I RESERVED11[14];
    CYB_IO ENABLE;
    CYB__I RESERVED12;
    CYB_IO PSELSCL;
    CYB_IO PSELSDA;
    CYB__I RESERVED13[2];
    CYB__I RXD;
    CYB_IO TXD;
    CYB__I RESERVED14;
    CYB_IO FREQUENCY;
    CYB__I RESERVED15[24];
    CYB_IO ADDRESS;
    CYB__I RESERVED16[668];
    CYB_IO POWER;
} NRF_TWI_Type;

typedef struct {
    CYB_IO TASKS_START;
    CYB_IO TASKS_STOP;
    CYB__I RESERVED0[62];
    CYB_IO EVENTS_END;
    CYB__I RESERVED1[128];
    CYB_IO INTENSET;
    CYB_IO INTENCLR;
    CYB__I RESERVED2[61];
    CYB__I BUSY;
    CYB__I RESERVED3[63];
    CYB_IO ENABLE;
    CYB_IO CONFIG;
    CYB__I RESULT;
} NRF_ADC_Type;

typedef struct {
    CYB_IO TASKS_START;
    CYB_IO TASKS_STOP;
    CYB__I RESERVED0[62];
    CYB_IO EVENTS_DATARDY;
    CYB__I RESERVED1[128];
    CYB_IO INTENSET;
    CYB_IO INTENCLR;
    CYB__I RESERVED2[127];
    CYB__I TEMP;
} NRF_TEMP_Type;

typedef struct {
    CYB_IO TASKS_START;
    CYB_IO TASKS_STOP;
    CYB__I RESERVED0[62];
    CYB_IO EVENTS_VALRDY;
    CYB__I RESERVED1[63];
    CYB_IO SHORTS;
    CYB__I RESERVED2[64];
    CYB_IO INTENSET;
    CYB_IO INTENCLR;
    CYB__I RESERVED3[126];
    CYB_IO CONFIG;
    CYB__I VALUE;
} NRF_RNG_Type;

typedef struct {
    CYB_IO TASKS_TXEN;
    CYB_IO TASKS_RXEN;
    CYB_IO TASKS_START;
    CYB_IO TASKS_STOP;
    CYB_IO TASKS_DISABLE;
    CYB_IO TASKS_RSSISTART;
    CYB_IO TASKS_RSSISTOP;
    CYB_IO TASKS_BCSTART;
    CYB_IO TASKS_BCSTOP;
    CYB__I RESERVED0[55];
    CYB_IO EVENTS_READY;
    CYB_IO EVENTS_ADDRESS;
    CYB_IO EVENTS_PAYLOAD;
    CYB_IO EVENTS_END;
    CYB_IO EVENTS_DISABLED;
    CYB_IO EVENTS_DEVMATCH;
    CYB_IO EVENTS_DEVMISS;
    CYB_IO EVENTS_RSSIEND;
    CYB__I RESERVED1[2];
    CYB_IO EVENTS_BCMATCH;
    CYB__I RESERVED2[53];
    CYB_IO SHORTS;
    CYB__I RESERVED3[64];
    CYB_IO INTENSET;
    CYB_IO INTENCLR;
    CYB__I RESERVED4[61];
    CYB__I CRCSTATUS;
    CYB__I RESERVED5;
    CYB__I RXMATCH;
    CYB__I RXCRC;
    CYB__I DAI;
    CYB__I RESERVED6[60];
    CYB_IO PACKETPTR;
    CYB_IO FREQUENCY;
    CYB_IO TXPOWER;
    CYB_IO MODE;
    CYB_IO PCNF0;
    CYB_IO PCNF1;
    CYB_IO BASE0;
    CYB_IO BASE1;
    CYB_IO PREFIX0;
    CYB_IO PREFIX1;
    CYB_IO TXADDRESS;
    CYB_IO RXADDRESSES;
    CYB_IO CRCCNF;
    CYB_IO CRCPOLY;
    CYB_IO CRCINIT;
    CYB_IO TEST;
    CYB_IO TIFS;
    CYB__I RSSISAMPLE;
    CYB__I RESERVED7;
    CYB__I STATE;
    CYB_IO DATAWHITEIV;
    CYB__I RESERVED8[681];
    CYB_IO POWER;
} NRF_RADIO_Type;

typedef struct {
    CYB__I RESERVED0[24];
    CYB__I DEVICEID[2];
} NRF_FICR_Type;

#define NRF_CLOCK  ((NRF_CLOCK_Type *)0x40000000UL)
#define NRF_RADIO  ((NRF_RADIO_Type *)0x40001000UL)
#define NRF_UART0  ((NRF_UART_Type *)0x40002000UL)
#define NRF_TWI0   ((NRF_TWI_Type *)0x40003000UL)
#define NRF_TWI1   ((NRF_TWI_Type *)0x40004000UL)
#define NRF_GPIOTE ((NRF_GPIOTE_Type *)0x40006000UL)
#define NRF_ADC    ((NRF_ADC_Type *)0x40007000UL)
#define NRF_TIMER0 ((NRF_TIMER_Type *)0x40008000UL)
#define NRF_TIMER1 ((NRF_TIMER_Type *)0x40009000UL)
#define NRF_TIMER2 ((NRF_TIMER_Type *)0x4000A000UL)
#define NRF_TEMP   ((NRF_TEMP_Type *)0x4000C000UL)
#define NRF_RNG    ((NRF_RNG_Type *)0x4000D000UL)
#define NRF_PPI    ((NRF_PPI_Type *)0x4001F000UL)
#define NRF_FICR   ((NRF_FICR_Type *)0x10000000UL)
#define NRF_GPIO   ((NRF_GPIO_Type *)0x50000000UL)

/* The fields used by the HAL */
#define GPIO_PIN_CNF_DIR_Output      1UL
#define GPIO_PIN_CNF_INPUT_Disconnect (1UL << 1)
#define GPIO_PIN_CNF_PULL_Pulldown   (1UL << 2)
#define GPIO_PIN_CNF_PULL_Pullup     (3UL << 2)
#define GPIO_PIN_CNF_DRIVE_H0H1      (3UL << 8)
#define GPIO_PIN_CNF_DRIVE_S0D1      (6UL << 8)
#define TIMER_MODE_Timer             0UL
#define TIMER_BITMODE_32Bit          3UL
#define TIMER_SHORTS_COMPARE0_CLEAR  1UL
#define TIMER_INTEN_COMPARE(n)       (1UL << (16 + (n)))
#define UART_ENABLE_Enabled          4UL
#define UART_BAUDRATE_115200         0x01D7E000UL
#define UART_INTEN_RXDRDY            (1UL << 2)
#define UART_INTEN_ERROR             (1UL << 9)
#define TWI_ENABLE_Enabled           5UL
#define TWI_FREQUENCY_K100           0x01980000UL
#define TWI_SHORTS_BB_SUSPEND        1UL
#define TWI_SHORTS_BB_STOP           2UL
#define RADIO_INTEN_END              (1UL << 3)
#define RADIO_MODE_MODE_Nrf_1Mbit    0UL
#define TIMER_SHORTS_COMPARE3_CLEAR  (1UL << 3)
#define GPIOTE_CONFIG_MODE_Task      3UL
#define GPIOTE_CONFIG_PSEL_Pos       8UL
#define GPIOTE_CONFIG_POLARITY_Toggle (3UL << 16)
#define GPIOTE_CONFIG_OUTINIT_High   (1UL << 20)
#define ADC_ENABLE_Enabled           1UL
#define ADC_CONFIG_RES_10bit         2UL
#define ADC_CONFIG_INPSEL_AnalogInputNoPrescaling       (0UL << 2)
#define ADC_CONFIG_INPSEL_AnalogInputOneThirdPrescaling (2UL << 2)
#define ADC_CONFIG_REFSEL_VBG                           (0UL << 5)
#define ADC_CONFIG_REFSEL_SupplyOneThirdPrescaling      (3UL << 5)
#define ADC_CONFIG_PSEL_Pos          8UL
#define RNG_CONFIG_DERCEN_Enabled    1UL

/* The core: NVIC, SCB */
#define CYB_NVIC_ISER (*(volatile uint32_t *)0xE000E100UL)
#define CYB_NVIC_ICER (*(volatile uint32_t *)0xE000E180UL)
#define CYB_NVIC_ICPR (*(volatile uint32_t *)0xE000E280UL)
#define CYB_NVIC_IPR  ((volatile uint32_t *)0xE000E400UL)
#define CYB_SCB_AIRCR (*(volatile uint32_t *)0xE000ED0CUL)

/* Cortex-M0: the 2 upper bits of a byte, 0 the most urgent */
static inline void NVIC_SetPriority(IRQn_Type irq, uint32_t priority)
{
    uint32_t shift = ((uint32_t)irq & 3UL) * 8UL;
    uint32_t reg = CYB_NVIC_IPR[(uint32_t)irq >> 2];
    reg &= ~(0xFFUL << shift);
    reg |= ((priority << 6) & 0xFFUL) << shift;
    CYB_NVIC_IPR[(uint32_t)irq >> 2] = reg;
}

static inline void NVIC_EnableIRQ(IRQn_Type irq)
{
    CYB_NVIC_ISER = 1UL << (uint32_t)irq;
}

static inline void NVIC_DisableIRQ(IRQn_Type irq)
{
    CYB_NVIC_ICER = 1UL << (uint32_t)irq;
}

static inline void NVIC_ClearPendingIRQ(IRQn_Type irq)
{
    CYB_NVIC_ICPR = 1UL << (uint32_t)irq;
}

static inline void __enable_irq(void)
{
    __asm__ volatile("cpsie i" : : : "memory");
}

static inline void __disable_irq(void)
{
    __asm__ volatile("cpsid i" : : : "memory");
}

static inline void __WFI(void)
{
    __asm__ volatile("wfi");
}

#ifndef __cplusplus
/* The offsets of the nRF51 Reference Manual */
_Static_assert(offsetof(NRF_CLOCK_Type, EVENTS_HFCLKSTARTED) == 0x100, "CLOCK");
_Static_assert(offsetof(NRF_CLOCK_Type, INTENSET) == 0x304, "CLOCK");
_Static_assert(offsetof(NRF_CLOCK_Type, HFCLKSTAT) == 0x40C, "CLOCK");
_Static_assert(offsetof(NRF_CLOCK_Type, LFCLKSRC) == 0x518, "CLOCK");
_Static_assert(offsetof(NRF_CLOCK_Type, XTALFREQ) == 0x550, "CLOCK");
_Static_assert(offsetof(NRF_GPIO_Type, OUT) == 0x504, "GPIO");
_Static_assert(offsetof(NRF_GPIO_Type, DIRCLR) == 0x51C, "GPIO");
_Static_assert(offsetof(NRF_GPIO_Type, PIN_CNF) == 0x700, "GPIO");
_Static_assert(offsetof(NRF_GPIOTE_Type, EVENTS_IN) == 0x100, "GPIOTE");
_Static_assert(offsetof(NRF_GPIOTE_Type, EVENTS_PORT) == 0x17C, "GPIOTE");
_Static_assert(offsetof(NRF_GPIOTE_Type, INTENSET) == 0x304, "GPIOTE");
_Static_assert(offsetof(NRF_GPIOTE_Type, CONFIG) == 0x510, "GPIOTE");
_Static_assert(offsetof(NRF_PPI_Type, CHEN) == 0x500, "PPI");
_Static_assert(offsetof(NRF_PPI_Type, CH) == 0x510, "PPI");
_Static_assert(offsetof(NRF_PPI_Type, CHG) == 0x800, "PPI");
_Static_assert(offsetof(NRF_TIMER_Type, TASKS_CAPTURE) == 0x040, "TIMER");
_Static_assert(offsetof(NRF_TIMER_Type, EVENTS_COMPARE) == 0x140, "TIMER");
_Static_assert(offsetof(NRF_TIMER_Type, SHORTS) == 0x200, "TIMER");
_Static_assert(offsetof(NRF_TIMER_Type, INTENSET) == 0x304, "TIMER");
_Static_assert(offsetof(NRF_TIMER_Type, MODE) == 0x504, "TIMER");
_Static_assert(offsetof(NRF_TIMER_Type, PRESCALER) == 0x510, "TIMER");
_Static_assert(offsetof(NRF_TIMER_Type, CC) == 0x540, "TIMER");
_Static_assert(offsetof(NRF_UART_Type, TASKS_SUSPEND) == 0x01C, "UART");
_Static_assert(offsetof(NRF_UART_Type, EVENTS_RXDRDY) == 0x108, "UART");
_Static_assert(offsetof(NRF_UART_Type, EVENTS_TXDRDY) == 0x11C, "UART");
_Static_assert(offsetof(NRF_UART_Type, EVENTS_ERROR) == 0x124, "UART");
_Static_assert(offsetof(NRF_UART_Type, EVENTS_RXTO) == 0x144, "UART");
_Static_assert(offsetof(NRF_UART_Type, SHORTS) == 0x200, "UART");
_Static_assert(offsetof(NRF_UART_Type, INTENSET) == 0x304, "UART");
_Static_assert(offsetof(NRF_UART_Type, ERRORSRC) == 0x480, "UART");
_Static_assert(offsetof(NRF_UART_Type, ENABLE) == 0x500, "UART");
_Static_assert(offsetof(NRF_UART_Type, PSELRXD) == 0x514, "UART");
_Static_assert(offsetof(NRF_UART_Type, TXD) == 0x51C, "UART");
_Static_assert(offsetof(NRF_UART_Type, BAUDRATE) == 0x524, "UART");
_Static_assert(offsetof(NRF_UART_Type, CONFIG) == 0x56C, "UART");
_Static_assert(offsetof(NRF_TWI_Type, TASKS_STOP) == 0x014, "TWI");
_Static_assert(offsetof(NRF_TWI_Type, TASKS_RESUME) == 0x020, "TWI");
_Static_assert(offsetof(NRF_TWI_Type, EVENTS_STOPPED) == 0x104, "TWI");
_Static_assert(offsetof(NRF_TWI_Type, EVENTS_TXDSENT) == 0x11C, "TWI");
_Static_assert(offsetof(NRF_TWI_Type, EVENTS_ERROR) == 0x124, "TWI");
_Static_assert(offsetof(NRF_TWI_Type, EVENTS_BB) == 0x138, "TWI");
_Static_assert(offsetof(NRF_TWI_Type, EVENTS_SUSPENDED) == 0x148, "TWI");
_Static_assert(offsetof(NRF_TWI_Type, SHORTS) == 0x200, "TWI");
_Static_assert(offsetof(NRF_TWI_Type, ERRORSRC) == 0x4C4, "TWI");
_Static_assert(offsetof(NRF_TWI_Type, ENABLE) == 0x500, "TWI");
_Static_assert(offsetof(NRF_TWI_Type, PSELSDA) == 0x50C, "TWI");
_Static_assert(offsetof(NRF_TWI_Type, RXD) == 0x518, "TWI");
_Static_assert(offsetof(NRF_TWI_Type, FREQUENCY) == 0x524, "TWI");
_Static_assert(offsetof(NRF_TWI_Type, ADDRESS) == 0x588, "TWI");
_Static_assert(offsetof(NRF_TWI_Type, POWER) == 0xFFC, "TWI");
_Static_assert(offsetof(NRF_ADC_Type, EVENTS_END) == 0x100, "ADC");
_Static_assert(offsetof(NRF_ADC_Type, BUSY) == 0x400, "ADC");
_Static_assert(offsetof(NRF_ADC_Type, RESULT) == 0x508, "ADC");
_Static_assert(offsetof(NRF_TEMP_Type, EVENTS_DATARDY) == 0x100, "TEMP");
_Static_assert(offsetof(NRF_TEMP_Type, TEMP) == 0x508, "TEMP");
_Static_assert(offsetof(NRF_RNG_Type, SHORTS) == 0x200, "RNG");
_Static_assert(offsetof(NRF_RNG_Type, CONFIG) == 0x504, "RNG");
_Static_assert(offsetof(NRF_RNG_Type, VALUE) == 0x508, "RNG");
_Static_assert(offsetof(NRF_RADIO_Type, EVENTS_READY) == 0x100, "RADIO");
_Static_assert(offsetof(NRF_RADIO_Type, EVENTS_DISABLED) == 0x110, "RADIO");
_Static_assert(offsetof(NRF_RADIO_Type, EVENTS_BCMATCH) == 0x128, "RADIO");
_Static_assert(offsetof(NRF_RADIO_Type, SHORTS) == 0x200, "RADIO");
_Static_assert(offsetof(NRF_RADIO_Type, CRCSTATUS) == 0x400, "RADIO");
_Static_assert(offsetof(NRF_RADIO_Type, DAI) == 0x410, "RADIO");
_Static_assert(offsetof(NRF_RADIO_Type, PACKETPTR) == 0x504, "RADIO");
_Static_assert(offsetof(NRF_RADIO_Type, PREFIX0) == 0x524, "RADIO");
_Static_assert(offsetof(NRF_RADIO_Type, CRCINIT) == 0x53C, "RADIO");
_Static_assert(offsetof(NRF_RADIO_Type, RSSISAMPLE) == 0x548, "RADIO");
_Static_assert(offsetof(NRF_RADIO_Type, STATE) == 0x550, "RADIO");
_Static_assert(offsetof(NRF_RADIO_Type, DATAWHITEIV) == 0x554, "RADIO");
_Static_assert(offsetof(NRF_RADIO_Type, POWER) == 0xFFC, "RADIO");
_Static_assert(offsetof(NRF_FICR_Type, DEVICEID) == 0x060, "FICR");
#endif

#endif
