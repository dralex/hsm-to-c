# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The commands: hsmc-gencode, hsmc-build, hsmc-check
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

import argparse
import os
import sys

from hsmc import VERSION
from hsmc import platform as places
from hsmc.gencode import Generator, GeneratorError, sketch_name
from hsmc.manifest import ManifestError

DEFAULT_OUT = 'build'


def make_parser(prog, description):
    parser = argparse.ArgumentParser(prog=prog, description=description)
    parser.add_argument('--version', action='version', version='%(prog)s ' + VERSION)
    parser.add_argument('--main', metavar='NAME',
                        help='the state machine, by name or identifier; the first one by default')
    parser.add_argument('--platform', metavar='ID',
                        help='the platform, instead of platform/ of CGML_META')
    parser.add_argument('--project', metavar='DIR',
                        help='the directory holding hal/<platform>.json')
    parser.add_argument('diagram', help='the CyberiadaML diagram')
    return parser


def _error(prog, message):
    print('{}: error: {}'.format(prog, message), file=sys.stderr)
    return 1


def _warnings(prog, generator):
    for warning in generator.warnings:
        print('{}: warning: {}'.format(prog, warning), file=sys.stderr)


def _generator(args):
    return Generator(args.diagram, main=args.main, platform=args.platform, project=args.project)


def gencode(argv=None):
    prog = 'hsmc-gencode'
    parser = make_parser(prog, 'Write the C program of a state machine diagram into a directory')
    parser.add_argument('outdir', help='the program directory, its name is the program name')
    args = parser.parse_args(argv)
    try:
        generator = _generator(args)
        generator.write(args.outdir)
    except (GeneratorError, ManifestError, OSError) as e:
        return _error(prog, e)
    _warnings(prog, generator)
    return 0


def build(argv=None):
    prog = 'hsmc-build'
    parser = make_parser(prog, 'Generate the C program of a diagram, build it, upload or run it')
    parser.add_argument('--out', metavar='DIR',
                        help='the program directory; build/<platform>/<diagram> by default')
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--upload', metavar='PORT', help='upload the program to the controller')
    action.add_argument('--run', action='store_true', help='run the program')
    parser.add_argument('--realtime', action='store_true',
                        help='run on the wall clock (the Linux console)')
    args = parser.parse_args(argv)
    try:
        generator = _generator(args)
        outdir = args.out or os.path.join(
            DEFAULT_OUT, generator.platform.id,
            sketch_name(os.path.splitext(os.path.basename(args.diagram))[0]))
        generator.write(outdir)
        _warnings(prog, generator)
        missing = places.missing_libraries(generator.platform, generator.libraries())
        if missing:
            return _error(prog, 'the libraries are not installed: {} (arduino-cli lib install '
                          '{})'.format(', '.join(missing), ' '.join(missing)))
        values = {'dir': os.path.abspath(outdir), 'sketch': generator.sketch,
                  'port': args.upload or ''}
        keys = ['build'] + (['upload'] if args.upload else []) + (['run'] if args.run else [])
        commands = [(key, places.command(generator.platform, key, values)) for key in keys]
        for key, command in commands[1:]:
            if command is None:
                return _error(prog, 'the platform {} has no {} command'.format(
                    generator.platform.id, key))
        for key, command in commands:
            if command is None:
                continue
            if key == 'run':
                return places.run(command + (['--realtime'] if args.realtime else []))
            code = places.run(command)
            if code != 0:
                return _error(prog, 'the {} failed ({})'.format(key, code))
    except (GeneratorError, ManifestError, OSError) as e:
        return _error(prog, e)
    return 0


def check(argv=None):
    from hsmc import check as checker  # pylint: disable=import-outside-toplevel
    return checker.run(argv)


def plugin(argv=None):
    from hsmc import plugin as installer  # pylint: disable=import-outside-toplevel
    return installer.run(argv)


COMMANDS = {'gencode': gencode, 'build': build, 'check': check, 'plugin': plugin}


def main(argv=None):
    """python3 -m hsmc COMMAND ...: the commands without their wrappers."""
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in COMMANDS:
        print('usage: python3 -m hsmc {} ...'.format('|'.join(COMMANDS)), file=sys.stderr)
        return 2
    return COMMANDS[argv[0]](argv[1:])
