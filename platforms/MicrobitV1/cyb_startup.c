/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * BBC micro:bit v1: the vectors and the reset of the nRF51822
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

#include "cyb_board.h"
#include "cyb_nrf51.h"

extern uint32_t __etext, __data_start__, __data_end__, __bss_start__, __bss_end__;
extern uint32_t __stack_top;
extern void __libc_init_array(void);
extern int main(void);

void Reset_Handler(void);
void Default_Handler(void);

/* A project HAL defines the handler it needs */
#define HANDLER(name) void name(void) __attribute__((weak, alias("Default_Handler")))
HANDLER(NMI_Handler);
HANDLER(HardFault_Handler);
HANDLER(SVC_Handler);
HANDLER(PendSV_Handler);
HANDLER(SysTick_Handler);
HANDLER(POWER_CLOCK_IRQHandler);
HANDLER(RADIO_IRQHandler);
HANDLER(UART0_IRQHandler);
HANDLER(SPI0_TWI0_IRQHandler);
HANDLER(SPI1_TWI1_IRQHandler);
HANDLER(GPIOTE_IRQHandler);
HANDLER(ADC_IRQHandler);
HANDLER(TIMER0_IRQHandler);
HANDLER(TIMER1_IRQHandler);
HANDLER(TIMER2_IRQHandler);
HANDLER(RTC0_IRQHandler);
HANDLER(TEMP_IRQHandler);
HANDLER(RNG_IRQHandler);
HANDLER(ECB_IRQHandler);
HANDLER(CCM_AAR_IRQHandler);
HANDLER(WDT_IRQHandler);
HANDLER(RTC1_IRQHandler);
HANDLER(QDEC_IRQHandler);
HANDLER(LPCOMP_IRQHandler);
HANDLER(SWI0_IRQHandler);
HANDLER(SWI1_IRQHandler);
HANDLER(SWI2_IRQHandler);
HANDLER(SWI3_IRQHandler);
HANDLER(SWI4_IRQHandler);
HANDLER(SWI5_IRQHandler);

typedef void (*Vector)(void);

__attribute__((section(".vectors"), used))
static const Vector vectors[] = {
    (Vector)(uintptr_t)&__stack_top,
    Reset_Handler,
    NMI_Handler,
    HardFault_Handler,
    0, 0, 0, 0, 0, 0, 0,
    SVC_Handler,
    0, 0,
    PendSV_Handler,
    SysTick_Handler,
    POWER_CLOCK_IRQHandler,
    RADIO_IRQHandler,
    UART0_IRQHandler,
    SPI0_TWI0_IRQHandler,
    SPI1_TWI1_IRQHandler,
    0,
    GPIOTE_IRQHandler,
    ADC_IRQHandler,
    TIMER0_IRQHandler,
    TIMER1_IRQHandler,
    TIMER2_IRQHandler,
    RTC0_IRQHandler,
    TEMP_IRQHandler,
    RNG_IRQHandler,
    ECB_IRQHandler,
    CCM_AAR_IRQHandler,
    WDT_IRQHandler,
    RTC1_IRQHandler,
    QDEC_IRQHandler,
    LPCOMP_IRQHandler,
    SWI0_IRQHandler,
    SWI1_IRQHandler,
    SWI2_IRQHandler,
    SWI3_IRQHandler,
    SWI4_IRQHandler,
    SWI5_IRQHandler,
};

void Reset_Handler(void)
{
    uint32_t *src = &__etext;
    uint32_t *dst = &__data_start__;
    while (dst < &__data_end__) {
        *dst++ = *src++;
    }
    for (dst = &__bss_start__; dst < &__bss_end__; dst++) {
        *dst = 0;
    }
    cyb_board_clock();
    __libc_init_array();
    main();
    for (;;) {
        __WFI();
    }
}

void Default_Handler(void)
{
    cyb_board_fault();
}

/* __libc_init_array calls them; the constructors are in .init_array */
void _init(void);
void _fini(void);

void _init(void)
{
}

void _fini(void)
{
}
