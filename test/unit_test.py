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
from hsmc import manifest  # pylint: disable=wrong-import-order
from hsmc import microbit  # pylint: disable=wrong-import-order
from hsmc import platform as places  # pylint: disable=wrong-import-order
from hsmc import project as projects  # pylint: disable=wrong-import-order
from hsmc.findings import generator_findings  # pylint: disable=wrong-import-order
from hsmc.gencode import Generator, GeneratorError, fill  # pylint: disable=wrong-import-order
from hsmc.manifest import ManifestError, Platform, Toolchain, load_project  # pylint: disable=wrong-import-order

REPOSITORY = os.path.dirname(testenv.TEST_DIR)
GRAPHS = os.path.join(testenv.TEST_DIR, 'graphs')
EXAMPLES = os.path.join(testenv.TEST_DIR, '..', 'examples')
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


def wiring_cases(hal, project):
    """The ports of a pin, the values the wiring gives; their form."""
    path = os.path.join(hal, 'wiring.json')
    parameters = {'pin': {'type': 'int', 'port': ['a', 'k']},
                  'low': {'type': [0, 1], 'default': 0,
                          'wiring': [{'pin': 'a', 'value': 0}, {'pin': 'k', 'value': 1}]}}
    project = dict(project, drivers={'lamp': {'parameters': parameters}})
    write(path, json.dumps(project))
    got = load_project(path, PLATFORM, [])[1][0].parameters
    if got['pin'].ports != ['a', 'k'] or got['low'].ports != [] or got['pin'].wiring != [] or \
       got['low'].wiring != [('0', {'pin': 'a'}), ('1', {'pin': 'k'})]:
        return 'the wiring: {} {}'.format(got['pin'].ports, got['low'].wiring)
    for wrong, words in [({'port': 1}, 'the name of a port or a list'),
                         ({'port': []}, 'the name of a port or a list'),
                         ({'wiring': {}}, 'a list of rows'),
                         ({'wiring': [1]}, 'row 1: an object'),
                         ({'wiring': [{'pin': 'a'}]}, 'row 1: no value'),
                         ({'wiring': [{'value': 0}]}, 'no condition (pin, power, ground)'),
                         ({'wiring': [{'pin': 'a', 'value': 0}, {'pin': 2, 'value': 1}]},
                          'row 2, pin: the name of a port'),
                         ({'type': [0, 1], 'wiring': [{'pin': 'a', 'value': 2}]},
                          'the value 2 is not one of')]:
        project['drivers'] = {'lamp': {'parameters': {'low': wrong}}}
        write(path, json.dumps(project))
        problem = raises(lambda: load_project(path, PLATFORM, []), ManifestError, words)
        if problem:
            return '{}: {}'.format(wrong, problem)
    return None


