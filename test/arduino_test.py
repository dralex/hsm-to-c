# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The Arduino test: every diagram built for Arduino Uno by each installed toolchain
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


"""Every diagram of test/graphs the generator accepts is built for Arduino Uno
by each installed toolchain: arduino-cli with the arduino:avr core (with all
the warnings), make with the Ubuntu packages (avr-gcc, avr-libc, avrdude, the
core of ARDUINO_DIR). A warning in the files of a test diagram fails the test.
The hsm-box diagram beside this repository is built too; a diagram whose
libraries (LCD_I2C) are not installed is skipped. Without any toolchain the
test is skipped (77), each toolchain telling why it is missing."""

import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile

import testenv
from hsmc import arduino  # pylint: disable=wrong-import-order
from hsmc import platform as places  # pylint: disable=wrong-import-order
from hsmc.gencode import Generator, GeneratorError  # pylint: disable=wrong-import-order

GRAPHS = os.path.join(testenv.TEST_DIR, 'graphs')
BOX = os.path.join(os.path.dirname(testenv.REPOSITORY), 'hsm-box', 'diagrams', 'hsm-box.graphml')
PLATFORM = 'ArduinoUno'
FQBN = 'arduino:avr:uno'
ARDUINO_CLI = 'arduino-cli'
SKIPPED = 77
TIMEOUT = 600
WARNING = re.compile(r'^(?P<file>[^\s:][^:]*):\d+(?::\d+)?: warning: ', re.MULTILINE)
SIZE = re.compile(r'^Sketch uses (\d+) bytes', re.MULTILINE)
NO_LIBRARIES = 'the Arduino libraries are not installed'
NOT_BUILT = 'not built: '


def warnings(output, outdir):
    """The warnings in the files of the program or in the code of the diagram;
    arduino-cli compiles a copy of the sketch, so the files go by their names."""
    files = set(os.listdir(outdir))
    return [m.group(0) for m in WARNING.finditer(output)
            if os.path.basename(m.group('file')) in files or '#' in m.group('file')]


def compile_cli(diagram, outdir):
    """arduino-cli with all the warnings, as in the IDE with the warnings on."""
    Generator(diagram, platform=PLATFORM).write(outdir)
    result = subprocess.run([os.environ.get('ARDUINO_CLI', ARDUINO_CLI), 'compile', '--fqbn',
                             FQBN, '--warnings', 'all', outdir],
                            capture_output=True, text=True, timeout=TIMEOUT, check=False)
    return result.returncode, result.stdout + result.stderr


def build(diagram, outdir, toolchain):
    """hsmc-build with the toolchain."""
    result = subprocess.run([sys.executable, '-m', 'hsmc', 'build', diagram, '--platform',
                             PLATFORM, '--toolchain', toolchain, '--out', outdir],
                            capture_output=True, text=True, timeout=TIMEOUT, check=False)
    return result.returncode, result.stdout + result.stderr


def test(diagram, workdir, toolchain, strict):
    """(a problem, a note): None, None for a diagram the generator refuses."""
    name = os.path.splitext(os.path.basename(diagram))[0]
    outdir = os.path.join(workdir, toolchain, name)
    try:
        generator = Generator(diagram, platform=PLATFORM)
    except GeneratorError:
        return None, None            # the refused ones are the diagrams test's business
    if strict and toolchain == ARDUINO_CLI:
        # the direct compile does not check the libraries, as hsmc build does
        missing = arduino.missing_libraries(generator.libraries())
        if missing:
            return None, '{}{}: {}'.format(NOT_BUILT, NO_LIBRARIES, ', '.join(missing))
        code, output = compile_cli(diagram, outdir)
    else:
        code, output = build(diagram, outdir, toolchain)
    if code != 0:
        if not strict and NO_LIBRARIES in output:
            return None, NOT_BUILT + output[output.index(NO_LIBRARIES):].splitlines()[0]
        return 'the build failed:\n' + output, None
    if strict and warnings(output, outdir):
        return 'warnings:\n' + output, None
    size = SIZE.search(output)
    return None, '{} bytes'.format(size.group(1)) if size else 'built'


def main():
    platform = places.load_platform(PLATFORM, [])
    diagrams = [(d, True) for d in sorted(glob.glob(os.path.join(GRAPHS, '*.graphml')))]
    diagrams += [(BOX, False)] if os.path.isfile(BOX) else []
    workdir = tempfile.mkdtemp(prefix='hsmc-arduino-')
    failed, built = 0, 0
    try:
        for toolchain in platform.toolchains:
            reason = places.probe(toolchain)
            if reason:
                print('skipped the toolchain {}: {} (install: {})'.format(
                    toolchain.id, reason, toolchain.install))
                continue
            built += 1
            print('the toolchain {}:'.format(toolchain.id))
            for diagram, strict in diagrams:
                problem, note = test(diagram, workdir, toolchain.id, strict)
                name = os.path.basename(diagram)
                if problem:
                    print('FAIL {}: {}'.format(name, problem))
                    failed += 1
                elif note:
                    print('{} {} ({})'.format('skip' if note.startswith(NOT_BUILT) else 'ok  ',
                                              name, note))
    finally:
        shutil.rmtree(workdir)
    if not built:
        print('skipped: no Arduino Uno toolchain is installed')
        return SKIPPED
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
