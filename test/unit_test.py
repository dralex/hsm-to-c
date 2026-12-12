# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The unit tests: the templates, the HAL files, the notices of the generator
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

import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile

import testenv
import hsmd.reader  # pylint: disable=wrong-import-order
from hsmd import conventions  # pylint: disable=wrong-import-order
from hsmc import arduino  # pylint: disable=wrong-import-order
from hsmc import drive  # pylint: disable=wrong-import-order
from hsmc import gencode  # pylint: disable=wrong-import-order
from hsmc import microbit  # pylint: disable=wrong-import-order
from hsmc import platform as places  # pylint: disable=wrong-import-order
from hsmc import project as projects  # pylint: disable=wrong-import-order
from hsmc.findings import generator_findings  # pylint: disable=wrong-import-order
from hsmc.gencode import Generator, GeneratorError, fill  # pylint: disable=wrong-import-order
from hsmc.manifest import ManifestError, Platform, load_project  # pylint: disable=wrong-import-order

GRAPHS = os.path.join(testenv.TEST_DIR, 'graphs')
BASIC = os.path.join(GRAPHS, 'basic.graphml')
BUTTONS = os.path.join(GRAPHS, 'buttons.graphml')
PLATFORM = 'LinuxConsole'


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as out:
        out.write(text)


def read(path):
    """The text of a file."""
    with open(path, encoding='utf-8') as source:
        return source.read()


def with_components(text, *components):
    """The diagram text with CGML_COMPONENT comments (id, body), the element c<id>."""
    nodes = ''.join('    <node id="c{0}">\n      <data key="dNote">formal</data>\n'
                    '      <data key="dName">CGML_COMPONENT {0}</data>\n'
                    '      <data key="dData">{1}</data>\n    </node>\n'.format(ident, body)
                    for ident, body in components)
    return text.replace('  </graph>\n</graphml>', nodes + '  </graph>\n</graphml>')


def raises(function, error, words):
    """None when function() raises error with words in the message."""
    try:
        function()
    except error as e:
        return None if words in str(e) else 'the message: {}'.format(e)
    return 'no {}'.format(error.__name__)


def test_fill():
    template = 'int main(void)\n{\n    ${init}\n    ${empty}\n    run($sketch, "$$");\n}'
    got = fill(template, {'init': 'a();\nb();', 'empty': '', 'sketch': 'x'})
    expected = 'int main(void)\n{\n    a();\n    b();\n    run(x, "$");\n}'
    if got != expected:
        return repr(got)
    return raises(lambda: fill('${nothing}', {}), GeneratorError, 'unknown placeholder')


def test_project(work):
    warnings = []
    hal = os.path.join(work, 'hal')
    write(os.path.join(hal, 'a.h'), '')
    good = {'platform': PLATFORM, 'components': {'keys': {
        'importFiles': ['a.h'], 'buildFiles': ['a.h'], 'signals': {'KEY': {}},
        'img': 'icon.png', 'constructorParameters': {}, 'colour': 'red'}}}
    write(os.path.join(hal, 'good.json'), json.dumps(good))
    components = load_project(os.path.join(hal, 'good.json'), PLATFORM, warnings)
    if [c.signals for c in components] != [['KEY']] or len(warnings) != 1 \
       or 'colour' not in warnings[0]:
        return '{} {}'.format([c.signals for c in components], warnings)
    cases = [({'components': {'k': {'buildFiles': ['none.c']}}}, 'no file'),
             ({'components': {'k': {'signals': {'two words': {}}}}}, 'not a C identifier'),
             ({'components': {'k': {'loopActions': ['f()']}}}, 'not a C function name'),
             ({'platform': 'ArduinoUno', 'components': {}}, 'the file of the platform')]
    for number, (data, words) in enumerate(cases):
        path = os.path.join(hal, 'bad{}.json'.format(number))
        write(path, json.dumps(data))
        problem = raises(lambda p=path: load_project(p, PLATFORM, []), ManifestError, words)
        if problem:
            return '{}: {}'.format(data, problem)
    return None


def test_duplicate_signal(work):
    project = os.path.join(work, 'dup')
    write(os.path.join(project, 'hal', PLATFORM + '.json'), json.dumps(
        {'components': {'clock': {'signals': {'TIME_TICK_1S': {}}}}}))
    return raises(lambda: Generator(BASIC, platform=PLATFORM, project=project), GeneratorError,
                  'declared by')


