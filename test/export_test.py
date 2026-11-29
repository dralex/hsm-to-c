# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The Arduino IDE export: the sketch folder, the copied libraries, the build without them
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

"""A project whose HAL needs an installed library (Beep, the 1.5 format with
subfolders) and a bundled one (Wire) is exported; the sketch must hold the
copy of Beep, the includes pointing at it, no toolchain files, and compile by
arduino-cli (the builder of the IDE 2.x) with no library installed. hsm-box is
exported too when its LCD_I2C is installed."""

import os
import shutil
import subprocess
import sys
import tempfile

import testenv
from hsmc import arduino  # pylint: disable=wrong-import-order
from hsmc import platform as places  # pylint: disable=wrong-import-order

GRAPHS = os.path.join(testenv.TEST_DIR, 'graphs')
BOX = os.path.join(os.path.dirname(testenv.REPOSITORY), 'hsm-box', 'diagrams', 'hsm-box.graphml')
ARDUINO_CLI = os.environ.get('ARDUINO_CLI', 'arduino-cli')
FQBN = 'arduino:avr:uno'
TIMEOUT = 600
HAL = '''{"platform": "ArduinoUno", "components": {"beeper": {
  "importFiles": ["beeper.h"], "buildFiles": ["beeper.h", "beeper.cpp"],
  "initializationFunction": "beeper_init", "libraries": ["Beep"]}}}'''
FILES = {
    'project/hal/beeper.h': '#ifdef __cplusplus\nextern "C" {\n#endif\nvoid beeper_init(void);\n'
                            '#ifdef __cplusplus\n}\n#endif\n',
    'project/hal/beeper.cpp': '#include <Wire.h>\n#include <Beep.h>\n#include "beeper.h"\n'
                              'static Beep beep;\nvoid beeper_init(void) { Wire.begin(); '
                              'beep.start(); }\n',
    'libs/Beep/library.properties': 'name=Beep\nversion=1.0.0\n',
    'libs/Beep/LICENSE': 'the license of Beep\n',
    'libs/Beep/src/Beep.h': '#pragma once\nclass Beep { public: void start(); };\n',
    'libs/Beep/src/Beep.cpp': '#include <Beep.h>\n#include "util/helper.h"\n'
                              'void Beep::start() { helper(); }\n',
    'libs/Beep/src/util/helper.h': '#pragma once\nvoid helper();\n',
    'libs/Beep/src/util/helper.cpp': '#include "helper.h"\n#include "../Beep.h"\n'
                                     'void helper() {}\n',
    'libs/Beep/examples/play/play.ino': '#include <Beep.h>\nvoid setup() {}\nvoid loop() {}\n',
}


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as out:
        out.write(text)


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def hsmc(args, env):
    return subprocess.run([sys.executable, '-m', 'hsmc'] + args, capture_output=True, text=True,
                          env=env, timeout=TIMEOUT, check=False)


def compiler(work):
    """arduino-cli with the core and no installed library: its argv; None
    without it."""
    platform = places.load_platform('ArduinoUno', [])
    if shutil.which(ARDUINO_CLI) is None or places.probe(platform.toolchains[0]) is not None:
        return None
    data = arduino.cli_directories()[1]
    empty = os.path.join(work, 'nolibraries')
    os.makedirs(empty, exist_ok=True)
    config = os.path.join(work, 'arduino-cli.yaml')
    write(config, 'directories:\n  data: {}\n  user: {}\n'.format(data, empty))
    return [ARDUINO_CLI, 'compile', '--config-file', config, '--fqbn', FQBN]


def compiled(work, sketch):
    argv = compiler(work)
    if argv is None:
        print('     (not compiled: no {} with the arduino:avr core)'.format(ARDUINO_CLI))
        return None
    result = subprocess.run(argv + [sketch], capture_output=True, text=True, timeout=TIMEOUT,
                            check=False)
    if result.returncode != 0:
        return 'the sketch is not compiled without the libraries:\n' + result.stdout + \
               result.stderr
    return None


