# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The boards uploaded by a copy to their USB drive (the micro:bit): the drive
#  found, the flashing waited for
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
import re
import shutil
import string
import subprocess
import time

from hsmc.manifest import ManifestError

MOUNTS = '/proc/self/mounts'
BY_LABEL = '/dev/disk/by-label'
UDISKSCTL = 'udisksctl'
VOLUMES = '/Volumes'
FAIL_FILE = 'FAIL.TXT'
WAIT_S = 20.0
POLL_S = 0.5
MOUNT_TIMEOUT_S = 30
OCTAL = re.compile(r'\\([0-7]{3})')


def _unescape(field):
    """A field of the mounts file: a space is \\040."""
    return OCTAL.sub(lambda m: chr(int(m.group(1), 8)), field)


def volumes(drive, system=None, root=VOLUMES):
    """The directories the drive may have on a system without the mounts file: the
    volumes of its label (macOS), the drive letters after C (Windows)."""
    system = system or host.system()
    if system == 'Windows':
        return [letter + ':/' for letter in string.ascii_uppercase[3:]]
    if system == 'Darwin' and os.path.isdir(root):
        # a second volume of the label is 'MICROBIT 1'
        return [os.path.join(root, name) for name in sorted(os.listdir(root))
                if re.fullmatch(re.escape(drive['label']) + r'( \d+)?', name)]
    return []


def mounted(drive, mounts=MOUNTS, by_label=BY_LABEL):
    """The mounted directories of the drive: holding the marker, named after
    the label or mounted from the device of the label."""
    if not os.path.exists(mounts):
        return [d for d in volumes(drive)
                if os.path.isfile(os.path.join(d, drive['marker'] or ''))]
    device = os.path.realpath(os.path.join(by_label, drive['label']))
    found = []
    try:
        with open(mounts, encoding='utf-8', errors='replace') as source:
            lines = source.readlines()
    except OSError:
        return found
    for line in lines:
        fields = line.split()
        if len(fields) < 2:
            continue
        source, directory = _unescape(fields[0]), _unescape(fields[1])
        named = os.path.basename(directory) == drive['label']
        if not (named or os.path.realpath(source) == device):
            continue
        if drive['marker'] and not os.path.isfile(os.path.join(directory, drive['marker'])):
            continue
        if directory not in found:
            found.append(directory)
    return found


def _mount(drive, by_label):
    """Mounts the drive by udisksctl (no root in a desktop session); its
    message when it fails."""
    device = os.path.join(by_label, drive['label'])
    if not os.path.exists(device):
        return None
    if shutil.which(UDISKSCTL) is None:
        return 'the drive {} is not mounted and {} is not found'.format(drive['label'],
                                                                        UDISKSCTL)
    try:
        result = subprocess.run([UDISKSCTL, 'mount', '-b', device], capture_output=True,
                                text=True, timeout=MOUNT_TIMEOUT_S, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        return '{} failed: {}'.format(UDISKSCTL, e)
    return None if result.returncode == 0 else (result.stderr or result.stdout).strip()


def find(drive, port=None, mounts=MOUNTS, by_label=BY_LABEL):
    """The directory of the drive: the one given, else the one mounted."""
    if port:
        if not os.path.isdir(port):
            raise ManifestError('no drive directory {}'.format(port))
        if not os.access(port, os.W_OK):
            raise ManifestError('the drive {} is not writable'.format(port))
        return port
    found = mounted(drive, mounts, by_label)
    problem = None
    if not found:
        problem = _mount(drive, by_label)
        found = mounted(drive, mounts, by_label)
    if len(found) == 1:
        return found[0]
    if found:
        raise ManifestError('several {} drives are mounted ({}): give the drive'.format(
            drive['label'], ', '.join(found)))
    raise ManifestError('no {} drive: connect the board{}'.format(
        drive['label'], '; ' + problem if problem else ''))


def program_file(drive, sketch):
    return string.Template(drive['file']).substitute(sketch=sketch)


def wait(directory, drive, sketch, mounts=MOUNTS, by_label=BY_LABEL, timeout=WAIT_S,
         sleep=time.sleep, clock=time.monotonic):
    """Waits for the board to flash the copied program and to mount its drive
    again, the program file gone; FAIL.TXT is an error. The warning when the
    drive is not back, else None."""
    name = program_file(drive, sketch)
    deadline = clock() + timeout
    while True:
        for candidate in [directory] + mounted(drive, mounts, by_label):
            back = os.path.isfile(os.path.join(candidate, drive['marker'])) and \
                not os.path.exists(os.path.join(candidate, name))
            if not back:
                continue
            failure = os.path.join(candidate, FAIL_FILE)
            if os.path.isfile(failure):
                with open(failure, encoding='utf-8', errors='replace') as source:
                    raise ManifestError('the board did not take the program: {}'.format(
                        ' '.join(source.read().split())))
            return None
        if clock() >= deadline:
            return 'the drive {} is not back in {:.0f} s: the board may still be flashing'.format(
                drive['label'], timeout)
        sleep(POLL_S)
