#!/usr/bin/env python3
# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The micro:bit test: the diagrams built for the board and run on the emulator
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

"""Every diagram of test/graphs the generator accepts and every diagram of
test/microbit and examples/microbit is built for the BBC micro:bit v1 with the warnings as errors;
with qemu-system-arm its emulator build is fed <name>.in and EOT, and the
output must be <name>.txt beside it (the console trace for test/graphs; the
console pins of pins.graphml are not the board's: built only).
Then hsmc-build runs a scenario on the emulator (--run --input) and uploads to
a drive whose board a thread plays: the program taken, then refused. Without
the ARM compiler the test is skipped (77). Arguments: the names to test."""

import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

import testenv
from hsmc import platform as places  # pylint: disable=wrong-import-order
from hsmc.gencode import Generator, GeneratorError  # pylint: disable=wrong-import-order

GRAPHS = os.path.join(testenv.TEST_DIR, 'graphs')
MICROBIT = os.path.join(testenv.TEST_DIR, 'microbit')
EXAMPLES = os.path.join(testenv.REPOSITORY, 'examples', 'microbit')
# the console scenarios of the pins 0-31, all analog: no trace of the board
CONSOLE_ONLY = {os.path.join(GRAPHS, 'pins.graphml')}
PLATFORM = 'MicrobitV1'
CFLAGS = 'CFLAGS=-std=c11 -Wall -Wextra -Werror -Os -g'
END_OF_INPUT = '\x04'
SKIPPED = 77
TIMEOUT = 300
RUN_TIMEOUT = 60
SIZE = re.compile(r'^The program uses (\d+) bytes', re.MULTILINE)
REFUSED = 'REFUSED '
BOARD_POLL_S = 0.05
BOARD_TIMEOUT_S = 120


def read(path, default=''):
    if not os.path.isfile(path):
        return default
    with open(path, encoding='utf-8') as source:
        return source.read()


def make(outdir, *targets, stdin=None):
    return subprocess.run(['make', '-s', '--no-print-directory', '-C', outdir, CFLAGS] +
                          list(targets), input=stdin, capture_output=True, text=True,
                          timeout=RUN_TIMEOUT if stdin is not None else TIMEOUT, check=False)


def test(diagram, workdir, emulator):
    """(a problem, a note); None, None for a diagram the generator refuses."""
    base = os.path.splitext(diagram)[0]
    outdir = os.path.join(workdir, os.path.basename(base))
    try:
        Generator(diagram, platform=PLATFORM).write(outdir)
    except GeneratorError:
        return None, None            # the refused ones are the diagrams test's business
    result = make(outdir)
    if result.returncode != 0:
        return 'the build failed:\n' + result.stdout + result.stderr, None
    size = SIZE.search(result.stdout)
    note = '{} bytes'.format(size.group(1)) if size else 'built'
    expected = read(base + '.txt')
    if diagram in CONSOLE_ONLY:
        note += ', the console pins'
    if not emulator or expected.startswith(REFUSED) or diagram in CONSOLE_ONLY:
        return None, note
    result = make(outdir, 'emulator')
    if result.returncode != 0:
        return 'the emulator build failed:\n' + result.stdout + result.stderr, None
    try:
        run = make(outdir, 'run', stdin=read(base + '.in') + END_OF_INPUT)
    except subprocess.TimeoutExpired:
        return 'no end on the emulator in {} s'.format(RUN_TIMEOUT), None
    if run.returncode != 0 or run.stdout != expected:
        return 'the emulator: exit {}, the output:\n{}{}'.format(run.returncode, run.stdout,
                                                                run.stderr), None
    return None, note + ', the emulator trace'


def hsmc_build(*args):
    return subprocess.run([sys.executable, '-m', 'hsmc', 'build'] + list(args),
                          capture_output=True, text=True, timeout=TIMEOUT, check=False)


def cli_run(workdir):
    """hsmc-build --run --input: the scenario ends with EOT on the emulator."""
    base = os.path.join(MICROBIT, 'buttons')
    result = hsmc_build(base + '.graphml', '--out', os.path.join(workdir, 'run'), '--run',
                        '--input', base + '.in')
    if result.returncode != 0 or not result.stdout.endswith(read(base + '.txt')):
        return 'exit {}:\n{}{}'.format(result.returncode, result.stdout, result.stderr)
    return None


def play_board(directory, name, failure):
    """The board: takes the copied program off its drive, FAIL.TXT on a failure."""
    path = os.path.join(directory, name)
    deadline = time.monotonic() + BOARD_TIMEOUT_S
    while time.monotonic() < deadline:
        if os.path.exists(path):
            time.sleep(BOARD_POLL_S)        # the copy ends
            if failure:
                with open(os.path.join(directory, 'FAIL.TXT'), 'w', encoding='utf-8') as out:
                    out.write('the hex file cannot be decoded\n')
            os.remove(path)
            return
        time.sleep(BOARD_POLL_S)


def cli_upload(workdir):
    """hsmc-build --upload --port: the program copied, taken; then refused."""
    diagram = os.path.join(MICROBIT, 'display.graphml')
    for failure, words, code in ((False, 'the board took the program', 0),
                                 (True, 'did not take the program', 1)):
        drive = os.path.join(workdir, 'MICROBIT-{}'.format(int(failure)))
        os.makedirs(drive)
        with open(os.path.join(drive, 'DETAILS.TXT'), 'w', encoding='utf-8') as out:
            out.write('DAPLink\n')
        board = threading.Thread(target=play_board, args=(drive, 'display.hex', failure))
        board.start()
        result = hsmc_build(diagram, '--out', os.path.join(workdir, 'upload', 'display'),
                            '--upload', '--port', drive)
        board.join()
        output = result.stdout + result.stderr
        if result.returncode != code or words not in output:
            return 'exit {}:\n{}'.format(result.returncode, output)
    return None


def main(names):
    platform = places.load_platform(PLATFORM, [])
    toolchain = platform.toolchains[0]
    reason = places.probe(toolchain)
    if reason:
        print('skipped: {} (install: {})'.format(reason, toolchain.install))
        return SKIPPED
    emulator = shutil.which(os.environ.get('QEMU', 'qemu-system-arm')) is not None
    if not emulator:
        print('no qemu-system-arm: the emulator runs are skipped')
    diagrams = sorted(glob.glob(os.path.join(GRAPHS, '*.graphml'))) + \
        sorted(glob.glob(os.path.join(MICROBIT, '*.graphml'))) + \
        sorted(glob.glob(os.path.join(EXAMPLES, '*.graphml')))
    if names:
        diagrams = [d for d in diagrams if os.path.splitext(os.path.basename(d))[0] in names]
    workdir = tempfile.mkdtemp(prefix='hsmc-microbit-')
    failed = 0
    try:
        for diagram in diagrams:
            problem, note = test(diagram, workdir, emulator)
            if problem:
                print('FAIL {}: {}'.format(os.path.basename(diagram), problem))
                failed += 1
            elif note:
                print('ok   {} ({})'.format(os.path.basename(diagram), note))
        checks = [('upload', cli_upload)] + ([('run', cli_run)] if emulator else [])
        for name, check in checks if not names else []:
            problem = check(workdir)
            print('{} hsmc-build {}{}'.format('FAIL' if problem else 'ok  ', name,
                                              ': ' + problem if problem else ''))
            failed += 1 if problem else 0
    finally:
        shutil.rmtree(workdir)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
