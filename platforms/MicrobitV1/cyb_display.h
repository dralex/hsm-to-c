/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * BBC micro:bit v1: the 5x5 display - pictures, glyphs, scrolling, animations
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

#ifndef CYB_DISPLAY_H
#define CYB_DISPLAY_H

#include "cyb_config.h"

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* The default step of a scroll, ms */
#ifndef CYB_SCROLL_MS
#define CYB_SCROLL_MS 120UL
#endif
/* The text of a scroll is copied: its size with the end */
#ifndef CYB_SCROLL_SIZE
#define CYB_SCROLL_SIZE 64U
#endif

/* 25 pixels: bit 24 - (5 * y + x) is the pixel (x, y); x the column from the
   left, y the row from the top */
typedef uint32_t CybImage;

void cyb_display_init(void);
/* The scroll, the animation: a step when due, DISPLAY_DONE at the end */
void cyb_display_update(void);

/* A picture: the pixels row by row, '#' on, '.' off; spaces, ':' and line
   ends skipped, adjacent literals join */
void hal_display_show(const char *picture);
/* The glyph of the first character of the UTF-8 string, centred; "" clears */
void hal_display_symbol(const char *ch);
/* Scrolls the text to the left, a column a step (0: CYB_SCROLL_MS) */
void hal_display_scroll(const char *text, unsigned long step_ms);
/* The glyphs of the string one after another, a frame each */
void hal_display_animate(const char *symbols, unsigned long frame_ms);
/* One character shown, a longer number scrolled */
void hal_display_number(long n);
void hal_display_image(CybImage image);
void hal_display_pixel(int x, int y, int on);
int hal_display_get_pixel(int x, int y);
void hal_display_clear(void);
/* Ends the scroll or the animation, no DISPLAY_DONE; the image stays */
void hal_display_stop(void);
/* 0 (dark) to 9 (the default) */
void hal_display_brightness(int level);
/* Frees the column pins for the edge connector, takes them back */
void hal_display_off(void);
void hal_display_on(void);

CybImage hal_image(const char *picture);
CybImage hal_image_symbol(const char *ch);
/* The image moved right by dx, down by dy; the freed pixels off */
CybImage hal_image_shift(CybImage image, int dx, int dy);

/* The sad face, the interrupts off: never returns */
void cyb_display_fault(void);

#ifdef __cplusplus
}
#endif

#endif