def test_platform(work):
    with open(BASIC, encoding='utf-8') as source:
        text = source.read()
    bare = os.path.join(work, 'bare.graphml')
    write(bare, text.replace('platform/ LinuxConsole', 'name/ bare'))
    problem = raises(lambda: Generator(bare), GeneratorError, 'no platform')
    if problem:
        return problem
    problem = raises(lambda: Generator(bare, platform='Nowhere'), GeneratorError,
                     'unknown platform')
    if problem:
        return problem
    other = os.path.join(work, 'other.graphml')
    write(other, text.replace('platformLanguage/ C', 'platformLanguage/ Python'))
    return raises(lambda: Generator(other), GeneratorError, 'platform language is Python')


def test_drive(work):
    """The drive of the micro:bit, the wrong drive sections."""
    board = places.load_platform('MicrobitV1', []).drive
    if board != {'label': 'MICROBIT', 'marker': 'DETAILS.TXT', 'file': '${sketch}.hex',
                 'usb': ['0d28:0204']}:
        return 'the drive: {}'.format(board)
    for section, words in [('{"file": "x.hex"}', 'label and file'),
                           ('{"label": "B", "file": "x.hex", "usb": ["0D28"]}',
                            'not a USB vid:pid'),
                           ('{"label": "B", "file": "x.hex", "marker": 1}', 'marker')]:
        directory = os.path.join(work, 'drive')
        write(os.path.join(directory, 'platform.json'),
              '{{"id": "drive", "drive": {}}}'.format(section))
        problem = raises(lambda d=directory: Platform(d, []), ManifestError, words)
        if problem:
            return '{}: {}'.format(section, problem)
    return None


def test_drive_upload(work):
    """The micro:bit drive found in the mounts, given, missing; the flashing
    waited for: done, failed, the drive not back."""
    board = places.load_platform('MicrobitV1', []).drive
    base = os.path.join(work, 'drives')
    first = os.path.join(base, 'media', 'MICROBIT')
    second = os.path.join(base, 'media', 'my drive')
    other = os.path.join(base, 'media', 'USB')
    for directory in (first, second, other):
        write(os.path.join(directory, 'DETAILS.TXT'), 'DAPLink')
    labels = os.path.join(base, 'by-label')
    os.makedirs(labels)
    os.symlink(os.path.join(base, 'sdb'), os.path.join(labels, 'MICROBIT'))
    mounts = os.path.join(base, 'mounts')
    write(mounts, '/dev/sda1 / ext4 rw 0 0\n'
          '/dev/sdc {} vfat rw 0 0\n'.format(first) +
          '{} {} vfat rw 0 0\n'.format(os.path.join(base, 'sdb'), second.replace(' ', '\\040')) +
          '/dev/sdd {} vfat rw 0 0\n'.format(other))
    found = drive.mounted(board, mounts, labels)
    if found != [first, second]:
        return 'the drives: {}'.format(found)
    problem = raises(lambda: drive.find(board, None, mounts, labels), ManifestError,
                     'several MICROBIT drives')
    if problem:
        return problem
    if drive.find(board, other, mounts, labels) != other:
        return 'the drive given is not taken'
    empty = os.path.join(base, 'empty')
    write(empty, '/dev/sda1 / ext4 rw 0 0\n')
    problem = raises(lambda: drive.find(board, None, empty, os.path.join(base, 'none')),
                     ManifestError, 'no MICROBIT drive: connect the board')
    if problem:
        return problem
    hex_file = os.path.join(first, 'basic.hex')
    clock = [0.0]

    def flashed(seconds):
        clock[0] += seconds
        if os.path.exists(hex_file):
            os.remove(hex_file)

    write(hex_file, ':00000001FF')
    if drive.wait(first, board, 'basic', empty, labels, sleep=flashed,
                  clock=lambda: clock[0]) is not None:
        return 'the flashing is not seen'
    write(os.path.join(first, 'FAIL.TXT'), 'error: the hex file\ncannot be decoded')
    problem = raises(lambda: drive.wait(first, board, 'basic', empty, labels), ManifestError,
                     'did not take the program: error: the hex file cannot be decoded')
    if problem:
        return problem
    write(os.path.join(other, 'basic.hex'), ':00000001FF')
    warning = drive.wait(other, board, 'basic', empty, labels, timeout=1.0,
                         sleep=lambda s: clock.__setitem__(0, clock[0] + s),
                         clock=lambda: clock[0])
    if not warning or 'not back' not in warning:
        return 'the warning: {}'.format(warning)
    return None


