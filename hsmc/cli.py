# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The commands: hsmc-gencode, hsmc-build, hsmc-export, hsmc-check, hsmc-new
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
from hsmc import arduino
from hsmc import drive
from hsmc import findings as found
from hsmc import platform as places
from hsmc.gencode import Generator, GeneratorError, read_meta, sketch_name
from hsmc.manifest import ManifestError

DEFAULT_OUT = 'build'
# the exit code of a missing tool
TOOL_MISSING = 3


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


def run_platform(args, warnings):
    """The platform of the program that runs the diagram (--run, the session)."""
    return places.run_platform(args.platform or read_meta(args.diagram)[0], warnings)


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
    parser.add_argument('--diagnostics', metavar='FILE',
                        help='write the findings by element as the diagnostics file of the editor')
    parser.add_argument('--toolchain', metavar='ID',
                        help='the toolchain of the platform; the first one installed by default')
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--upload', action='store_true',
                        help='upload the program to the controller (the Linux console: name it)')
    action.add_argument('--run', action='store_true', help='run the program')
    parser.add_argument('--realtime', action='store_true',
                        help='run on the wall clock (the Linux console)')
    parser.add_argument('--port', metavar='PORT',
                        help='the port of --upload (the drive directory of a micro:bit); the one '
                        'of the connected board by default')
    parser.add_argument('--input', metavar='FILE', help='the input of the program run by --run')
    args = parser.parse_args(argv)
    if args.input is not None and not args.run:
        parser.error('--input needs --run')
    if args.port and not args.upload:
        parser.error('--port needs --upload')
    findings = []
    try:
        return _build(prog, args, findings)
    finally:
        if args.diagnostics is not None:
            found.write(args.diagnostics, findings)


def _build(prog, args, findings):
    try:
        if args.run:
            args.platform = run_platform(args, [])
        generator = _generator(args)
        outdir = args.out or os.path.join(
            DEFAULT_OUT, generator.platform.id,
            sketch_name(os.path.splitext(os.path.basename(args.diagram))[0]))
        generator.write(outdir)
    except (GeneratorError, ManifestError, OSError) as e:
        findings.append(found.error_finding(e))
        return _error(prog, e)
    _warnings(prog, generator)
    findings.extend(found.generator_findings(generator))
    platform = generator.platform
    try:
        toolchain = places.select_toolchain(platform, args.toolchain)
        if len(platform.toolchains) > 1:
            print('{}: the toolchain {}'.format(prog, toolchain.id))
        _check_libraries(generator, toolchain)
        upload, port = _upload_port(prog, args, platform, toolchain)
        if args.run and args.realtime and platform.run_end is not None:
            raise ManifestError('--realtime: the program of {} runs on its emulator'.format(
                platform.id))
        values = {'dir': os.path.abspath(outdir), 'sketch': generator.sketch, 'port': port or '',
                  'fqbn': platform.arduino['fqbn'] if platform.arduino else ''}
        keys = ['build'] + (['upload'] if upload else []) + (['run'] if args.run else [])
        commands = [(key, places.command(toolchain, key, values)) for key in keys]
        for key, command in commands:
            if command is None:
                continue
            if key == 'build':
                code, output = places.run_captured(command)
                findings.extend(found.compiler_findings(generator, output, code))
            elif key == 'run':
                command += ['--realtime'] if args.realtime else []
                if args.input is None:
                    return places.run(command)
                with open(args.input, encoding='utf-8') as source:
                    if platform.run_end is not None:
                        return places.run(command, text=source.read() + platform.run_end)
                    return places.run(command, stdin=source)
            else:
                code = places.run(command)
            if code != 0:
                return _error(prog, 'the {} failed ({})'.format(key, code))
            if key == 'upload' and platform.drive is not None:
                warning = drive.wait(port, platform.drive, generator.sketch)
                print('{}: {}'.format(prog, warning or 'the board took the program'))
        if args.upload and not upload:
            print('{}: the program runs on this computer: {}'.format(
                prog, ' '.join(places.command(toolchain, 'run', values))))
    except places.ToolError as e:
        findings.append(found.error_finding(e, found.RULE_TOOLCHAIN))
        _error(prog, e)
        return TOOL_MISSING
    except (ManifestError, OSError) as e:
        findings.append(found.error_finding(e))
        return _error(prog, e)
    return 0


def _upload_port(prog, args, platform, toolchain):
    """(upload, port): a program of this computer has nothing to upload, the build
    names it (D24); the drive or the port of the board."""
    here = (args.upload and toolchain.commands.get('upload') is None
            and toolchain.commands.get('run') is not None)
    upload = args.upload and not here
    for key, wanted in (('upload', upload), ('run', args.run)):
        if wanted and toolchain.commands.get(key) is None:
            raise ManifestError('the platform {} has no {} command'.format(platform.id, key))
    if args.run:
        places.check_run_tools(toolchain)
    port = args.port
    if upload and platform.drive is not None:
        port = drive.find(platform.drive, port)
        print('{}: the drive {}'.format(prog, port))
    elif upload:
        if not port:
            port = arduino.detect_port(platform, toolchain)
            print('{}: the port {}'.format(prog, port))
        arduino.check_port(port)
    return upload, port


def _check_libraries(generator, toolchain):
    """The Arduino libraries of the program are where the toolchain takes them."""
    if generator.platform.arduino is None:
        return
    if arduino.ARDUINO_CLI in toolchain.requires:
        missing = arduino.missing_libraries(generator.libraries())
        hint = 'arduino-cli lib install ' + ' '.join(missing)
    else:
        missing = generator.missing_libraries
        hint = arduino.install_hint(missing)
    if missing:
        raise ManifestError('the Arduino libraries are not installed: {} ({})'.format(
            ', '.join(missing), hint))


def export(argv=None):
    from hsmc import export as exporter  # pylint: disable=import-outside-toplevel
    prog = 'hsmc-export'
    parser = make_parser(prog, 'Write the Arduino IDE sketch of a diagram, its libraries copied')
    parser.add_argument('folder', help='the folder receiving the sketch folder')
    args = parser.parse_args(argv)
    try:
        generator = _generator(args)
        directory, copied = exporter.export(generator, args.folder)
    except (GeneratorError, ManifestError, OSError) as e:
        return _error(prog, e)
    _warnings(prog, generator)
    print('{}: the sketch {}{}'.format(prog, directory, ''.join(
        '; the library {} copied'.format(library.title) for library in copied)))
    return 0


def check(argv=None):
    from hsmc import check as checker  # pylint: disable=import-outside-toplevel
    return checker.run(argv)


def plugin(argv=None):
    from hsmc import plugin as installer  # pylint: disable=import-outside-toplevel
    return installer.run(argv)


def session(argv=None):
    from hsmc import session as served  # pylint: disable=import-outside-toplevel
    return served.run(argv)


def monitor(argv=None):
    from hsmc import monitor as watched  # pylint: disable=import-outside-toplevel
    return watched.run(argv)


def new(argv=None):
    from hsmc import project  # pylint: disable=import-outside-toplevel
    return project.run(argv)


COMMANDS = {'gencode': gencode, 'build': build, 'export': export, 'check': check,
            'new': new, 'plugin': plugin, 'session': session,
            'monitor': monitor}


def main(argv=None):
    """python3 -m hsmc COMMAND ...: the commands without their wrappers."""
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in COMMANDS:
        print('usage: python3 -m hsmc {} ...'.format('|'.join(COMMANDS)), file=sys.stderr)
        return 2
    return COMMANDS[argv[0]](argv[1:])