def test_project(work):
    warnings = []
    hal = os.path.join(work, 'hal')
    write(os.path.join(hal, 'a.h'), '')
    good = {'platform': PLATFORM, 'components': {'keys': {
        'importFiles': ['a.h'], 'buildFiles': ['a.h'], 'signals': {'KEY': {}},
        'img': 'icon.png', 'constructorParameters': {}, 'colour': 'red'}}}
    write(os.path.join(hal, 'good.json'), json.dumps(good))
    components, drivers = load_project(os.path.join(hal, 'good.json'), PLATFORM, warnings)
    if [c.signals for c in components] != [['KEY']] or drivers or len(warnings) != 1 \
       or 'colour' not in warnings[0]:
        return '{} {}'.format([c.signals for c in components], warnings)
    good['drivers'] = {'bell': {
        'buildFiles': ['a.h'], 'config': 'Bell', 'events': {'RANG': {}},
        'parameters': {'pin': {'type': 'int', 'port': '1'}},
        'methods': {'ring': {'parameters': [{'name': 'ms', 'type': 'int'}],
                             'call': 'bell_ring(${index}, ms)'}}}}
    write(os.path.join(hal, 'good.json'), json.dumps(good))
    _, drivers = load_project(os.path.join(hal, 'good.json'), PLATFORM, [])
    bell = drivers[0] if drivers else None
    if bell is None or bell.c_name != 'bell' or bell.events != ['RANG'] or \
       [(m.name, m.returns, m.parameters) for m in bell.methods] != [('ring', 'void',
                                                                      [('ms', 'int')])]:
        return 'the driver: {}'.format(vars(bell) if bell else None)
    problem = wiring_cases(hal, good)
    if problem:
        return problem
    bad_driver = {'config': 'B', 'events': {'pin': {}}, 'parameters': {'pin': {'type': 'int'}}}
    cases = [({'components': {'k': {'buildFiles': ['none.c']}}}, 'no file'),
             ({'drivers': {'b': dict(bad_driver)}}, 'pin'),
             ({'drivers': {'b': {'methods': {'m': {}}}}}, 'call'),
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


def test_platform_names(work):
    """The names of the HAL for the checks of the editor: read, a wrong one refused."""
    for ident in ('ArduinoUno', 'LinuxConsole', 'MicrobitV1'):
        names = places.load_platform(ident, []).names
        if 'CYB_*' not in names or '*_SIG' not in names:
            return '{}: the names {}'.format(ident, names)
    for value, words in [('"CYB_*"', 'list of strings'), ('["CYB*_X"]', 'no identifier'),
                         ('["*"]', 'no identifier')]:
        directory = os.path.join(work, 'names')
        write(os.path.join(directory, 'platform.json'), '{{"id": "names", "names": {}}}'.format(value))
        problem = raises(lambda d=directory: Platform(d, []), ManifestError, words)
        if problem:
            return '{}: {}'.format(value, problem)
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


def test_volumes(work):
    """The drive of macOS and of Windows, which have no mounts file."""
    board = places.load_platform('MicrobitV1', []).drive
    root = os.path.join(work, 'Volumes')
    for name in ('MICROBIT', 'MICROBIT 1', 'MICROBIT copy', 'USB'):
        os.makedirs(os.path.join(root, name))
    expected = [os.path.join(root, name) for name in ('MICROBIT', 'MICROBIT 1')]
    if drive.volumes(board, 'Darwin', root) != expected or \
       drive.volumes(board, 'Darwin', os.path.join(root, 'none')) != []:
        return 'macOS: {}'.format(drive.volumes(board, 'Darwin', root))
    letters = drive.volumes(board, 'Windows')
    if letters[0] != 'D:/' or letters[-1] != 'Z:/':
        return 'Windows: {}'.format(letters)
    write(os.path.join(root, 'MICROBIT', 'DETAILS.TXT'), 'DAPLink')
    saved = drive.volumes
    drive.volumes = lambda d: saved(d, 'Darwin', root)
    try:
        found = drive.find(board, None, os.path.join(work, 'no mounts'), work)
    finally:
        drive.volumes = saved
    return None if found == expected[0] else 'the drive: {}'.format(found)


def test_install_hint():
    """The install hint of a toolchain: a text, a text by system."""
    hints = {'linux': 'apt', 'macos': 'brew'}
    for value, system, expected in [('text', 'Windows', 'text'), (hints, 'Linux', 'apt'),
                                    (hints, 'Darwin', 'brew'), (hints, 'Windows', ''),
                                    (hints, 'FreeBSD', 'apt')]:
        got = manifest._hint({'install': value}, 'install', 'x', system)  # pylint: disable=protected-access
        if got != expected:
            return '{} on {}: {}'.format(value, system, got)
    for wrong in (1, {'beos': 'x'}, {'linux': 1}):
        problem = raises(lambda v=wrong: Toolchain({'id': 'a', 'install': v}, '', 'x', []),
                         ManifestError, 'a text by system (linux, windows, macos)')
        if problem:
            return problem
    # every platform tells what to install on every system that can have it
    for ident in places.platforms():
        with open(os.path.join(REPOSITORY, 'platforms', ident, 'platform.json'),
                  encoding='utf-8') as source:
            first = json.load(source)['toolchains'][0]
        for system in ('Linux', 'Windows', 'Darwin'):
            if not manifest._hint(first, 'install', ident, system):  # pylint: disable=protected-access
                return 'no hint of {} on {}'.format(ident, system)
    return None


def test_executable(work):
    """A built program: its .exe on Windows only, when there is one."""
    program = os.path.join(work, 'exe', 'blink')
    write(program + '.exe', '')
    for argv, system, expected in [([program, '--session'], 'Windows', [program + '.exe', '--session']),
                                   ([program], 'Linux', [program]),
                                   (['make', '-s'], 'Windows', ['make', '-s']),
                                   ([program + '2'], 'Windows', [program + '2'])]:
        got = places.executable(argv, system)
        if got != expected:
            return '{} on {}: {}'.format(argv, system, got)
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
    found = microbit.literals('display.show(".#.#." \n "\x23#\043#." , 1); display.image_of(x);',
                              display['pictures'])
    if found != [('display.show', b'.#.#.####.')]:
        return 'the literals: {}'.format(found)
    text = ('display.show("#####" "#####");\ndisplay.show(".#.#. ##### ##### .###. '
            '..x..");\ndisplay.scroll("Привет ♥ €", 0); display.symbol("\\xE2\\x99");'
            '\ndisplay.animate(frames, 50);')
    problems = microbit.check(text, display, font)
    expected = ['display.show: 10 pixels, 25 expected',
                "display.show: 'x' not a pixel (# or .)",
                'display.show: 24 pixels, 25 expected',
                "display.scroll: no glyph for '€' (U+20AC)",
                'display.symbol: the text is not UTF-8']
    if problems != expected:
        return 'the problems: {}'.format(problems)
    with open(os.path.join(testenv.TEST_DIR, 'microbit', 'display.graphml'),
              encoding='utf-8') as source:
        diagram = source.read()
    path = os.path.join(work, 'glyph.graphml')
    write(path, diagram.replace('display.symbol("i");', 'display.symbol("€");'))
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
    is not optional names it; a component with inputEvents when declared."""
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
    write(os.path.join(hal, PLATFORM + '.json'), json.dumps({'components': {
        'port': {'optional': True, 'inputEvents': True}}}))
    if 'port' in [c.name for c in Generator(BASIC, project=project).components]:
        return 'an undeclared reader of the events typed in'
    path = os.path.join(work, 'port.graphml')
    write(path, read(BASIC).replace('CGML_COMPONENT serial', 'CGML_COMPONENT port').replace(
        'type/ serial', 'type/ port'))
    generator = Generator(path, project=project)
    if 'port' not in [c.name for c in generator.components] or 'GO' not in generator.signals:
        return 'the declared reader: {} {}'.format(generator.signals, generator.warnings)
    path = os.path.join(hal, 'bad.json')
    write(path, json.dumps({'components': {'k': {'optional': 'yes'}}}))
    return raises(lambda: load_project(path, PLATFORM, []), ManifestError, 'true or false')


def test_microbit_modules(work):
    """The settings of the radio, the random numbers of 0.15 moved to rng (D42)."""
    text = read(os.path.join(EXAMPLES, 'microbit', 'radio.graphml'))

    def generate(name, old, new):
        path = os.path.join(work, name + '.graphml')
        if old not in text:
            raise AssertionError(old)
        write(path, text.replace(old, new))
        return Generator(path)

    config = generate('radio', 'group/ 1', 'group/ 7\n\npower/ 3').config_header()
    if '#define CYB_RADIO_GROUP 7 ' not in config or \
       '#define CYB_RADIO_POWER 3 ' not in config:
        return 'the settings of the radio:\n' + config
    return raises(lambda: generate('power', 'group/ 1', 'power/ 9'), GeneratorError,
                  "power is '9', not one of 0, 1") or \
        raises(lambda: generate('random', 'rng.range(', 'sensors.random('), GeneratorError,
               'sensors.random is gone: rng.range(min, max)')


def test_objects(work):
    """The modules as objects over the C of the HAL, an optional module used by its object or
    its C, a timer part, the names of 0.14 gone, a part named as a module refused (D38)."""
    text = read(os.path.join(GRAPHS, 'timer.graphml'))
    elapsed = 'printf("elapsed at %lu\\n", clock.now());'

    def generate(name, diagram):
        path = os.path.join(work, name + '.graphml')
        write(path, diagram)
        return Generator(path, platform='ArduinoUno')

    generator = generate('objects', text)
    header = generator.parts_header()
    if [c.name for c in generator.components] != ['clock'] or \
       '} clock = {clock_now};' not in header or '#include "cyb_clock.h"' not in header:
        return 'the module objects:\n' + header
    if '} timer = {timer_start, timer_every, timer_stop, timer_left};' not in header or \
       'cyb_timer_every(0, ms);' not in header or \
       '{.ELAPSED = timer_ELAPSED_SIG},' not in generator.parts_source():
        return 'the timer part:\n' + header
    for name, code in [('object', 'serial.println("x");'), ('c', 'hal_println("x");')]:
        if 'serial' not in [c.name for c in generate(name, text.replace(elapsed, code)).components]:
            return 'the serial port used by ' + code
    for name, old, new, words in [
            ('gone event', 'timer.ELAPSED/', 'TIMER_ELAPSED/',
             'TIMER_ELAPSED is gone: a timer part: CGML_COMPONENT timer, type/ timer; '
             'timer.ELAPSED'),
            ('gone call', 'timer.start(2500);', 'hal_timer_start(2500);',
             'hal_timer_start is gone: a timer part'),
            ('gone parameter', 'type/ timer</data>', 'type/ timer\n\ntickMs/ 50</data>',
             "the component 'timer': tickMs is gone: of clock"),
            ('module name', 'CGML_COMPONENT timer</data>', 'CGML_COMPONENT clock</data>',
             "the component 'clock': 'clock' is the name of a module of ArduinoUno")]:
        problem = raises(lambda o=old, n=new, k=name: generate(k.replace(' ', '_'), text.replace(o, n)),
                         GeneratorError, words)
        if problem:
            return '{}: {}'.format(name, problem)
    return None


def test_typed_events(work):
    """An event nothing raises refuses the diagram, the nearest event named; events/ of a
    module with inputEvents lists the events typed in (D37)."""
    text = read(BASIC)
    listed = 'events/ GO TICK RESET STOP'

    def generate(name, diagram, **options):
        path = os.path.join(work, name + '.graphml')
        write(path, diagram)
        return Generator(path, **options)

    generator = generate('typed', text)
    if generator.signals[-4:] != ['GO', 'TICK', 'RESET', 'STOP'] or generator.warnings:
        return 'the events typed in: {} {}'.format(generator.signals, generator.warnings)
    problem = raises(lambda: generate('misspelt', text.replace('TICK [else]/', 'TIME_TIK [else]/')),
                     GeneratorError, "TIME_TIK [else] -> 'Idle': no component raises the event: "
                     "TIME_TICK?; one typed in is listed in events/ of serial")
    if problem:
        return 'misspelt: ' + problem
    if 'no transition waits for' not in ' '.join(
            generate('unused', text.replace(listed, listed + ' EXTRA')).warnings):
        return 'an event listed, not waited for'
    uno = text.replace('platform/ LinuxConsole', 'platform/ ArduinoUno')
    if 'GO' not in generate('uno', uno, platform=PLATFORM).signals or \
       'serial' not in [c.name for c in generate('uno', uno).components]:
        return 'the events of an Uno diagram on its console'
    for name, diagram, words in [
            ('clock', text.replace('CGML_COMPONENT serial', 'CGML_COMPONENT clock').replace(
                'type/ serial', 'type/ clock'), "'clock' reads no events: events/ of serial"),
            ('raised', text.replace(listed, listed + ' TIME_TICK'),
             "the event 'TIME_TICK' is raised by clock"),
            ('twice', text.replace(listed, listed + ', GO'), "the event 'GO' is listed twice"),
            ('dotted', text.replace(listed, listed + ' ok.CLICK'),
             "the event 'ok.CLICK' is not a C identifier"),
            ('console', text.replace('CGML_COMPONENT serial', 'CGML_COMPONENT console').replace(
                'type/ serial', 'type/ console'), "'console' reads no events: events/ of serial")]:
        problem = raises(lambda n=name, d=diagram: generate(n, d), GeneratorError, words)
        if problem:
            return '{}: {}'.format(name, problem)
    return None


def test_aliases(work):
    """CGML_COMPONENT aliases: the triggers read as the events they name, the input takes the
    aliases, an unused one is a warning and brings nothing in, the refusals (D41)."""
    text = read(os.path.join(GRAPHS, 'timer.graphml')).replace('timer.ELAPSED/', 'MEASURE/')
    own = read(os.path.join(GRAPHS, 'aliases.graphml'))

    def generate(name, records, diagram=text):
        path = os.path.join(work, 'alias_' + name + '.graphml')
        write(path, with_components(diagram, ('aliases', 'type/ aliases\n\n' + records)))
        return Generator(path, platform='ArduinoUno')

    generator = generate('used', 'MEASURE/ timer.ELAPSED')
    plain = os.path.join(work, 'alias_plain.graphml')
    write(plain, text.replace('MEASURE/', 'timer.ELAPSED/'))
    plain = Generator(plain, platform='ArduinoUno')
    code = generator.machine_code()
    if generator.signals != plain.signals or 'MEASURE' in generator.header() or \
       '{"MEASURE", timer_ELAPSED_SIG},' not in code or 'signal_aliases' in plain.machine_code() or \
       generator.event_names() != plain.signals + ['MEASURE'] or generator.warnings:
        return 'an alias: {} {}\n{}'.format(generator.event_names(), generator.warnings, code)
    generator = generate('unused', 'MEASURE/ timer.ELAPSED\n\nPRINT/ serial.DONE')
    if "no transition uses the alias 'PRINT'" not in ' '.join(generator.warnings) or \
       'serial' in [c.name for c in generator.components] or 'PRINT' in generator.machine_code() or \
       generator.warnings[0].element != 'caliases':
        return 'an unused alias: {}'.format(generator.warnings)
    where = "the component 'aliases': "
    cases = [('name', 'go.NOW/ timer.ELAPSED', where + "'go.NOW' is not a C identifier"),
             ('platform', 'TIME_TICK_1S/ timer.ELAPSED', where + "'TIME_TICK_1S' is an event of clock"),
             ('reserved', 'ANY/ timer.ELAPSED', where + "the event name 'ANY' is reserved"),
             ('empty', 'MEASURE/', where + 'MEASURE takes one event'),
             ('several', 'MEASURE/ timer.ELAPSED TIME_TICK', where + 'MEASURE takes one event'),
             ('alias', 'MEASURE/ TICK\n\nTICK/ timer.ELAPSED',
              where + "MEASURE is the alias of an alias, 'TICK'")]
    for name, records, words in cases:
        try:
            generate(name, records)
        except GeneratorError as e:
            if words not in str(e) or e.element != 'caliases':
                return '{}: {} (element {})'.format(name, e, e.element)
            continue
        return '{}: not refused'.format(name)
    for name, event, words in [
            ('unraised', 'TIME_TICK_1Z', "MEASURE -> 'Done': the alias MEASURE of TIME_TICK_1Z: no "
                                         "component raises the event: TIME_TICK_1S?"),
            ('instance', 'timer.DONE', "the alias MEASURE of timer.DONE: the instance 'timer' (timer) "
                                       "has no event 'DONE'"),
            ('gone', 'TIMER_ELAPSED', 'the alias MEASURE of TIMER_ELAPSED: TIMER_ELAPSED is gone')]:
        problem = raises(lambda n=name, e=event: generate(n, 'MEASURE/ ' + e), GeneratorError, words)
        if problem:
            return '{}: {}'.format(name, problem)
    path = os.path.join(work, 'alias_listed.graphml')
    write(path, own.replace('HALT/ STOP', 'STOP/ timer.ELAPSED'))
    problem = raises(lambda: Generator(path), GeneratorError,
                     where + "'STOP' is listed in events/ of 'serial'")
    return 'listed: ' + problem if problem else None


def test_uno_modules():
    """The optional Uno modules in a program only when its diagram uses them."""
    def generate(diagram):
        return Generator(os.path.join(GRAPHS, diagram), platform='ArduinoUno')
    cases = [('timer.graphml', ['clock'], ['timer']),
             ('buttons.graphml', ['clock', 'pins'], ['buttonA', 'buttonB', 'lamp']),
             ('pins.graphml', ['clock', 'serial', 'pins'], []),
             ('basic.graphml', ['clock', 'serial'], [])]
    for diagram, expected, instances in cases:
        generator = generate(diagram)
        got = [c.name for c in generator.components]
        if got != expected or [i.id for i in generator.instances] != instances:
            return '{}: {} {}'.format(diagram, got, [i.id for i in generator.instances])
    if any('_SIG' in s or '.' in s for s in generate('basic.graphml').signals):
        return 'an event of an instance left out'
    if any('no component raises' in w for w in generate('basic.graphml').warnings):
        return 'a warning about the events of the serial port'
    return None


def test_parameters(work):
    """The parameters of a component: the fields, the C text of a value."""
    path = os.path.join(work, 'parameters', 'hal', PLATFORM + '.json')

    def load(parameters, warnings=None):
        write(path, json.dumps({'components': {'k': {'parameters': parameters}}}))
        return load_project(path, PLATFORM, [] if warnings is None else warnings)[0][0].parameters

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
    """CGML_COMPONENT sets the parameters of a module (cyb_config.h), declares
    an instance of a driver (cyb_parts.h/.c) and the program constants; the
    refusals name the comment."""
    text = read(BUTTONS)
    uno = text.replace('platformLanguage/ C', 'platform/ ArduinoUno\n\nplatformLanguage/ C')

    def generate(name, diagram, components, **options):
        path = os.path.join(work, name + '.graphml')
        write(path, with_components(diagram, *components))
        options.setdefault('platform', PLATFORM)
        return Generator(path, **options)

    # a module value, the defaults, a declared module the diagram does not use, the constants
    generator = generate('set', text, [('clock', 'type/ clock\n\ntickMs/ 500'),
                                       ('serial', 'type/ serial'),
                                       ('constants', 'type/ constants\n\nK_UV/ 4883L\n\nN/ 3')])
    config = generator.config_header()
    parts = generator.parts_source()
    if '#define CYB_TICK_MS 500UL' not in config or \
       '/* clock: CGML_COMPONENT clock */' not in config or \
       '#define K_UV 4883L' not in config or '#define N 3' not in config or \
       'serial' not in [c.name for c in generator.components] or \
       '/* buttonA (button): The button A */' not in parts or \
       '.pin = 3, .longMs = 1000UL, .stableMs = 20UL, .activeHigh = 0' not in parts or \
       'const char *const cyb_led_ids[] = {"lamp"};' not in parts or \
       'cyb_button_input(1, value);' not in parts:
        return 'the console: {}\n{}\n{}'.format([c.name for c in generator.components], config,
                                                parts)
    header = generator.parts_header()
    if 'static inline int buttonA_pressed(void)' not in header or \
       'static inline void lamp_set(int value)' not in header or \
       '} lamp = {lamp_on, lamp_off, lamp_toggle, lamp_set};' not in header or \
       'buttonA_CLICK_SIG' not in generator.header():
        return 'the methods:\n' + header
    # an Uno diagram: its parameters on the board, those the console has on the console
    components = [('serial', 'type/ serial\n\nbaud/ 9600'),
                  ('display', 'type/ lcd1602-i2c\n\naddress/ 0x3F')]
    board = generate('uno', uno, components, platform='ArduinoUno')
    console = generate('uno', uno, components)
    if '#define CYB_SERIAL_BAUD 9600UL' not in board.config_header() or \
       'CYB_SERIAL_BAUD' in console.config_header() or \
       '{.address = 0x3F},' not in console.parts_source() or \
       'LCD_I2C' not in board.libraries():
        return 'the board:\n{}\n{}'.format(board.config_header(), console.config_header())
    # the built-ins: only when used; the platform gives their values
    led13 = uno.replace('lamp.toggle();', 'lamp.toggle();\nled13.toggle();')
    if Generator(BASIC, platform='ArduinoUno').instances or \
       [(i.id, i.value('pin')) for i in generate('led13', led13.replace('pin/ 13', 'pin/ 12'), [],
                                                 platform='ArduinoUno').instances][-1] != \
       ('led13', '13'):
        return 'the built-in led13'
    micro = text.replace('\n\npin/ 2', '').replace('\n\npin/ 3', '')
    generator = generate('micro', micro, [], platform='MicrobitV1')
    if [(i.id, i.value('pin')) for i in generator.instances] != \
       [('buttonA', '5'), ('buttonB', '11'), ('lamp', '13')] or \
       [i.value('longMs') for i in generator.instances[:2]] != ['1500', '1000']:
        return 'the declared built-ins: {}'.format([(i.id, i.value('pin'))
                                                    for i in generator.instances])
    cases = [('retarget', read(BASIC), [('display', 'type/ lcd1602-i2c')], {'platform': 'MicrobitV1'},
              "'lcd1602-i2c' is neither a component nor a driver of MicrobitV1"),
             ('ident', text, [('keys', 'type/ clock')], {}, 'the identifier is the type'),
             ('type', text, [('lcd', 'type/ lcd')], {},
              "'lcd' is neither a component nor a driver of LinuxConsole"),
             ('name', text, [('ok', 'type/ button\n\npin/ 7\n\npinC/ 4')], {},
              "has no parameter 'pinC' on LinuxConsole"),
             ('choice', uno, [('ok', 'type/ button\n\npin/ 25')], {'platform': 'ArduinoUno'},
              "pin is '25', not one of 0, 1"),
             ('lines', text, [('ok', 'type/ button\n\npin/ 7\n\nlongMs/ 500\n600')], {},
              'longMs takes one line'),
             ('required', text, [('ok', 'type/ button')], {},
              "the component 'ok' needs the parameter 'pin'"),
             ('pin', text, [('ok', 'type/ button\n\npin/ 2')], {},
              "the components 'buttonA' and 'ok' have the same pin 2"),
             ('given', text, [], {'platform': 'MicrobitV1'},
              "the component 'buttonA': pin is given by the platform"),
             ('kind', read(BASIC), [('buttonA', 'type/ led\n\npin/ 4')],
              {'platform': 'MicrobitV1'}, "'buttonA' is the built-in button of MicrobitV1"),
             ('led13', led13, [], {'platform': 'ArduinoUno'},
              "the components 'lamp' and 'led13' have the same pin 13"),
             ('constant', text, [('constants', 'type/ constants\n\nCYB_TICK_MS/ 5')], {},
              'the constant CYB_TICK_MS is a macro of'),
             ('id', text, [('values', 'type/ constants')], {}, 'the identifier is the type')]
    for name, diagram, declared, options, words in cases:
        try:
            generate(name, diagram, declared, **options)
        except GeneratorError as e:
            element = 'c' + declared[-1][0] if declared else e.element
            if words not in str(e) or e.element != element:
                return '{}: {} (element {})'.format(name, e, e.element)
            continue
        return '{}: not refused'.format(name)
    problem = raises(lambda: generate('event', text.replace('buttonA.UP/', 'buttonA.PRESS/'), []),
                     GeneratorError, "the instance 'buttonA' (button) has no event 'PRESS'")
    if problem:
        return 'an unknown event: ' + problem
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
    # a project driver beside the platform ones; a project driver of a platform name replaces it
    write(os.path.join(hal, 'bell.c'), '')
    bell = {'importFiles': ['lcd.h'], 'buildFiles': ['lcd.h', 'bell.c'], 'config': 'Bell',
            'parameters': {'pin': {'type': 'int', 'port': '1'}},
            'methods': {'ring': {'parameters': [{'name': 'ms', 'type': 'int'}],
                                 'call': 'bell_ring(${pin}, ms)'}}}
    led = dict(bell, config='MyLed')
    write(os.path.join(hal, PLATFORM + '.json'), json.dumps({'drivers': {'bell': bell,
                                                                         'led': led}}))
    # the object of an instance the diagram does not call: a component of the project may
    generator = generate('bell', text.replace('lamp.toggle();', 'lamp.ring(5);'),
                         [('door', 'type/ bell\n\npin/ 9')], project=project)
    header = generator.parts_header()
    written = [os.path.basename(f) for f in generator.write(os.path.join(work, 'bell'))]
    if 'static inline void door_ring(int ms)' not in header or 'bell_ring(9, ms);' not in header \
       or header.count('#include "lcd.h"') != 1 or 'bell_ring(13, ms);' not in header \
       or 'const MyLed cyb_led_config[] = {' not in generator.parts_source() or \
       'bell.c' not in written or 'cyb_led.c' in written:
        return 'the project drivers:\n{}\n{}'.format(header, generator.parts_source())
    lcd['parameters']['rows']['macro'] = 'CYB_TICK_MS'
    write(os.path.join(hal, PLATFORM + '.json'), json.dumps({'components': {'lcd': lcd}}))
    return raises(lambda: generate('lcd', text, [('lcd', 'type/ lcd\n\naddress/ 1')],
                                   project=project), GeneratorError, 'CYB_TICK_MS is defined by')


def test_pad_events(work):
    """An event of the pins module whose pin is a port of the board: refused (D43)."""
    text = read(BASIC).replace('TICK [', 'PIN0_DOWN [')

    def generate(name, *components):
        path = os.path.join(work, name + '.graphml')
        write(path, with_components(text, *components))
        return Generator(path, platform='MicrobitV1')

    if 'PIN0_DOWN' not in generate('pads', ('pad', 'type/ touch-in\n\npin/ 1')).triggers:
        return 'the event of a free pad'
    for name, body, words in (
            ('pad', 'type/ touch-in\n\npin/ 0', "the pin 0 is of 'pad': pad.DOWN, pad.UP"),
            ('relay', 'type/ digital-out\n\npin/ 0', "the pin 0 is of 'relay'")):
        problem = raises(lambda n=name, b=body: generate(n, (n, b)), GeneratorError,
                         'PIN0_DOWN is not raised: ' + words)
        if problem:
            return '{}: {}'.format(name, problem)
    return None


def test_ports(work):
    """The ports of the board: the pins of their capability, one a pin, beside a
    device with a warning, the limit of the driver; the fields of a description."""
    text = read(BUTTONS).replace('lamp.toggle();', 'lamp.toggle();\nglow.write(300);')

    def generate(name, *components, platform='ArduinoUno'):
        path = os.path.join(work, name + '.graphml')
        write(path, with_components(read(BASIC) if platform == 'MicrobitV1' else text,
                                    *components))
        return Generator(path, platform=platform)

    generator = generate('mixed', ('glow', 'type/ pwm-out\n\npin/ 3'))
    shared = [w for w in generator.warnings if 'use one pin 3' in w]
    if len(shared) != 1 or "'buttonB' and 'glow'" not in shared[0] or \
       shared[0].element != 'cglow':
        return 'a device and a port on one pin: {}'.format(generator.warnings)
    header = generator.parts_header()
    if 'hal_pin_analog_write(3, value);' not in header or \
       [c.name for c in generator.components] != ['clock', 'pins']:
        return 'the port:\n' + header
    pwm = [('p{}'.format(pin), 'type/ pwm-out\n\npin/ {}'.format(pin)) for pin in range(4)]
    if generate('three', *pwm[:3], platform='MicrobitV1').warnings:
        return 'three PWM outputs of the micro:bit'
    cases = [('capability', [('glow', 'type/ pwm-out\n\npin/ 7')], {},
              "pin is '7', not one of 3, 5, 6, 9, 10, 11"),
             ('analog', [('glow', 'type/ analog-in\n\npin/ 1')], {}, "pin is '1', not one of 14"),
             ('two', [('glow', 'type/ pwm-out\n\npin/ 9'), ('gate', 'type/ digital-out\n\npin/ 9')],
              {}, "the components 'glow' and 'gate' have the same pin 9"),
             ('pull', [('glow', 'type/ digital-in\n\npin/ 9\n\npull/ CYB_PULL_DOWN')], {},
              "pull is 'CYB_PULL_DOWN', not one of CYB_PULL_NONE, CYB_PULL_UP"),
             ('limit', pwm, {'platform': 'MicrobitV1'},
              "'pwm-out' has at most 3 instances on MicrobitV1: p0, p1, p2, p3"),
             ('group', pwm[:3] + [('arm', 'type/ servo-out\n\npin/ 8')], {'platform': 'MicrobitV1'},
              "'pwm-out', 'servo-out' have at most 3 instances together on MicrobitV1: p0, p1, "
              "p2, arm"),
             ('touch', [('pad', 'type/ touch-in\n\npin/ 3')], {'platform': 'MicrobitV1'},
              "pin is '3', not one of 0, 1, 2"),
             ('tones', [('a', 'type/ tone-out\n\npin/ 0'), ('b', 'type/ tone-out\n\npin/ 1')],
              {'platform': 'MicrobitV1'}, "'tone-out' has at most 1 instances on MicrobitV1: a, b")]
    for name, declared, options, words in cases:
        try:
            generate(name, *declared, **options)
        except GeneratorError as e:
            if words not in str(e) or e.element != 'c' + declared[-1][0]:
                return '{}: {} (element {})'.format(name, e, e.element)
            continue
        return '{}: not refused'.format(name)
    # the fields of a description
    hal = os.path.join(work, 'ports.json')
    for fields, words in (({'limit': 0}, 'a positive number expected'),
                          ({'limit': True}, 'a positive number expected'),
                          ({'limitGroup': 3}, 'a name expected'),
                          ({'settings': 'pins.x'}, 'a list of strings expected'),
                          ({'parameters': {'pin': {'capability': 1}}}, 'a name expected')):
        write(hal, json.dumps({'drivers': {'port': fields}}))
        problem = raises(lambda: load_project(hal, PLATFORM, []), ManifestError, words)
        if problem:
            return '{}: {}'.format(fields, problem)
    return None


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
            exported = ident == 'ArduinoUno'
            if f.read() != 'build/\n' + ('arduino/\n' if exported else ''):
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
                           ('platform names', lambda: test_platform_names(work)),
                           ('drive upload', lambda: test_drive_upload(work)),
                           ('volumes', lambda: test_volumes(work)),
                           ('install hint', test_install_hint),
                           ('executable', lambda: test_executable(work)),
                           ('run platform', lambda: test_run_platform(work)),
                           ('glyphs', test_glyphs),
                           ('font', lambda: test_font(work)),
                           ('display literals', lambda: test_display_literals(work)),
                           ('notices', lambda: test_notices(work)),
                           ('never taken', lambda: test_never_taken(work)), ('names', test_names),
                           ('libraries', lambda: test_libraries(work)),
                           ('optional', lambda: test_optional(work)),
                           ('typed events', lambda: test_typed_events(work)),
                           ('aliases', lambda: test_aliases(work)),
                           ('objects', lambda: test_objects(work)),
                           ('microbit modules', lambda: test_microbit_modules(work)),
                           ('uno modules', test_uno_modules),
                           ('parameters', lambda: test_parameters(work)),
                           ('parameter defaults', test_parameter_defaults),
                           ('components', lambda: test_components(work)),
                           ('ports', lambda: test_ports(work)),
                           ('pad events', lambda: test_pad_events(work)),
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
