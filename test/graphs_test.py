# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The diagrams test: every diagram on the Linux console, its trace compared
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

"""Every test/graphs/<name>.graphml is generated for the Linux console, built
with the warnings as errors, fed <name>.in and its output compared with
<name>.txt; a <name>.txt of one line 'REFUSED <text>' expects the generator to
refuse the diagram with <text> in the message. Arguments: the names to test."""

import glob
import os
import shutil
import subprocess
import sys
import tempfile

import testenv  # pylint: disable=unused-import
from hsmc.gencode import Generator, GeneratorError  # pylint: disable=wrong-import-order

GRAPHS = os.path.join(testenv.TEST_DIR, 'graphs')
PLATFORM = 'LinuxConsole'
REFUSED = 'REFUSED '
CFLAGS = 'CFLAGS=-std=c99 -Wall -Wextra -Werror -O0'
RUN_TIMEOUT = 20


def read(path, default=''):
    if not os.path.isfile(path):
        return default
    with open(path, encoding='utf-8') as source:
        return source.read()


def test(diagram, workdir):
    """None on success, else the problem."""
    name = os.path.splitext(os.path.basename(diagram))[0]
    base = os.path.join(GRAPHS, name)
    expected = read(base + '.txt')
    outdir = os.path.join(workdir, name)
    try:
        generator = Generator(diagram, platform=PLATFORM)
        generator.write(outdir)
    except GeneratorError as e:
        if expected.startswith(REFUSED) and expected[len(REFUSED):].strip() in str(e):
            return None
        return 'refused: {}'.format(e)
    if expected.startswith(REFUSED):
        return 'not refused'
    build = subprocess.run(['make', '-s', '-C', outdir, CFLAGS], capture_output=True, text=True,
                           check=False)
    if build.returncode != 0:
        return 'the build failed:\n' + build.stdout + build.stderr
    try:
        run = subprocess.run([os.path.join(outdir, name)], input=read(base + '.in'),
                             capture_output=True, text=True, timeout=RUN_TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        return 'no end in {} s'.format(RUN_TIMEOUT)
    if run.returncode != 0 or run.stdout != expected:
        return 'exit {}, the output:\n{}{}'.format(run.returncode, run.stdout, run.stderr)
    return None


def main(names):
    diagrams = sorted(glob.glob(os.path.join(GRAPHS, '*.graphml')))
    if names:
        diagrams = [d for d in diagrams if os.path.splitext(os.path.basename(d))[0] in names]
    workdir = tempfile.mkdtemp(prefix='hsmc-graphs-')
    failed = 0
    try:
        for diagram in diagrams:
            name = os.path.basename(diagram)
            problem = test(diagram, workdir)
            if problem:
                print('FAIL {}: {}'.format(name, problem))
                failed += 1
            else:
                print('ok   {}'.format(name))
    finally:
        shutil.rmtree(workdir)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
