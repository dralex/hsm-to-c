# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The Arduino test: every diagram built for Arduino Uno by make with the Ubuntu packages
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


"""Every diagram of test/graphs the generator accepts, and the hsm-box diagram
beside this repository, is built for Arduino Uno by the toolchain make: the
Makefile of the program, avr-gcc and the packaged Arduino core. A warning in
the files of a test diagram fails the test. Without the toolchain (make,
avr-gcc, avrdude, the core of ARDUINO_DIR) the test is skipped (77);
HSMC_LIBRARIES gives the libraries of hsm-box (LCD_I2C)."""

import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile

import testenv
from hsmc import platform as places  # pylint: disable=wrong-import-order
from hsmc.gencode import Generator, GeneratorError  # pylint: disable=wrong-import-order

GRAPHS = os.path.join(testenv.TEST_DIR, 'graphs')
BOX = os.path.join(os.path.dirname(testenv.REPOSITORY), 'hsm-box', 'diagrams', 'hsm-box.graphml')
PLATFORM = 'ArduinoUno'
TOOLCHAIN = 'make'
SKIPPED = 77
BUILD_TIMEOUT = 600
WARNING = re.compile(r'^(?P<file>[^\s:][^:]*):\d+(?::\d+)?: warning: ', re.MULTILINE)
SIZE = re.compile(r'^Sketch uses (\d+) bytes', re.MULTILINE)


def unavailable():
    """Why the toolchain make cannot be tested here; None when it can."""
    platform = places.load_platform(PLATFORM, [])
    toolchain = [t for t in platform.toolchains if t.id == TOOLCHAIN][0]
    reason = places.probe(toolchain)
    return '{} ({})'.format(reason, toolchain.install) if reason else None


def test(diagram, workdir, strict):
    name = os.path.splitext(os.path.basename(diagram))[0]
    outdir = os.path.join(workdir, name)
    try:
        Generator(diagram, platform=PLATFORM)
    except GeneratorError:
        return None, None            # the refused ones are the diagrams test's business
    build = subprocess.run([sys.executable, '-m', 'hsmc', 'build', diagram, '--platform',
                            PLATFORM, '--toolchain', TOOLCHAIN, '--out', outdir],
                           capture_output=True, text=True, timeout=BUILD_TIMEOUT, check=False)
    output = build.stdout + build.stderr
    if build.returncode != 0:
        return 'the build failed:\n' + output, None
    size = SIZE.search(output)
    if not os.path.isfile(os.path.join(outdir, 'build', name + '.hex')) or not size:
        return 'no hex file or size:\n' + output, None
    if strict and WARNING.search(output):
        return 'warnings:\n' + output, None
    return None, size.group(1)


def main():
    reason = unavailable()
    if reason:
        print('skipped: ' + reason)
        return SKIPPED
    workdir = tempfile.mkdtemp(prefix='hsmc-make-')
    failed = 0
    diagrams = [(d, True) for d in sorted(glob.glob(os.path.join(GRAPHS, '*.graphml')))]
    diagrams += [(BOX, False)] if os.path.isfile(BOX) else []
    try:
        for diagram, strict in diagrams:
            problem, size = test(diagram, workdir, strict)
            name = os.path.basename(diagram)
            if problem:
                print('FAIL {}: {}'.format(name, problem))
                failed += 1
            elif size:
                print('ok   {} ({} bytes)'.format(name, size))
    finally:
        shutil.rmtree(workdir)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