def test_run_platform(work):
    """The platform of a run: itself, its runOn, the console for none."""
    expected = {'LinuxConsole': 'LinuxConsole', 'MicrobitV1': 'MicrobitV1',
                'ArduinoUno': 'LinuxConsole', '': 'LinuxConsole'}
    got = {ident: places.run_platform(ident, []) for ident in expected}
    if got != expected:
        return 'the run platforms: {}'.format(got)
    directory = os.path.join(work, 'mute', 'Mute')
    write(os.path.join(directory, 'platform.json'), '{"id": "Mute", "build": ["make"]}')
    saved = os.environ.get(places.PLATFORMS_ENV)
    os.environ[places.PLATFORMS_ENV] = os.path.dirname(directory)
    try:
        problem = raises(lambda: places.run_platform('Mute', []), ManifestError,
                         'the platform Mute runs no programs')
    finally:
        if saved is None:
            del os.environ[places.PLATFORMS_ENV]
        else:
            os.environ[places.PLATFORMS_ENV] = saved
    return problem


def test_glyphs():
    """The glyphs file: the rows, the aliases, the folded Cyrillic, the errors."""
    font = microbit.parse(['# a comment', 'U+0023 hash', '.#.#.', '#####', '.#.#.', '#####',
                           '.#.#.', 'Ж', '#.#.#', '#.#.#', '.###.', '#.#.#', '#.#.#', 'X = Ж',
                           'U+0020 space', '.....', '.....', '.....', '.....', '.....'])
    if font.find('#') != (0xAFABEA, 5) or font.find('ж') != font.find('Ж') or        font.find('X') != font.find('Ж') or font.find(' ')[1] != microbit.SPACE_WIDTH:
        return 'the glyphs: {}'.format(font.glyphs)
    if (0x436, font.find('Ж')[0] | (5 << microbit.WIDTH_SHIFT)) not in font.table():
        return 'no folded ж in the table'
    for lines, words in [(['A', '#####'], 'five rows'), (['AB'], 'U+XXXX'),
                         (['A = B'], "no glyph 'B'"),
                         (['A'] + ['#####'] * 5 + ['A'] + ['#####'] * 5, 'twice')]:
        problem = raises(lambda l=lines: microbit.parse(l), microbit.GlyphError, words)
        if problem:
            return '{}: {}'.format(lines, problem)
    return None


def test_font(work):
    """cyb_font.c of the platform is the table of its glyphs.txt."""
    directory = os.path.join(testenv.REPOSITORY, 'platforms', 'MicrobitV1')
    written = os.path.join(work, 'cyb_font.c')
    microbit.write_font(os.path.join(directory, 'glyphs.txt'), written)
    with open(written, encoding='utf-8') as fresh, \
         open(os.path.join(directory, 'cyb_font.c'), encoding='utf-8') as committed:
        if fresh.read() != committed.read():
            return 'cyb_font.c differs from glyphs.txt: python3 -m hsmc.microbit font ' \
                   'platforms/MicrobitV1/glyphs.txt platforms/MicrobitV1/cyb_font.c'
    return None


def test_display_literals(work):
    """The picture and text literals: the escapes, the joined literals, the
    problems and their elements."""
    display = places.load_platform('MicrobitV1', []).display
    font = microbit.load(display['glyphs'])
    found = microbit.literals('hal_display_show(".#.#." \n "\x23#\043#." , 1); hal_image(x);',
                              display['pictures'])
    if found != [('hal_display_show', b'.#.#.####.')]:
        return 'the literals: {}'.format(found)
    text = ('hal_display_show("#####" "#####");\nhal_display_show(".#.#. ##### ##### .###. '
            '..x..");\nhal_display_scroll("Привет ♥ €", 0); hal_display_symbol("\\xE2\\x99");'
            '\nhal_display_animate(frames, 50);')
    problems = microbit.check(text, display, font)
    expected = ['hal_display_show: 10 pixels, 25 expected',
                "hal_display_show: 'x' not a pixel (# or .)",
                'hal_display_show: 24 pixels, 25 expected',
                "hal_display_scroll: no glyph for '€' (U+20AC)",
                'hal_display_symbol: the text is not UTF-8']
    if problems != expected:
        return 'the problems: {}'.format(problems)
    with open(os.path.join(testenv.TEST_DIR, 'microbit', 'display.graphml'),
              encoding='utf-8') as source:
        diagram = source.read()
    path = os.path.join(work, 'glyph.graphml')
    write(path, diagram.replace('hal_display_symbol("i");', 'hal_display_symbol("€");'))
    remarks = [w for w in Generator(path).warnings if 'U+20AC' in w]
    if len(remarks) != 1 or remarks[0].element != 'n2':
        return 'the remark: {}'.format([(w, getattr(w, 'element', None)) for w in remarks])
    return None


