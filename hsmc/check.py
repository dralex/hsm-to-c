# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The check: the machine compiled by the host compiler, the findings by diagram element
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

import os
import shutil
import subprocess
import sys
import tempfile

from hsmc import cli
from hsmc import findings as found
from hsmc import platform as places
from hsmc.findings import ERROR, Finding, RULE_TOOLCHAIN
from hsmc.gencode import Generator, GeneratorError, MACHINE
from hsmc.manifest import ManifestError

COMPILER_ENV = 'CC'
COMPILER = 'cc'
FLAGS = ['-fsyntax-only', '-std=c99', '-Wall', '-Wextra']
# the exit code of a missing tool
TOOL_MISSING = 3


def compile_findings(generator, directory):
    compiler = os.environ.get(COMPILER_ENV) or COMPILER
    try:
        result = subprocess.run([compiler] + FLAGS + ['-I', directory, MACHINE], cwd=directory,
                                capture_output=True, text=True, check=False)
    except OSError as e:
        hint = places.load_platform(places.CONSOLE, []).toolchains[0].install
        return [Finding(ERROR, RULE_TOOLCHAIN, None, None, None,
                        'cannot run {}: {}{}'.format(compiler, e.strerror,
                                                     '; install: ' + hint if hint else ''))]
    return found.compiler_findings(generator, result.stderr, result.returncode)


def findings_of(args):
    try:
        generator = Generator(args.diagram, main=args.main, platform=args.platform,
                              project=args.project)
    except (GeneratorError, ManifestError) as e:
        return [found.error_finding(e)]
    directory = tempfile.mkdtemp(prefix='hsmc-check-')
    try:
        generator.write(directory)
        return found.generator_findings(generator) + compile_findings(generator, directory)
    except (GeneratorError, ManifestError, OSError) as e:
        return [found.error_finding(e)]
    finally:
        shutil.rmtree(directory)


def run(argv=None):
    parser = cli.make_parser('hsmc-check', 'Compile the C code of a diagram, report the findings '
                        'by element')
    parser.add_argument('--json', metavar='FILE',
                        help='write the findings as the diagnostics file of the editor')
    args = parser.parse_args(argv)
    findings = findings_of(args)
    for finding in findings:
        print(finding)
    if args.json is not None:
        found.write(args.json, findings)
    if any(f.rule == RULE_TOOLCHAIN for f in findings):
        return TOOL_MISSING
    return 1 if found.failed(findings) else 0


if __name__ == '__main__':
    sys.exit(run())
