# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The LED matrix of the micro:bit: the glyphs file, the font table of the
#  program, the check of the picture and text literals of the diagram
#
#  Copyright (C) 2026 Alexey Fedoseev <aleksey@fedoseev.net>
#
#  This program is free software: you can redistribute it and/or modify
#  it under the terms of the GNU General Public License as published by
#  the Free Software Foundation, either version 3 of the License, or
#  (at your option) any later version.
#
#  This program is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with this program. If not, see https://www.gnu.org/licenses/
#
#  -----------------------------------------------------------------------------

"""python3 -m hsmc.microbit font GLYPHS OUT: write the font table of the
program (cyb_font.c) from the glyphs file of the platform."""

import os
import re
import sys

SIZE = 5
PIXELS = SIZE * SIZE
ON, OFF = '#', '.'
# between the pixels of a picture
SKIPPED = ' \t\r\n:|'
SPACE_WIDTH = 3
WIDTH_SHIFT = 25
IMAGE_MASK = (1 << PIXELS) - 1
CODE_LIMIT = 0x10000          # the table holds the BMP
CODE = re.compile(r'^U\+([0-9A-Fa-f]{4})$')
CYRILLIC_SMALL = (0x430, 0x44F)
CYRILLIC_CASE = 0x20
CYRILLIC_SMALL_IO, CYRILLIC_CAPITAL_IO = 0x451, 0x401
ESCAPES = {'n': 10, 't': 9, 'r': 13, 'a': 7, 'b': 8, 'f': 12, 'v': 11, '\\': 92, '"': 34,
           "'": 39, '?': 63}


class GlyphError(Exception):
    """A wrong glyphs file."""


class Font:
    """The glyphs by their characters: (image, width)."""

    def __init__(self, glyphs):
        self.glyphs = glyphs

    def find(self, char):
        """The glyph of the character, the lowercase Cyrillic folded; None."""
        code = ord(char)
        if CYRILLIC_SMALL[0] <= code <= CYRILLIC_SMALL[1]:
            code -= CYRILLIC_CASE
        elif code == CYRILLIC_SMALL_IO:
            code = CYRILLIC_CAPITAL_IO
        return self.glyphs.get(code)

    def table(self):
        """(code, glyph word) sorted, with the folded Cyrillic letters."""
        rows = dict(self.glyphs)
        for code in list(range(CYRILLIC_SMALL[0], CYRILLIC_SMALL[1] + 1)) + [CYRILLIC_SMALL_IO]:
            glyph = self.find(chr(code))
            if glyph is not None:
                rows.setdefault(code, glyph)
        return [(code, image | (width << WIDTH_SHIFT)) for code, (image, width)
                in sorted(rows.items())]


def _header_char(token, where):
    match = CODE.match(token)
    if match:
        return int(match.group(1), 16)
    if len(token) != 1:
        raise GlyphError('{}: a glyph starts with its character or U+XXXX'.format(where))
    return ord(token)


def parse(lines, name='glyphs'):
    """The font of the glyph lines."""
    glyphs, aliases = {}, []
    index = 0
    while index < len(lines):
        line = lines[index].rstrip('\n')
        where = '{}:{}'.format(name, index + 1)
        index += 1
        if not line.strip() or line.startswith('#'):
            continue
        tokens = line.split()
        code = _header_char(tokens[0], where)
        if code >= CODE_LIMIT:
            raise GlyphError('{}: not of the BMP'.format(where))
        if code in glyphs or code in [a for a, _, _ in aliases]:
            raise GlyphError('{}: {!r} twice'.format(where, chr(code)))
        if len(tokens) == 3 and tokens[1] == '=':
            aliases.append((code, _header_char(tokens[2], where), where))
            continue
        rows = [r.rstrip('\n') for r in lines[index:index + SIZE]]
        index += SIZE
        if len(rows) != SIZE or any(len(r) != SIZE or set(r) - {ON, OFF} for r in rows):
            raise GlyphError('{}: five rows of five {} or {} expected'.format(where, ON, OFF))
        image, width = 0, 0
        for y, row in enumerate(rows):
            for x, pixel in enumerate(row):
                if pixel == ON:
                    image |= 1 << (PIXELS - 1 - (SIZE * y + x))
                    width = max(width, x + 1)
        glyphs[code] = (image, width or SPACE_WIDTH)
    for code, target, where in aliases:
        if target not in glyphs:
            raise GlyphError('{}: no glyph {!r}'.format(where, chr(target)))
        glyphs[code] = glyphs[target]
    return Font(glyphs)


_FONTS = {}


def load(path):
    """The font of the glyphs file, read once."""
    key = (os.path.abspath(path), os.path.getmtime(path))
    if key not in _FONTS:
        with open(path, encoding='utf-8') as source:
            _FONTS[key] = parse(source.readlines(), os.path.basename(path))
    return _FONTS[key]


def _comment(code):
    char = chr(code)
    shown = char if char.isprintable() and char not in ' \\' else ''
    return 'U+{:04X} {}'.format(code, shown).rstrip()


