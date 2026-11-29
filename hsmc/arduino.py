# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The Arduino boards: the libraries found on disk, the upload port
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

import functools
import glob
import json
import os
import re
import shutil
import subprocess

from hsmc import platform as places
from hsmc.manifest import ManifestError

ARDUINO_CLI = 'arduino-cli'
LIBRARIES_ENV = 'HSMC_LIBRARIES'
ARDUINO_DIR = 'ARDUINO_DIR'
SOURCE_SUFFIXES = ('.c', '.cpp', '.S')
HEADER_SUFFIXES = ('.h', '.hpp')
PROGRAM_SUFFIXES = SOURCE_SUFFIXES + HEADER_SUFFIXES + ('.ino',)
SOURCES_1_5 = 'src'                    # the 1.5 library format: compiled recursively
UTILITY_1_0 = 'utility'                # the 1.0 format: the directory and this one
PROPERTIES = 'library.properties'
INCLUDE = re.compile(r'^(\s*#\s*include\s*)([<"])([^>"]+)[>"]', re.MULTILINE)
SYSFS = '/sys'
DEV = '/dev'
TIMEOUT_S = 60
DIALOUT_HINT = 'add the user to the group dialout (sudo usermod -a -G dialout $USER) and log in again'


class Library:
    """An Arduino library directory of the 1.5 format (src/) or of the 1.0 one."""

    def __init__(self, path, bundled):
        self.path = path
        self.bundled = bundled
        self.name = os.path.basename(path)
        self.title = self.name
        try:
            with open(os.path.join(path, PROPERTIES), encoding='utf-8', errors='replace') as f:
                for line in f:
                    key, _, value = line.partition('=')
                    if key.strip() == 'name' and value.strip():
                        self.title = value.strip()
        except OSError:
            pass
        sources = os.path.join(path, SOURCES_1_5)
        self.recursive = os.path.isdir(sources)
        self.root = sources if self.recursive else path
        try:
            self.headers = {f for f in os.listdir(self.root) if f.endswith(HEADER_SUFFIXES)}
        except OSError:
            self.headers = set()

    def names(self):
        """The directory name and the name of library.properties, as installed."""
        return {self.name, self.title.replace(' ', '_')}

    def files(self):
        """The source and header files, relative to the root."""
        found = []
        if self.recursive:
            for top, dirs, files in os.walk(self.root):
                dirs[:] = sorted(d for d in dirs if not d.startswith('.'))
                found += [os.path.relpath(os.path.join(top, f), self.root) for f in files]
        else:
            for sub in ('', UTILITY_1_0):
                directory = os.path.join(self.root, sub)
                if os.path.isdir(directory):
                    found += [os.path.join(sub, f) for f in os.listdir(directory)
                              if os.path.isfile(os.path.join(directory, f))]
        return sorted(f for f in found if f.endswith(SOURCE_SUFFIXES + HEADER_SUFFIXES))

    def includes(self):
        """The include directories of the compiler."""
        utility = os.path.join(self.root, UTILITY_1_0)
        return [self.root] + ([utility] if not self.recursive and os.path.isdir(utility) else [])

    def sources(self):
        return [os.path.join(self.root, f) for f in self.files() if f.endswith(SOURCE_SUFFIXES)]


def _cli_value(key):
    try:
        result = subprocess.run([ARDUINO_CLI, 'config', 'get', key, '--format', 'json'],
                                capture_output=True, text=True, timeout=TIMEOUT_S, check=False)
        value = json.loads(result.stdout) if result.returncode == 0 else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        value = None
    return value if isinstance(value, str) and value else None


@functools.lru_cache(maxsize=None)
def cli_directories():
    """(user, data): the directories of arduino-cli, None when it does not tell."""
    if shutil.which(ARDUINO_CLI) is None:
        return None, None
    user, data = _cli_value('directories.user'), _cli_value('directories.data')
    if user is None or data is None:
        # the versions before 'config get' dump the whole configuration
        try:
            result = subprocess.run([ARDUINO_CLI, 'config', 'dump', '--format', 'json'],
                                    capture_output=True, text=True, timeout=TIMEOUT_S, check=False)
            dump = json.loads(result.stdout or '{}')
        except (OSError, ValueError, subprocess.TimeoutExpired):
            dump = {}
        dump = dump.get('config', dump) if isinstance(dump, dict) else {}
        directories = dump.get('directories', {}) if isinstance(dump, dict) else {}
        user = user or directories.get('user')
        data = data or directories.get('data')
    return user, data


