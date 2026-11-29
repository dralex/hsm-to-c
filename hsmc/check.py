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

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

from hsmc import cli
from hsmc.gencode import Generator, GeneratorError, MACHINE
from hsmc.manifest import ManifestError

ERROR = 'error'
WARNING = 'warning'
# the rules of the findings
RULE_MODEL = 'model'
RULE_GENERATOR = 'generator'
RULE_COMPILER = 'compiler'
COMPILER_ENV = 'CC'
COMPILER = 'cc'
FLAGS = ['-fsyntax-only', '-std=c99', '-Wall', '-Wextra']
DIAGNOSTIC = re.compile(r'^(?P<file>.+?):(?P<line>\d+):(?:\d+:)? '
                        r'(?P<severity>fatal error|error|warning): (?P<message>.*)$')
# the place of a diagram block in the #line label: <diagram>#<element>.<block>
BLOCKS = ('entry', 'exit', 'guard', 'action', 'init', 'loop')


class Finding:

    def __init__(self, severity, rule, where, element, line, message):
        self.severity = severity
        self.rule = rule
        self.where = where
        self.element = element
        self.line = line
        self.message = message

    def __str__(self):
        position = (self.where or 'document') + (', line {}'.format(self.line) if self.line else '')
        return '{}: {}: {} ({})'.format(self.severity, position, self.message, self.rule)

    def diagnostic(self):
        """The entry of the editor's diagnostics file."""
        message = self.message
        if self.where:
            message = '{}{}: {}'.format(self.where, ', line {}'.format(self.line)
                                        if self.line else '', message)
        entry = {'severity': self.severity, 'rule': self.rule, 'message': message}
        if self.element:
            entry['element'] = self.element
        return entry


def place(generator, filename):
    """(where, element) of a compiled file: a block of the diagram or a file of
    the program."""
    prefix = generator.label + '#'
    if filename.startswith(prefix):
        element, _, block = filename[len(prefix):].rpartition('.')
        if block in BLOCKS:
            vertex = generator.machine.vertices.get(element)
            if vertex is not None:
                return "{} '{}', {}".format(vertex.kind, vertex.name or vertex.id, block), element
            if block in ('init', 'loop'):
                return element, None
            return "transition '{}', {}".format(element, block), element
    return os.path.basename(filename), None


def compile_findings(generator, directory):
    compiler = os.environ.get(COMPILER_ENV) or COMPILER
    try:
        result = subprocess.run([compiler] + FLAGS + ['-I', directory, MACHINE], cwd=directory,
                                capture_output=True, text=True, check=False)
    except OSError as e:
        return [Finding(ERROR, RULE_COMPILER, None, None, None,
                        'cannot run {}: {}'.format(compiler, e.strerror))]
    findings = []
    for line in result.stderr.splitlines():
        match = DIAGNOSTIC.match(line)
        if match is None:
            continue
        where, element = place(generator, match.group('file'))
        severity = WARNING if match.group('severity') == WARNING else ERROR
        findings.append(Finding(severity, RULE_COMPILER, where, element, int(match.group('line')),
                                match.group('message')))
    if result.returncode != 0 and not any(f.severity == ERROR for f in findings):
        findings.append(Finding(ERROR, RULE_COMPILER, None, None, None,
                                result.stderr.strip() or 'the compiler failed'))
    return findings


def findings_of(args):
    try:
        generator = Generator(args.diagram, main=args.main, platform=args.platform,
                              project=args.project)
    except (GeneratorError, ManifestError) as e:
        return [Finding(ERROR, RULE_MODEL, None, getattr(e, 'element', None), None, str(e))]
    directory = tempfile.mkdtemp(prefix='hsmc-check-')
    try:
        generator.write(directory)
        findings = [Finding(WARNING, RULE_GENERATOR, None, None, None, w)
                    for w in generator.warnings if 'a sketch directory' not in w]
        return findings + compile_findings(generator, directory)
    except (GeneratorError, ManifestError, OSError) as e:
        return [Finding(ERROR, RULE_MODEL, None, getattr(e, 'element', None), None, str(e))]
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
        with open(args.json, 'w', encoding='utf-8') as out:
            json.dump([f.diagnostic() for f in findings], out, indent=1, ensure_ascii=False)
    return 1 if any(f.severity == ERROR for f in findings) else 0


if __name__ == '__main__':
    sys.exit(run())
