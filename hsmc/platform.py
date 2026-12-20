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

import os
import platform as host
import shutil
import site
import string
import subprocess
import sys

from hsmc.manifest import ManifestError, Platform, PLATFORM_FILE

PLATFORMS_ENV = 'HSMC_PLATFORMS_DIR'
# the platform that runs the diagrams of no platform
CONSOLE = 'LinuxConsole'
DISPATCHER_ENV = 'HSMC_DISPATCHER_DIR'
TOOLCHAIN_ENV = 'HSMC_TOOLCHAIN'
DISPATCHER_FILES = ('hsm.h', 'hsm.c')
HAL_DIR = 'hal'
PROBE_TIMEOUT_S = 60
EXE = '.exe'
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


def run_platform(ident, warnings):
    """The platform whose program runs a diagram of the platform: itself when
    it runs its programs, else its runOn; the console for no platform."""
    if not ident:
        return CONSOLE
    platform = load_platform(ident, warnings)
    if any(t.commands.get('run') for t in platform.toolchains):
        return ident
    if platform.run_on:
        return platform.run_on
    raise ManifestError("the platform {} runs no programs".format(ident))


def check_run_tools(toolchain):
    """The programs a run needs beyond the build are installed."""
    for program in toolchain.run_requires:
        if shutil.which(program) is None:
            hint = '; install: ' + toolchain.run_install if toolchain.run_install else ''
            raise ToolError('{} is not found{}'.format(program, hint))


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


def environment(toolchains):
    """The variables of the toolchains: the environment value, else the default."""
    values = {}
    for toolchain in toolchains:
        for name, default in toolchain.env.items():
            values.setdefault(name, os.environ.get(name) or default)
    return values


def command(toolchain, key, values):
    """The command of the toolchain with its placeholders replaced, None when
    it has none."""
    argv = toolchain.commands.get(key)
    if argv is None:
        return None
    values = dict(environment([toolchain]), **values)
    return [string.Template(arg).substitute(values) for arg in argv]


def executable(argv, system=None):
    """The command of a built program by its file: a compiler of Windows adds .exe."""
    program = argv[0]
    if (system or host.system()) == 'Windows' and os.path.dirname(program) \
       and not os.path.isfile(program) and os.path.isfile(program + EXE):
        return [program + EXE] + argv[1:]
    return argv


def probe(toolchain):
    """Why the toolchain is not installed; None when it is."""
    for program in toolchain.requires:
        if shutil.which(program) is None:
            return '{} is not found'.format(program)
    values = environment([toolchain])
    argv = [string.Template(arg).substitute(values) for arg in toolchain.probe.get('argv', [])]
    if argv:
        try:
            result = subprocess.run(argv, capture_output=True, text=True, errors='replace',
                                    timeout=PROBE_TIMEOUT_S, check=False)
        except (OSError, subprocess.TimeoutExpired) as e:
            return "'{}' failed: {}".format(' '.join(argv), e)
        if result.returncode != 0:
            return "'{}' failed (exit {}): {}".format(' '.join(argv), result.returncode,
                                                     (result.stderr or result.stdout).strip())
        if toolchain.probe.get('output', '') not in result.stdout:
            return "'{}' does not list {}".format(' '.join(argv), toolchain.probe['output'])
    files = [string.Template(f).substitute(values) for f in toolchain.probe.get('anyFile', [])]
    if files and not any(os.path.isfile(f) for f in files):
        return 'none of {} is found'.format(', '.join(files))
    return None


def select_toolchain(platform, ident=None):
    """The toolchain named (or by HSMC_TOOLCHAIN), else the first installed."""
    ident = ident or os.environ.get(TOOLCHAIN_ENV) or None
    toolchains = platform.toolchains
    if ident is not None:
        toolchains = [t for t in platform.toolchains if t.id == ident]
        if not toolchains:
            raise ManifestError("the platform {} has no toolchain '{}', only: {}".format(
                platform.id, ident, ', '.join(t.id for t in platform.toolchains)))
    reasons = []
    for toolchain in toolchains:
        reason = probe(toolchain)
        if reason is None:
            return toolchain
        hint = '; install: ' + toolchain.install if toolchain.install else ''
        reasons.append('{}: {}{}'.format(toolchain.id, reason, hint))
    raise ToolError('no toolchain of {} is installed:\n  {}'.format(platform.id,
                                                                  '\n  '.join(reasons)))


class ToolError(ManifestError):
    """A tool of the platform cannot be run."""


def run(argv, cwd=None, stdin=None, text=None):
    """Run a command with the standard output of this process, its input the
    file or the text; the exit code."""
    argv = executable(argv)
    try:
        if text is not None:
            return subprocess.run(argv, cwd=cwd, input=text, text=True, check=False).returncode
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