def test_notices(work):
    with open(BASIC, encoding='utf-8') as source:
        text = source.read()
    # an unreachable state, a second unguarded transition, a component with priority
    extra = ('    <node id="n9">\n      <data key="dName">Lost</data>\n    </node>\n'
             '    <node id="nC">\n      <data key="dNote">formal</data>\n'
             '      <data key="dName">CGML_COMPONENT timer</data>\n'
             '      <data key="dData">type/ timer\n\npriority/ 10</data>\n    </node>\n'
             '    <edge id="eX" source="n2" target="n2">\n'
             '      <data key="dData">STOP/</data>\n    </edge>\n')
    noisy = os.path.join(work, 'noisy.graphml')
    write(noisy, text.replace('  </graph>\n</graphml>', extra + '  </graph>\n</graphml>'))
    generator = Generator(noisy)
    code = generator.machine_code()
    joined = '\n'.join(generator.warnings)
    for words in ("'Lost': unreachable", 'never taken', 'priority and shared are ignored'):
        if words not in joined:
            return 'no warning "{}" in:\n{}'.format(words, joined)
    if 'state_Lost' in code or code.count('case STOP_SIG:') != 1:
        return 'the code of the unreachable state or of the second transition'
    elements = {getattr(w, 'element', None) for w in generator.warnings}
    if not {'n9', 'e4', 'eX', 'nC'} <= elements:
        return 'the warnings do not name n9, e4, eX, nC: {}'.format(elements)
    return None


def test_never_taken(work):
    """A choice branch without a label hides the others: the warnings say which."""
    with open(BASIC, encoding='utf-8') as source:
        text = source.read()
    extra = ('    <node id="nCh">\n      <data key="dVertex">choice</data>\n    </node>\n'
             '    <edge id="eA" source="nCh" target="n2">\n    </edge>\n'
             '    <edge id="eB" source="nCh" target="n1">\n'
             '      <data key="dData">[count == 1]/</data>\n    </edge>\n')
    text = text.replace('<edge id="e1" source="n1" target="n2">',
                        '<edge id="e1" source="n1" target="nCh">')
    hidden = os.path.join(work, 'hidden.graphml')
    write(hidden, text.replace('  </graph>\n</graphml>', extra + '  </graph>\n</graphml>'))
    generator = Generator(hidden)
    generator.machine_code()
    expected = {'eA': ["choice -> 'Busy': always taken (no guard)", "the edge 'eA' has no label"],
                'eB': ["choice [count == 1] -> 'Idle': never taken, the transition -> 'Busy' "
                       "(no guard) is taken first"]}
    findings = {f.element: f.message for f in generator_findings(generator)}
    for element, words in expected.items():
        if element not in findings or not all(w in findings[element] for w in words):
            return 'no warning {} on {} in:\n{}'.format(words, element, findings)
    return None


def test_names():
    cases = [('hsm box', 'hsm_box'), ('Игра', 'Igra'), ('', 'program'), ('a.b-c', 'a.b-c'),
             ('-x', '_-x'), ('.x', '_.x'), ('a' * 70, 'a' * 63)]
    bad = [(text, gencode.sketch_name(text)) for text, name in cases
           if gencode.sketch_name(text) != name]
    return str(bad) if bad else None