def test_project(work, env):
    for name, text in FILES.items():
        write(os.path.join(work, name), text)
    write(os.path.join(work, 'project', 'hal', 'ArduinoUno.json'), HAL)
    diagram = os.path.join(work, 'project', 'beeper.graphml')
    shutil.copyfile(os.path.join(GRAPHS, 'basic.graphml'), diagram)
    out = os.path.join(work, 'ide')
    result = hsmc(['export', '--platform', 'ArduinoUno', diagram, out], env)
    sketch = os.path.join(out, 'beeper')
    if result.returncode != 0:
        return 'exit {}\n{}'.format(result.returncode, result.stderr)
    copied = sorted(os.path.relpath(os.path.join(top, f), sketch)
                    for top, _, files in os.walk(os.path.join(sketch, 'src')) for f in files)
    expected = ['src/Beep/Beep.cpp', 'src/Beep/Beep.h', 'src/Beep/LICENSE',
                'src/Beep/library.properties', 'src/Beep/util/helper.cpp',
                'src/Beep/util/helper.h']
    if copied != expected:
        return 'the copies: {}'.format(copied)
    for name in ('Makefile', 'sketch.yaml'):
        if os.path.exists(os.path.join(sketch, name)):
            return 'the toolchain file ' + name
    hal = read(os.path.join(sketch, 'beeper.cpp'))
    if '#include "src/Beep/Beep.h"' not in hal or '#include <Wire.h>' not in hal:
        return 'the includes of the HAL:\n' + hal
    if '#include "Beep.h"' not in read(os.path.join(sketch, 'src', 'Beep', 'Beep.cpp')) or \
       '#include "../Beep.h"' not in read(os.path.join(sketch, 'src', 'Beep', 'util',
                                                        'helper.cpp')):
        return 'the includes of the library'
    readme = read(os.path.join(sketch, 'README.txt'))
    if 'beeper.ino' not in readme or 'Arduino Uno' not in readme or 'Beep - src/Beep' not in readme:
        return 'the readme:\n' + readme
    if 'the library Beep copied' not in result.stdout:
        return 'the report: ' + result.stdout
    return compiled(work, sketch)


def test_refused(work, env):
    basic = os.path.join(GRAPHS, 'basic.graphml')
    result = hsmc(['export', basic, os.path.join(work, 'console')], env)
    if result.returncode != 1 or 'the platform LinuxConsole has no Arduino IDE export' \
       not in result.stderr:
        return 'console: exit {} {}'.format(result.returncode, result.stderr)
    diagram = os.path.join(work, 'project', 'beeper.graphml')
    result = hsmc(['export', '--platform', 'ArduinoUno', diagram, os.path.join(work, 'nolib')],
                  dict(env, HSMC_LIBRARIES=os.path.join(work, 'nowhere')))
    if result.returncode != 1 or 'the Arduino libraries are not installed: Beep' \
       not in result.stderr:
        return 'missing: exit {} {}'.format(result.returncode, result.stderr)
    return None


def test_box(work, env):
    platform = places.load_platform('ArduinoUno', [])
    if not os.path.isfile(BOX) or not [l for d, _ in arduino.library_dirs(platform)
                                       for l in os.listdir(d) if l == 'LCD_I2C']:
        print('     (hsm-box not exported: no LCD_I2C installed)')
        return None
    out = os.path.join(work, 'box')
    result = hsmc(['export', BOX, out], env)
    sketch = os.path.join(out, 'hsm-box')
    if result.returncode != 0 or not os.path.isfile(os.path.join(sketch, 'src', 'LCD_I2C',
                                                                 'LCD_I2C.h')):
        return 'exit {}\n{}'.format(result.returncode, result.stderr)
    return compiled(work, sketch)


def main():
    work = tempfile.mkdtemp(prefix='hsmc-export-')
    # the libraries of the user stay out of the project test
    env = dict(os.environ, HSMC_LIBRARIES=os.path.join(work, 'libs'))
    failed = 0
    try:
        for name, case, case_env in [('project', test_project, dict(env, HOME=work)),
                                     ('refused', test_refused, dict(env, HOME=work)),
                                     ('hsm-box', test_box, os.environ)]:
            problem = case(work, case_env)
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
