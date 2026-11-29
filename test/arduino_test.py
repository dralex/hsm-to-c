# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The Arduino test: every diagram compiled for Arduino Uno by arduino-cli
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

"""Every diagram of test/graphs the generator accepts is generated for
Arduino Uno and compiled by arduino-cli with all the warnings; a warning in
the files of the program or in the code of the diagram fails the test.
Without arduino-cli and its arduino:avr core the test is skipped (77)."""

import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile

import testenv  # pylint: disable=unused-import
from hsmc.gencode import Generator, GeneratorError  # pylint: disable=wrong-import-order

GRAPHS = os.path.join(testenv.TEST_DIR, 'graphs')
PLATFORM = 'ArduinoUno'
FQBN = 'arduino:avr:uno'
ARDUINO_CLI = os.environ.get('ARDUINO_CLI', 'arduino-cli')
SKIPPED = 77
COMPILE_TIMEOUT = 600
WARNING = re.compile(r'^(?P<file>[^\s:][^:]*):\d+(?::\d+)?: warning: ', re.MULTILINE)


def unavailable():
    """Why the Uno builds cannot be tested here; None when they can."""
    try:
        cores = subprocess.run([ARDUINO_CLI, 'core', 'list'], capture_output=True, text=True,
                               check=False)
    except OSError as e:
        return 'cannot run {}: {}'.format(ARDUINO_CLI, e.strerror)
    if cores.returncode != 0:
        return "'{} core list' failed (exit {}): {}".format(
            ARDUINO_CLI, cores.returncode, (cores.stderr or cores.stdout).strip())
    if 'arduino:avr' not in cores.stdout:
        return 'no arduino:avr core: {} core install arduino:avr'.format(ARDUINO_CLI)
    return None


def test(diagram, workdir):
    name = os.path.splitext(os.path.basename(diagram))[0]
    outdir = os.path.join(workdir, name)
    try:
        Generator(diagram, platform=PLATFORM).write(outdir)
    except GeneratorError:
        return None                  # the refused ones are the diagrams test's business
    build = subprocess.run([ARDUINO_CLI, 'compile', '--fqbn', FQBN, '--warnings', 'all', outdir],
                           capture_output=True, text=True, timeout=COMPILE_TIMEOUT, check=False)
    output = build.stdout + build.stderr
    if build.returncode != 0:
        return 'the compilation failed:\n' + output
    # arduino-cli compiles a copy of the sketch: the files are known by their names
    files = set(os.listdir(outdir))
    ours = [m.group(0) for m in WARNING.finditer(output)
            if os.path.basename(m.group('file')) in files or '#' in m.group('file')]
    if ours:
        return 'warnings:\n' + output
    return None


def main():
    reason = unavailable()
    if reason:
        print('skipped: ' + reason)
        return SKIPPED
    workdir = tempfile.mkdtemp(prefix='hsmc-arduino-')
    failed = 0
    try:
        for diagram in sorted(glob.glob(os.path.join(GRAPHS, '*.graphml'))):
            problem = test(diagram, workdir)
            name = os.path.basename(diagram)
            if problem:
                print('FAIL {}: {}'.format(name, problem))
                failed += 1
            else:
                print('ok   {}'.format(name))
    finally:
        shutil.rmtree(workdir)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