def test_libraries(work):
    """A declared 1.0 library, a 1.5 one included by the program and the
    bundled one it includes; a declared library missing."""
    libs = os.path.join(work, 'libs')
    write(os.path.join(libs, 'Declared', 'Declared.h'), '')
    write(os.path.join(libs, 'Declared', 'utility', 'u.c'), '')
    write(os.path.join(libs, 'Disp', 'library.properties'), 'name=Disp Lib\n')
    write(os.path.join(libs, 'Disp', 'src', 'Disp.h'), '#include <Bus.h>\n')
    write(os.path.join(libs, 'Disp', 'src', 'inner', 'x.cpp'), '#include "../Disp.h"\n')
    write(os.path.join(libs, 'Disp', 'examples', 'e', 'e.ino'), '#include <Unused.h>\n')
    write(os.path.join(libs, 'Unused', 'Unused.h'), '')
    core = os.path.join(work, 'arduino')
    bus = os.path.join(core, 'hardware', 'arduino', 'avr', 'libraries', 'Bus', 'src')
    write(os.path.join(bus, 'Bus.h'), '')
    write(os.path.join(bus, 'Bus.cpp'), '#include "Bus.h"\n#include <avr/io.h>\n')
    program = os.path.join(work, 'program')
    write(os.path.join(program, 'local.h'), '')
    write(os.path.join(program, 'prog.cpp'),
          '#include <stdio.h>\n#include "local.h"\n  # include <Disp.h>\n// #include <Unused.h>\n')
    saved = dict(os.environ)
    os.environ.update(HSMC_LIBRARIES=libs, ARDUINO_DIR=core, HOME=os.path.join(work, 'home'))
    try:
        platform = places.load_platform('ArduinoUno', [])
        found, missing = arduino.resolve(platform, program, ['Declared', 'Missing'],
                                         packaged=True)
    finally:
        os.environ.clear()
        os.environ.update(saved)
    got = [(lib.name, lib.bundled, [os.path.relpath(d, work) for d in lib.includes()],
            [os.path.relpath(f, work) for f in lib.sources()]) for lib in found]
    expected = [('Declared', False, ['libs/Declared', 'libs/Declared/utility'],
                 ['libs/Declared/utility/u.c']),
                ('Disp', False, ['libs/Disp/src'], ['libs/Disp/src/inner/x.cpp']),
                ('Bus', True, ['arduino/hardware/arduino/avr/libraries/Bus/src'],
                 ['arduino/hardware/arduino/avr/libraries/Bus/src/Bus.cpp'])]
    if got != expected or missing != ['Missing'] or found[1].names() != {'Disp', 'Disp_Lib'}:
        return '{} {}'.format(got, missing)
    return None


def test_optional(work):
    """An optional component only when the diagram or a source of a component that
    is not optional names it; a component with inputEvents."""
    project = os.path.join(work, 'optional')
    hal = os.path.join(project, 'hal')
    write(os.path.join(hal, 'log.c'), 'void log_on(void) {}\n')
    write(os.path.join(hal, 'user.c'), 'void user(void) { log_on(); }\n')
    log = {'optional': True, 'buildFiles': ['log.c'], 'methods': {'log_on': {}}}
    keys = {'optional': True, 'signals': {'KEY': {}}}
    write(os.path.join(hal, PLATFORM + '.json'), json.dumps({'components': {
        'log': log, 'keys': keys}}))
    own = [c.name for c in places.load_platform(PLATFORM, []).components]
    got = [c.name for c in Generator(BASIC, project=project).components]
    if got != own:
        return 'unused optional components: {}'.format(got)
    write(os.path.join(hal, PLATFORM + '.json'), json.dumps({'components': {
        'log': log, 'keys': keys, 'user': {'buildFiles': ['user.c']}}}))
    generator = Generator(BASIC, project=project)
    got = [c.name for c in generator.components]
    if got != own + ['log', 'user'] or 'KEY' in generator.signals:
        return 'a method named by a source: {} {}'.format(got, generator.signals)
    write(os.path.join(hal, 'ArduinoUno.json'), json.dumps({'components': {
        'port': {'optional': True, 'inputEvents': True}}}))
    generator = Generator(BASIC, platform='ArduinoUno', project=project)
    if 'port' not in [c.name for c in generator.components] or \
       any('no component raises' in w for w in generator.warnings):
        return 'the events no component raises: {}'.format(generator.warnings)
    path = os.path.join(hal, 'bad.json')
    write(path, json.dumps({'components': {'k': {'optional': 'yes'}}}))
    return raises(lambda: load_project(path, PLATFORM, []), ManifestError, 'true or false')


def test_uno_modules():
    """The optional Uno modules in a program only when its diagram uses them."""
    def generate(diagram):
        return Generator(os.path.join(GRAPHS, diagram), platform='ArduinoUno')
    cases = [('timer.graphml', ['timer']), ('buttons.graphml', ['timer', 'buttons']),
             ('pins.graphml', ['timer', 'serial', 'pins']), ('basic.graphml', ['timer', 'serial'])]
    for diagram, expected in cases:
        got = [c.name for c in generate(diagram).components]
        if got != expected:
            return '{}: {}'.format(diagram, got)
    if 'BUTTON_A' in generate('timer.graphml').signals:
        return 'a signal of a module left out'
    if any('no component raises' in w for w in generate('basic.graphml').warnings):
        return 'a warning about the events of the serial port'
    return None


