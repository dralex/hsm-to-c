/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * BBC micro:bit v1: the font of the display (cyb_font.c, from glyphs.txt)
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

#ifndef CYB_FONT_H
#define CYB_FONT_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* A glyph: bits 0-24 the image (bit 24 - (5 * y + x) is the pixel (x, y)),
   bits 25-27 the width */
#define CYB_GLYPH_IMAGE(glyph) ((glyph) & 0x1FFFFFFUL)
#define CYB_GLYPH_WIDTH(glyph) (((glyph) >> 25) & 7UL)

/* The characters (Unicode BMP), sorted, and their glyphs */
extern const uint16_t cyb_font_codes[];
extern const uint32_t cyb_font_glyphs[];
extern const unsigned cyb_font_count;

#ifdef __cplusplus
}
#endif

#endif