def font_source(font, header):
    """The text of cyb_font.c: the header of the glyphs file in C, the table."""
    lines = ['/* ' + '-' * 77] + [' * ' + line if line else ' *' for line in header] + \
        [' * ' + '-' * 77 + ' */', '', '#include "cyb_font.h"', '']
    table = font.table()
    lines.append('const uint16_t cyb_font_codes[] = {')
    lines += ['    0x{:04X},  /* {} */'.format(code, _comment(code)) for code, _ in table]
    lines += ['};', '', 'const uint32_t cyb_font_glyphs[] = {']
    lines += ['    0x{:08X}UL,  /* {} */'.format(word, _comment(code)) for code, word in table]
    lines += ['};', '',
              'const unsigned cyb_font_count = sizeof(cyb_font_codes) / sizeof(cyb_font_codes[0]);',
              '']
    return '\n'.join(lines)


def _license(lines):
    """The title of the font, the copyright and the licence of the glyphs file."""
    body = []
    for line in lines:
        if not line.startswith('#'):
            break
        text = line.rstrip('\n')[2:] if line.startswith('# ') else ''
        if not text.startswith('-' * 10):
            body.append(text)
    start = next(i for i, text in enumerate(body) if text.startswith('Copyright'))
    stop = next((i for i, text in enumerate(body) if i > start and text.startswith('A glyph')),
                len(body))
    block = body[start:stop]
    while block and not block[-1]:
        block.pop()
    return ['HSM-to-C platform HAL', '',
            'BBC micro:bit v1: the font of the display, written from glyphs.txt by',
            'python3 -m hsmc.microbit font; edit glyphs.txt', ''] + block + ['']


def write_font(glyphs_path, out_path):
    with open(glyphs_path, encoding='utf-8') as source:
        lines = source.readlines()
    font = parse(lines, os.path.basename(glyphs_path))
    with open(out_path, 'w', encoding='utf-8') as out:
        out.write(font_source(font, _license(lines)))
    return font


def _decode(text, start):
    """The bytes of the C string literal at text[start] ('"') and the index
    after it; None for a broken literal."""
    data = bytearray()
    index = start + 1
    while index < len(text):
        char = text[index]
        if char == '"':
            return bytes(data), index + 1
        if char == '\n':
            return None
        if char != '\\':
            data += char.encode('utf-8')
            index += 1
            continue
        index += 1
        if index >= len(text):
            return None
        char = text[index]
        if char in ESCAPES:
            data.append(ESCAPES[char])
            index += 1
        elif char in '01234567':
            digits = re.match(r'[0-7]{1,3}', text[index:]).group(0)
            data.append(int(digits, 8) & 0xFF)
            index += len(digits)
        elif char == 'x':
            digits = re.match(r'[0-9A-Fa-f]*', text[index + 1:]).group(0)
            data.append(int(digits or '0', 16) & 0xFF)
            index += 1 + len(digits)
        elif char in 'uU':
            size = 4 if char == 'u' else 8
            digits = text[index + 1:index + 1 + size]
            try:
                data += chr(int(digits, 16)).encode('utf-8')
            except ValueError:
                return None
            index += 1 + size
        else:
            data += char.encode('utf-8')
            index += 1
    return None


def literals(text, functions):
    """(function, bytes) of the calls whose first argument is a string
    literal, adjacent literals joined."""
    found = []
    if not functions:
        return found
    pattern = re.compile(r'\b(' + '|'.join(re.escape(f) for f in functions) + r')\s*\(')
    for match in pattern.finditer(text):
        index = match.end()
        data = b''
        joined = False
        while True:
            while index < len(text) and text[index].isspace():
                index += 1
            if index >= len(text) or text[index] != '"':
                break
            decoded = _decode(text, index)
            if decoded is None:
                break
            data += decoded[0]
            index = decoded[1]
            joined = True
        if joined and index < len(text) and text[index] in ',)':
            found.append((match.group(1), data))
    return found


def check(text, display, font):
    """The problems of the picture and text literals of an action text."""
    problems = []
    for function, data in literals(text, display.get('pictures', [])):
        picture = data.decode('utf-8', errors='replace')
        strange = sorted({c for c in picture if c not in SKIPPED + ON + OFF})
        if strange:
            problems.append('{}: {} not a pixel ({} or {})'.format(
                function, ', '.join(repr(c) for c in strange), ON, OFF))
        count = sum(1 for c in picture if c in ON + OFF)
        if count != PIXELS:
            problems.append('{}: {} pixels, {} expected'.format(function, count, PIXELS))
    for function, data in literals(text, display.get('texts', [])):
        try:
            chars = data.decode('utf-8')
        except UnicodeDecodeError:
            problems.append('{}: the text is not UTF-8'.format(function))
            continue
        missing = []
        for char in chars:
            if font.find(char) is None and char not in missing:
                missing.append(char)
        if missing:
            problems.append('{}: no glyph for {}'.format(function, ', '.join(
                '{!r} (U+{:04X})'.format(c, ord(c)) for c in missing)))
    return problems


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 3 or argv[0] != 'font':
        print('usage: python3 -m hsmc.microbit font GLYPHS OUT', file=sys.stderr)
        return 2
    try:
        font = write_font(argv[1], argv[2])
    except (OSError, GlyphError) as e:
        print('error: {}'.format(e), file=sys.stderr)
        return 1
    print('{}: {} glyphs'.format(argv[2], len(font.table())))
    return 0


if __name__ == '__main__':
    sys.exit(main())