def test_parameters(work):
    """The parameters of a component: the fields, the C text of a value."""
    path = os.path.join(work, 'parameters', 'hal', PLATFORM + '.json')

    def load(parameters, warnings=None):
        write(path, json.dumps({'components': {'k': {'parameters': parameters}}}))
        return load_project(path, PLATFORM, [] if warnings is None else warnings)[0].parameters

    warnings = []
    parameters = load({'n': {'macro': 'N', 'type': 'unsigned long', 'default': 7, 'colour': 1},
                       'l': {'macro': 'L', 'type': 'long'}, 'i': {'macro': 'I', 'type': 'int'},
                       'c': {'macro': 'C', 'type': [1, 'two'], 'default': 'two'}}, warnings)
    texts = [parameters['n'].c_text(v) for v in ('7', ' 0x1F ', '7UL', 'F_CPU', '"V 1"',
                                                  'F_CPU / 1000')]
    texts += [parameters['l'].c_text('-3'), parameters['i'].c_text('5')]
    expected = ['7UL', '0x1FUL', '7UL', 'F_CPU', '"V 1"', '(F_CPU / 1000)', '-3L', '5']
    if texts != expected or parameters['c'].choices != ['1', 'two'] or \
       parameters['n'].default != '7' or len(warnings) != 1 or 'colour' not in warnings[0]:
        return '{} {} {}'.format(texts, parameters['c'].choices, warnings)
    for data, words in [({'macro': 'two words'}, 'not a C identifier'),
                        ({'macro': 'M', 'type': 5}, 'a C type or a list'),
                        ({'macro': 'M', 'type': [1, 2], 'default': 3}, 'not one of the values'),
                        ({'macro': 'M', 'default': True}, 'a number or C text'),
                        ({'macro': 'M', 'optional': 'no'}, 'true or false')]:
        problem = raises(lambda d=data: load({'p': d}), ManifestError, words)
        if problem:
            return '{}: {}'.format(data, problem)
    return None


def test_parameter_defaults():
    """Every #ifndef default of a platform header is a parameter of its
    component with the same text; the header includes cyb_config.h."""
    knob = re.compile(r'^#ifndef (CYB_\w+)\n#define \1 (\S+)$', re.M)
    for ident in places.platforms():
        for component in places.load_platform(ident, []).components:
            headers = ''.join(read(f) for f in component.files if f.endswith('.h'))
            knobs = dict(knob.findall(headers))
            declared = {p.macro: p.c_text(p.default) for p in component.parameters.values()}
            if knobs != declared:
                return '{} {}: the headers {}, the parameters {}'.format(ident, component.name,
                                                                        knobs, declared)
            if knobs and '#include "cyb_config.h"' not in headers:
                return '{} {}: no cyb_config.h'.format(ident, component.name)
    return None


