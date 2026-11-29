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

import json
import os
import shutil
import sys
import tempfile

import testenv
from hsmc import gencode  # pylint: disable=wrong-import-order
from hsmc.gencode import Generator, GeneratorError, fill  # pylint: disable=wrong-import-order
from hsmc.manifest import ManifestError, load_project  # pylint: disable=wrong-import-order

GRAPHS = os.path.join(testenv.TEST_DIR, 'graphs')
BASIC = os.path.join(GRAPHS, 'basic.graphml')
PLATFORM = 'LinuxConsole'


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as out:
        out.write(text)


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


def test_notices(work):
    with open(BASIC, encoding='utf-8') as source:
        text = source.read()
    # an unreachable state, a second unguarded transition, a component declaration
    extra = ('    <node id="n9">\n      <data key="dName">Lost</data>\n    </node>\n'
             '    <node id="nC">\n      <data key="dNote">formal</data>\n'
             '      <data key="dName">CGML_COMPONENT timer1</data>\n'
             '      <data key="dData">type/ Timer</data>\n    </node>\n'
             '    <edge id="eX" source="n2" target="n2">\n'
             '      <data key="dData">STOP/</data>\n    </edge>\n')
    noisy = os.path.join(work, 'noisy.graphml')
    write(noisy, text.replace('  </graph>\n</graphml>', extra + '  </graph>\n</graphml>'))
    generator = Generator(noisy)
    code = generator.machine_code()
    joined = '\n'.join(generator.warnings)
    for words in ("'Lost': unreachable", 'never taken', 'CGML_COMPONENT'):
        if words not in joined:
            return 'no warning "{}" in:\n{}'.format(words, joined)
    if 'state_Lost' in code or code.count('case STOP_SIG:') != 1:
        return 'the code of the unreachable state or of the second transition'
    return None


def test_names():
    cases = [('hsm box', 'hsm_box'), ('Игра', 'Igra'), ('', 'program'), ('a.b-c', 'a.b-c')]
    bad = [(text, gencode.sketch_name(text)) for text, name in cases
           if gencode.sketch_name(text) != name]
    return str(bad) if bad else None


def main():
    work = tempfile.mkdtemp(prefix='hsmc-unit-')
    failed = 0
    try:
        for name, case in [('fill', test_fill), ('project', lambda: test_project(work)),
                           ('duplicate signal', lambda: test_duplicate_signal(work)),
                           ('platform', lambda: test_platform(work)),
                           ('notices', lambda: test_notices(work)), ('names', test_names)]:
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