def _version(path):
    return [int(part) if part.isdigit() else 0
            for part in re.split(r'[.-]', os.path.basename(os.path.dirname(path)))]


def library_dirs(platform, packaged=False):
    """The library directories in the search order: (directory, bundled);
    packaged: the core libraries of ARDUINO_DIR only, not of arduino-cli."""
    dirs = [(d, False) for d in os.environ.get(LIBRARIES_ENV, '').split(os.pathsep) if d]
    user, data = cli_directories()
    if user:
        dirs.append((os.path.join(user, 'libraries'), False))
    home = os.path.expanduser('~')
    dirs += [(os.path.join(home, 'Arduino', 'libraries'), False),
             (os.path.join(home, 'sketchbook', 'libraries'), False)]
    arduino_dir = places.environment(platform.toolchains).get(ARDUINO_DIR)
    if arduino_dir:
        dirs += [(os.path.join(arduino_dir, 'hardware', 'arduino', 'avr', 'libraries'), True),
                 (os.path.join(arduino_dir, 'libraries'), True)]
    if data and not packaged and platform.arduino is not None:
        packager, architecture = (platform.arduino['fqbn'].split(':') + ['', ''])[:2]
        cores = glob.glob(os.path.join(data, 'packages', packager, 'hardware', architecture,
                                       '*', 'libraries'))
        dirs += [(d, True) for d in sorted(cores, key=_version, reverse=True)]
    unique, seen = [], set()
    for directory, bundled in dirs:
        key = os.path.realpath(directory)
        if key not in seen and os.path.isdir(directory):
            seen.add(key)
            unique.append((directory, bundled))
    return unique


def _included(path):
    try:
        with open(path, encoding='utf-8', errors='replace') as source:
            return [m.group(3) for m in INCLUDE.finditer(source.read())]
    except OSError:
        return []


def resolve(platform, directory, declared, packaged=False):
    """The libraries the program in the directory needs: (libraries, the
    declared names not found)."""
    candidates = []
    for path, bundled in library_dirs(platform, packaged):
        for entry in sorted(os.listdir(path)):
            if not entry.startswith('.') and os.path.isdir(os.path.join(path, entry)):
                candidates.append(Library(os.path.join(path, entry), bundled))
    selected, missing, queue = [], [], []

    def add(library):
        if not any(s.names() & library.names() for s in selected):
            selected.append(library)
            queue.extend(os.path.join(library.root, f) for f in library.files())

    def giver(header):
        holding = [c for c in candidates if header in c.headers]
        named = [c for c in holding if os.path.splitext(header)[0] in c.names()]
        return (named or holding or [None])[0]

    for name in declared:
        found = [c for c in candidates if name in c.names()]
        if found:
            add(found[0])
        else:
            missing.append(name)
    queue.extend(os.path.join(directory, f) for f in sorted(os.listdir(directory))
                 if f.endswith(PROGRAM_SUFFIXES))
    scanned = set()
    while queue:
        path = queue.pop(0)
        if path in scanned:
            continue
        scanned.add(path)
        for header in _included(path):
            if os.path.isfile(os.path.join(os.path.dirname(path), header)) or \
               os.path.isfile(os.path.join(directory, header)) or \
               any(header in s.headers for s in selected):
                continue
            library = giver(header)
            if library is not None:
                add(library)
    return selected, missing


def install_hint(names):
    return ("the Library Manager of the Arduino IDE, 'arduino-cli lib install {}' or unpacked "
            "into ~/Arduino/libraries".format(' '.join(names)))


def missing_libraries(libraries):
    """The libraries arduino-cli does not have."""
    if not libraries:
        return []
    try:
        output = subprocess.run([ARDUINO_CLI, 'lib', 'list', '--format', 'json'], check=True,
                                capture_output=True, text=True, timeout=TIMEOUT_S).stdout
        data = json.loads(output or '{}')
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired, ValueError) as e:
        raise ManifestError("cannot list the Arduino libraries: {}".format(e)) from e
    # the format of arduino-cli 1.x, a list in the older versions
    items = data.get('installed_libraries', []) if isinstance(data, dict) else data
    installed = {item.get('library', {}).get('name') for item in items}
    return [name for name in libraries if name not in installed]


