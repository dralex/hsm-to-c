# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The rewrite of a diagram of 0.14: the hal_ calls as the methods of the
#  modules, the one-shot timer as a timer part, the module timer as clock,
#  sensors.random() of 0.15 as rng.range()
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
"""Rewrite the diagrams of hsm-to-c 0.14 and later (SPECIFICATION.md, Changes from 0.14, from 0.20):
hal-objects.py FILE...; a .graphml file whole, another text file by its names only."""

import json
import os
import re
import sys

PLATFORMS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'platforms')
CALL = re.compile(r'^(hal_[a-z0-9_]+)\(')
# the one-shot timer: the timer part named timer
TIMER = {'hal_timer_start': 'timer.start', 'hal_timer_stop': 'timer.stop',
         'hal_timer_left': 'timer.left', 'TIMER_ELAPSED': 'timer.ELAPSED'}
# the methods of 0.15 moved to another module
MOVED = {'sensors.random': 'rng.range'}
COMPONENT = re.compile(r'(<data key="dName">CGML_COMPONENT )timer(</data>\s*'
                       r'<data key="dData">type/ )timer\b')
META = '<data key="dName">CGML_META</data>'
NODE = ('\n{i}<node id="cTimer">\n{i}  <data key="dNote">formal</data>\n'
        '{i}  <data key="dName">CGML_COMPONENT timer</data>\n'
        '{i}  <data key="dData">type/ timer</data>\n{i}</node>')


def names():
    """hal_ function -> object.method, by the calls of the platform modules."""
    found = dict(TIMER, **MOVED)
    for platform in sorted(os.listdir(PLATFORMS)):
        path = os.path.join(PLATFORMS, platform, 'platform.json')
        if not os.path.isfile(path):
            continue
        with open(path, encoding='utf-8') as source:
            components = json.load(source)['components']
        for module, component in components.items():
            for method, data in component.get('methods', {}).items():
                match = CALL.match(data.get('call', ''))
                if match:
                    found[match.group(1)] = '{}.{}'.format(module, method)
    return found


def rename(text, table):
    """The names replaced where they are no part of a longer name."""
    found = '|'.join(map(re.escape, sorted(table, key=len, reverse=True)))
    pattern = re.compile(r'(?<![\w.])(' + found + r')(?!\w)')
    return pattern.sub(lambda m: table[m.group(1)], text)


def diagram(text, table):
    """A diagram: the module timer declared as clock, the timer part declared when used."""
    timer_used = re.search(r'(?<![\w.])(' + '|'.join(TIMER) + r')(?!\w)', text) is not None
    # a diagram of 0.15 has the timer part: timer.start()
    if re.search(r'(?<![\w.])timer\.\w', text) is None:
        text = COMPONENT.sub(r'\1clock\2clock', text)
    text = rename(text, table)
    if timer_used and 'CGML_COMPONENT timer<' not in text and META in text:
        meta = text.index(META)
        start = text.rindex('<node ', 0, meta)
        indent = text[text.rindex('\n', 0, start) + 1:start]
        end = text.index('</node>', meta) + len('</node>')
        text = text[:end] + NODE.format(i=indent) + text[end:]
    return text


def main():
    """Rewrite the files in place, naming those changed."""
    if len(sys.argv) < 2 or sys.argv[1].startswith('-'):
        print(__doc__)
        return 2
    table = names()
    for path in sys.argv[1:]:
        with open(path, encoding='utf-8') as source:
            text = source.read()
        new = diagram(text, table) if path.endswith('.graphml') else rename(text, table)
        if new != text:
            with open(path, 'w', encoding='utf-8') as target:
                target.write(new)
            print(path)
    return 0


if __name__ == '__main__':
    sys.exit(main())
