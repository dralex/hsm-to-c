# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The places: the platforms, the dispatcher sources, the project HAL; the commands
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
import site
import string
import subprocess
import sys

from hsmc.manifest import ManifestError, Platform, PLATFORM_FILE

PLATFORMS_ENV = 'HSMC_PLATFORMS_DIR'
DISPATCHER_ENV = 'HSMC_DISPATCHER_DIR'
DISPATCHER_FILES = ('hsm.h', 'hsm.c')
HAL_DIR = 'hal'
ARDUINO_CLI = 'arduino-cli'
FQBN_OPTION = '--fqbn'
# the source tree of this tool, when it runs from one
SOURCE_TREE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# the prefixes of the installed data: this Python, the user base, the system
SHARE_PREFIXES = (sys.prefix, site.getuserbase(), '/usr/local', '/usr')


def _share(name):
    return [os.path.join(prefix, 'share', name) for prefix in SHARE_PREFIXES]


def platform_dirs():
    """The directories holding the platforms, in the search order."""
    dirs = [os.environ[PLATFORMS_ENV]] if os.environ.get(PLATFORMS_ENV) else []
    dirs.append(os.path.join(SOURCE_TREE, 'platforms'))
    dirs += [os.path.join(d, 'platforms') for d in _share('hsm-to-c')]
    return dirs


def platforms():
    """The identifiers of the known platforms."""
    found = []
    for directory in platform_dirs():
        if os.path.isdir(directory):
            for name in sorted(os.listdir(directory)):
                if os.path.isfile(os.path.join(directory, name, PLATFORM_FILE)) \
                   and name not in found:
                    found.append(name)
    return found


def load_platform(ident, warnings):
    for directory in platform_dirs():
        path = os.path.join(directory, ident)
        if os.path.isfile(os.path.join(path, PLATFORM_FILE)):
            platform = Platform(path, warnings)
            if platform.id != ident:
                raise ManifestError("{}: the platform '{}', not '{}'".format(
                    path, platform.id, ident))
            return platform
    raise ManifestError("unknown platform '{}', the known ones: {}".format(
        ident, ', '.join(platforms()) or 'none'))


def dispatcher_dir():
    """The directory of the dispatcher sources."""
    dirs = [os.environ[DISPATCHER_ENV]] if os.environ.get(DISPATCHER_ENV) else []
    dirs += _share('hsm-dispatcher-c')
    dirs.append(os.path.join(os.path.dirname(SOURCE_TREE), 'hsm-dispatcher-c'))
    for directory in dirs:
        if all(os.path.isfile(os.path.join(directory, f)) for f in DISPATCHER_FILES):
            return directory
    raise ManifestError("no dispatcher sources (hsm.c, hsm.h) in {}; install hsm-dispatcher-c "
                        "or set {}".format(', '.join(dirs), DISPATCHER_ENV))


def project_dir(diagram, project=None):
    """The project directory: given, or the directory of the diagram, or its
    parent, the first holding the HAL directory."""
    if project is not None:
        return project
    directory = os.path.dirname(os.path.abspath(diagram))
    for candidate in (directory, os.path.dirname(directory)):
        if os.path.isdir(os.path.join(candidate, HAL_DIR)):
            return candidate
    return directory


def hal_file(directory, platform):
    return os.path.join(directory, HAL_DIR, platform + '.json')


def command(platform, key, values):
    """The command of the platform with its placeholders replaced, None when
    the platform has none."""
    argv = platform.commands.get(key)
    if argv is None:
        return None
    return [string.Template(arg).substitute(values) for arg in argv]


class ToolError(ManifestError):
    """A tool of the platform cannot be run."""


def run(argv, cwd=None, stdin=None):
    """Run a command with the standard output of this process; the exit code."""
    try:
        return subprocess.call(argv, cwd=cwd, stdin=stdin)
    except OSError as e:
        raise ToolError("cannot run {}: {}".format(argv[0], e.strerror)) from e


def run_captured(argv, cwd=None):
    """Run a command, its output passed through and kept: (code, output)."""
    try:
        process = subprocess.Popen(argv, cwd=cwd, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, errors='replace')
    except OSError as e:
        raise ToolError("cannot run {}: {}".format(argv[0], e.strerror)) from e
    lines = []
    for line in process.stdout:
        sys.stdout.write(line)
        sys.stdout.flush()
        lines.append(line)
    return process.wait(), ''.join(lines)


def detect_port(platform):
    """The serial port of the one board of the platform that arduino-cli finds."""
    upload = platform.commands.get('upload') or ['']
    if os.path.basename(upload[0]) != ARDUINO_CLI or FQBN_OPTION not in upload[:-1]:
        raise ManifestError("the platform {} cannot detect its port: give the port".format(
            platform.id))
    fqbn = upload[upload.index(FQBN_OPTION) + 1]
    try:
        output = subprocess.run([upload[0], 'board', 'list', '--format', 'json'], check=True,
                                capture_output=True, text=True).stdout
    except OSError as e:
        raise ToolError("cannot run {}: {}".format(upload[0], e.strerror)) from e
    except subprocess.CalledProcessError as e:
        raise ManifestError("cannot list the boards: {}".format(e.stderr.strip())) from e
    try:
        data = json.loads(output or '{}')
    except ValueError as e:
        raise ManifestError("cannot read the board list: {}".format(e)) from e
    # the format of arduino-cli 1.x, a list in the older versions
    ports = data.get('detected_ports', []) if isinstance(data, dict) else data
    found, seen = [], []
    for item in ports:
        address = (item.get('port') or {}).get('address')
        boards = item.get('matching_boards') or []
        if not address:
            continue
        names = ', '.join(b.get('name', '?') for b in boards)
        seen.append('{} ({})'.format(address, names) if names else address)
        if any(b.get('fqbn') == fqbn for b in boards):
            found.append(address)
    if len(found) == 1:
        return found[0]
    if not found:
        raise ManifestError("no {} board is connected; the ports: {}".format(
            fqbn, '; '.join(seen) or 'none'))
    raise ManifestError("several {} boards are connected ({}): give the port".format(
        fqbn, ', '.join(found)))


def missing_libraries(platform, libraries):
    """The Arduino libraries not installed, for a platform built by arduino-cli."""
    build = platform.commands.get('build') or ['']
    if not libraries or os.path.basename(build[0]) != ARDUINO_CLI:
        return []
    try:
        output = subprocess.run([build[0], 'lib', 'list', '--format', 'json'], check=True,
                                capture_output=True, text=True).stdout
        data = json.loads(output or '{}')
    except (OSError, subprocess.CalledProcessError, ValueError) as e:
        raise ManifestError("cannot list the Arduino libraries: {}".format(e)) from e
    # the format of arduino-cli 1.x, a list in the older versions
    items = data.get('installed_libraries', []) if isinstance(data, dict) else data
    installed = {item.get('library', {}).get('name') for item in items}
    return [name for name in libraries if name not in installed]