# ----------------------------------------------------------------------------
# the upload port

def _cli_ports(board):
    """The serial ports arduino-cli lists: (port, of the board, USB, label)."""
    try:
        output = subprocess.run([ARDUINO_CLI, 'board', 'list', '--format', 'json'], check=True,
                                capture_output=True, text=True, timeout=TIMEOUT_S).stdout
    except OSError as e:
        raise places.ToolError("cannot run {}: {}".format(ARDUINO_CLI, e.strerror)) from e
    except subprocess.TimeoutExpired as e:
        raise ManifestError("cannot list the boards: {}".format(e)) from e
    except subprocess.CalledProcessError as e:
        raise ManifestError("cannot list the boards: {}".format(e.stderr.strip())) from e
    try:
        data = json.loads(output or '{}')
    except ValueError as e:
        raise ManifestError("cannot read the board list: {}".format(e)) from e
    # the format of arduino-cli 1.x, a list in the older versions
    items = data.get('detected_ports', []) if isinstance(data, dict) else data
    ports = []
    for item in items:
        port = item.get('port') or {}
        address = port.get('address')
        if not address or port.get('protocol', 'serial') != 'serial':
            continue
        boards = item.get('matching_boards') or []
        names = ', '.join(b.get('name', '?') for b in boards)
        usb = 'vid' in (port.get('properties') or {})
        ports.append((address, any(b.get('fqbn') == board['fqbn'] for b in boards), usb,
                      '{} ({})'.format(address, names) if names else address))
    return ports


def usb_ports(sysfs=SYSFS, dev=DEV):
    """The tty devices with a USB parent: (port, vid:pid, the product)."""
    base = os.path.join(sysfs, 'class', 'tty')
    top = os.path.realpath(sysfs)
    try:
        names = sorted(os.listdir(base))
    except OSError:
        return []
    found = []
    for name in names:
        device = os.path.join(base, name, 'device')
        path = os.path.realpath(device) if os.path.exists(device) else top
        while path.startswith(top + os.sep):
            ident = [_read(os.path.join(path, f)) for f in ('idVendor', 'idProduct')]
            if all(ident):
                product = ' '.join(filter(None, [_read(os.path.join(path, f))
                                                 for f in ('manufacturer', 'product')]))
                found.append((os.path.join(dev, name), ':'.join(ident).lower(), product))
                break
            path = os.path.dirname(path)
    return found


def _read(path):
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            return f.read().strip()
    except OSError:
        return ''


def detect_port(platform, toolchain, sysfs=SYSFS, dev=DEV):
    """The serial port of the one board of the platform; else of the one USB
    serial converter (a clone board)."""
    board = platform.arduino
    if board is None:
        raise ManifestError("the platform {} cannot detect its port: give the port".format(
            platform.id))
    if ARDUINO_CLI in toolchain.requires:
        ports = _cli_ports(board)
    else:
        ports = [(port, ident in board['usb'], True,
                  '{} ({} {})'.format(port, ident, product) if product else
                  '{} ({})'.format(port, ident))
                 for port, ident, product in usb_ports(sysfs, dev)]
    boards = [p for p in ports if p[1]]
    if len(boards) == 1:
        return boards[0][0]
    if boards:
        raise ManifestError("several {} boards are connected ({}): give the port".format(
            board['board'], ', '.join(p[0] for p in boards)))
    usb = [p for p in ports if p[2]]
    if len(usb) == 1:
        return usb[0][0]
    if usb:
        raise ManifestError("several serial ports, none known as {}: give the port ({})".format(
            board['board'], '; '.join(p[3] for p in usb)))
    raise ManifestError("no {} is connected; the ports: {}".format(
        board['board'], '; '.join(p[3] for p in ports) or 'none'))


def check_port(port):
    """A serial port the user can write."""
    if not port.startswith(os.sep):
        return                         # not a device file: the uploader knows it
    if not os.path.exists(port):
        raise ManifestError("no port {}".format(port))
    if not os.access(port, os.R_OK | os.W_OK):
        raise ManifestError("no access to {}: {}".format(port, DIALOUT_HINT))