def test_components(work):
    """CGML_COMPONENT sets the parameters of a module: cyb_config.h, the
    target, the refusals naming the comment."""
    text = read(BUTTONS)
    uno = text.replace('platformLanguage/ C', 'platform/ ArduinoUno\n\nplatformLanguage/ C')

    def generate(name, diagram, components, **options):
        path = os.path.join(work, name + '.graphml')
        write(path, with_components(diagram, *components))
        options.setdefault('platform', PLATFORM)
        return Generator(path, **options)

    # the value of the diagram, the defaults, a declared module the diagram does not use
    generator = generate('set', text, [('buttons', 'type/ buttons\n\nlongMs/ 500'),
                                       ('serial', 'type/ serial')])
    config = generator.config_header()
    if '#define CYB_BUTTON_LONG_MS 500UL' not in config or \
       '#define CYB_BUTTON_STABLE_MS 20UL' not in config or \
       '/* buttons: CGML_COMPONENT buttons */' not in config or \
       'serial' not in [c.name for c in generator.components]:
        return 'the console: {}\n{}'.format([c.name for c in generator.components], config)
    # an Uno diagram: its parameters on the board, those the console has on the console
    components = [('buttons', 'type/ buttons\n\npinA/ 4\n\nlongMs/ 500'),
                  ('serial', 'type/ serial\n\nbaud/ 9600')]
    board = generate('uno', uno, components, platform='ArduinoUno').config_header()
    console = generate('uno', uno, components).config_header()
    if any(line not in board for line in ('#define CYB_BUTTON_A_PIN 4 ', '#define CYB_BUTTON_B_PIN 3 ',
                                          '#define CYB_SERIAL_BAUD 9600UL',
                                          '#define CYB_BUTTON_LONG_MS 500UL')):
        return 'the board:\n' + board
    if 'CYB_BUTTON_A_PIN' in console or 'CYB_SERIAL_BAUD' in console or \
       '#define CYB_BUTTON_LONG_MS 500UL' not in console:
        return 'the console of the board:\n' + console
    cases = [('retarget', uno, components, {'platform': 'MicrobitV1'},
              "has no parameter 'pinA' on MicrobitV1"),
             ('ident', text, [('keys', 'type/ buttons')], {}, 'the identifier is the type'),
             ('type', text, [('lcd', 'type/ lcd')], {}, 'is not a component of LinuxConsole'),
             ('name', text, [('buttons', 'type/ buttons\n\npinC/ 4')], {},
              "has no parameter 'pinC' on LinuxConsole"),
             ('choice', uno, [('buttons', 'type/ buttons\n\npinA/ 25')], {'platform': 'ArduinoUno'},
              "pinA is '25', not one of 0, 1"),
             ('lines', text, [('buttons', 'type/ buttons\n\nlongMs/ 500\n600')], {},
              'longMs takes one line')]
    for name, diagram, declared, options, words in cases:
        try:
            generate(name, diagram, declared, **options)
        except GeneratorError as e:
            if words not in str(e) or e.element != 'c' + declared[0][0]:
                return '{}: {} (element {})'.format(name, e, e.element)
            continue
        return '{}: not refused'.format(name)
    # a project component: a required parameter, an expression, an optional one left out
    project = os.path.join(work, 'lcd')
    hal = os.path.join(project, 'hal')
    write(os.path.join(hal, 'lcd.h'), '')
    lcd = {'optional': True, 'buildFiles': ['lcd.h'], 'parameters': {
        'address': {'macro': 'LCD_ADDRESS', 'type': 'int'},
        'rows': {'macro': 'LCD_ROWS', 'type': 'unsigned', 'default': 2},
        'speed': {'macro': 'LCD_SPEED', 'optional': True}}}
    write(os.path.join(hal, PLATFORM + '.json'), json.dumps({'components': {'lcd': lcd}}))
    config = generate('lcd', text, [('lcd', 'type/ lcd\n\naddress/ 0x20 + 7')],
                      project=project).config_header()
    if '#define LCD_ADDRESS (0x20 + 7)' not in config or '#define LCD_ROWS 2U' not in config \
       or 'LCD_SPEED' in config:
        return 'the project component:\n' + config
    problem = raises(lambda: generate('lcd', text, [('lcd', 'type/ lcd')], project=project),
                     GeneratorError, "the component 'lcd' needs the parameter 'address'")
    if problem:
        return 'a required parameter: ' + problem
    # a name of both HALs: the declaration sets the project component, the
    # console keeps its buttons, the optional Uno ones stay out
    keys = {'buildFiles': ['lcd.h'], 'signals': {'KEY_OK': {}},
            'parameters': {'pinOk': {'macro': 'BOX_PIN_BUTTON_OK', 'type': 'int'}}}
    for ident in (PLATFORM, 'ArduinoUno'):
        write(os.path.join(hal, ident + '.json'), json.dumps({'components': {'buttons': keys}}))
    declaration = [('buttons', 'type/ buttons\n\npinOk/ 7')]
    generator = generate('keys', text, declaration, project=project)
    config = generator.config_header()
    names = [c.name for c in generator.components]
    if names.count('buttons') != 2 or '#define BOX_PIN_BUTTON_OK 7' not in config or \
       '/* buttons */\n#define CYB_BUTTON_LONG_MS 1500UL' not in config:
        return 'the project buttons on the console: {}\n{}'.format(names, config)
    generator = generate('keys', read(BASIC), declaration, platform='ArduinoUno', project=project)
    if [c.name for c in generator.components].count('buttons') != 1 or \
       any('BUTTON_A' in c.signals for c in generator.components) or \
       'CYB_BUTTON' in generator.config_header():
        return 'the project buttons on the board: {}'.format(
            [c.name for c in generator.components])
    problem = raises(lambda: generate('keys', text, [('buttons', 'type/ buttons\n\nlongMs/ 5')],
                                      project=project), GeneratorError,
                     "has no parameter 'longMs' on LinuxConsole")
    if problem:
        return 'a platform parameter of the project buttons: ' + problem
    lcd['parameters']['rows']['macro'] = 'CYB_TICK_MS'
    write(os.path.join(hal, PLATFORM + '.json'), json.dumps({'components': {'lcd': lcd}}))
    return raises(lambda: generate('lcd', text, [('lcd', 'type/ lcd\n\naddress/ 1')],
                                   project=project), GeneratorError, 'CYB_TICK_MS is defined by')


