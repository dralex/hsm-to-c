# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The findings: the compiler lines mapped to the diagram elements, the diagnostics file of the editor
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

ERROR = 'error'
WARNING = 'warning'
# the rules of the findings
RULE_MODEL = 'model'
RULE_GENERATOR = 'generator'
RULE_COMPILER = 'compiler'
RULE_TOOLCHAIN = 'toolchain'
DIAGNOSTIC = re.compile(r'^(?P<file>.+?):(?P<line>\d+):(?:\d+:)? '
                        r'(?P<severity>fatal error|error|warning): (?P<message>.*)$')
# the place of a diagram block in the #line label: <diagram>#<element>.<block>
BLOCKS = ('entry', 'exit', 'guard', 'action', 'init', 'loop')
# the warning of the generator about a directory name, not about the diagram
SKETCH_WARNING = 'a sketch directory'


class Finding:

    def __init__(self, severity, rule, where, element, line, message):
        self.severity = severity
        self.rule = rule
        self.where = where
        self.element = element
        self.line = line
        self.message = message

    def __str__(self):
        # the message of an element finding without a place names the element itself
        position = self.where or ('' if self.element else 'document')
        position += ', line {}'.format(self.line) if self.line else ''
        return '{}: {}{} ({})'.format(self.severity, position + ': ' if position else '',
                                      self.message, self.rule)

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


def generator_findings(generator):
    return [Finding(WARNING, RULE_GENERATOR, None, getattr(w, 'element', None), None, w)
            for w in generator.warnings if SKETCH_WARNING not in w]


def error_finding(error, rule=RULE_MODEL):
    """The finding of a refused diagram or of a failed tool."""
    return Finding(ERROR, rule, None, getattr(error, 'element', None), None, str(error))


def compiler_findings(generator, output, code):
    """The findings of the compiler lines in the output of a build that ended
    with the code."""
    findings = []
    for line in output.splitlines():
        match = DIAGNOSTIC.match(line.strip())
        if match is None:
            continue
        where, element = place(generator, match.group('file'))
        severity = WARNING if match.group('severity') == WARNING else ERROR
        findings.append(Finding(severity, RULE_COMPILER, where, element, int(match.group('line')),
                                match.group('message')))
    if code != 0 and not any(f.severity == ERROR for f in findings):
        findings.append(Finding(ERROR, RULE_COMPILER, None, None, None,
                                output.strip().splitlines()[-1] if output.strip()
                                else 'the compiler failed ({})'.format(code)))
    return findings


def write(path, findings):
    with open(path, 'w', encoding='utf-8') as out:
        json.dump([f.diagnostic() for f in findings], out, indent=1, ensure_ascii=False)


def failed(findings):
    return any(f.severity == ERROR for f in findings)