def new_project(argv, path=None):
    """The exit code and the output of hsmc-new, PATH replaced when given."""
    out, err = io.StringIO(), io.StringIO()
    saved = os.environ.get('PATH', '')
    os.environ['PATH'] = saved if path is None else path
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = projects.run(argv)
    finally:
        os.environ['PATH'] = saved
    return code, out.getvalue() + err.getvalue()


def test_new_project(work):
    folder = os.path.join(work, 'projects')
    for ident in places.platforms():
        name = 'p' + ident
        diagram, notice = projects.create(folder, name, ident)
        if diagram != os.path.join(folder, name, name + '.graphml'):
            return 'the diagram {}'.format(diagram)
        machines = hsmd.reader.load(diagram)
        initial = machines[0].root.initial
        if len(machines) != 1 or machines[0].name != name or \
           [r.target.name for r in initial.reactions] != ['State']:
            return 'the machine of {}'.format(ident)
        if gencode.read_meta(diagram) != (ident, 'C'):
            return 'the meta of {}: {}'.format(ident, gencode.read_meta(diagram))
        sections = conventions.sections(machines)
        if sections.get(conventions.SECTION_INIT) != []:
            return 'the Global Initialization of {}: {}'.format(ident, sections)
        generator = Generator(diagram)
        generator.machine_code()
        if generator.warnings:
            return 'the warnings of {}: {}'.format(ident, generator.warnings)
        with open(os.path.join(folder, name, '.gitignore'), encoding='utf-8') as f:
            if f.read() != 'build/\narduino/\n':
                return 'the .gitignore'
        git = shutil.which('git') is not None
        if os.path.isdir(os.path.join(folder, name, '.git')) != git or ('initialized' in notice) != git:
            return 'the repository of {}: {}'.format(ident, notice)
    # no git: a notice, the project made
    opened = os.path.join(work, 'open.txt')
    code, text = new_project(['--platform', 'LinuxConsole', '--open', opened, folder, 'nogit'],
                             path=os.path.join(work, 'nowhere'))
    with open(opened, encoding='utf-8') as f:
        listed = f.read()
    if code != 0 or 'git is not found' not in text or \
       os.path.exists(os.path.join(folder, 'nogit', '.git')) or \
       listed != os.path.join(folder, 'nogit', 'nogit.graphml') + '\n':
        return 'without git: exit {}, {}, {!r}'.format(code, text, listed)
    # the refusals write nothing
    os.makedirs(os.path.join(folder, 'empty'))
    write(os.path.join(folder, 'taken', 'file'), 'x')
    for argv, words in [([folder, 'a/b'], 'holds one of'), ([folder, '..'], 'not a folder name'),
                        ([folder, ' '], 'is empty'), ([folder, 'taken'], 'not an empty folder'),
                        (['--platform', 'Nope', folder, 'np'], "unknown platform 'Nope'")]:
        before = sorted(os.listdir(folder))
        code, text = new_project(argv)
        if code != 1 or words not in text or sorted(os.listdir(folder)) != before:
            return '{}: exit {}, {}'.format(argv, code, text)
    # an empty folder is taken
    code, text = new_project(['--platform', 'LinuxConsole', folder, 'empty'])
    if code != 0 or not os.path.isfile(os.path.join(folder, 'empty', 'empty.graphml')):
        return 'the empty folder: exit {}, {}'.format(code, text)
    return None


def main():
    work = tempfile.mkdtemp(prefix='hsmc-unit-')
    failed = 0
    try:
        for name, case in [('fill', test_fill), ('project', lambda: test_project(work)),
                           ('duplicate signal', lambda: test_duplicate_signal(work)),
                           ('platform', lambda: test_platform(work)),
                           ('drive', lambda: test_drive(work)),
                           ('drive upload', lambda: test_drive_upload(work)),
                           ('run platform', lambda: test_run_platform(work)),
                           ('glyphs', test_glyphs),
                           ('font', lambda: test_font(work)),
                           ('display literals', lambda: test_display_literals(work)),
                           ('notices', lambda: test_notices(work)),
                           ('never taken', lambda: test_never_taken(work)), ('names', test_names),
                           ('libraries', lambda: test_libraries(work)),
                           ('optional', lambda: test_optional(work)),
                           ('uno modules', test_uno_modules),
                           ('parameters', lambda: test_parameters(work)),
                           ('parameter defaults', test_parameter_defaults),
                           ('components', lambda: test_components(work)),
                           ('new project', lambda: test_new_project(work))]:
            problem = case()
            if problem:
                print('FAIL {}: {}'.format(name, problem))
                failed += 1
            else:
                print('ok   {}'.format(name))
    finally:
        shutil.rmtree(work)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
