# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The Arduino IDE export: the sketch folder with the installed libraries copied into it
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
import re
import shutil

from hsmc import arduino
from hsmc.gencode import sketch_name
from hsmc.manifest import ManifestError

# the IDE compiles this folder of a sketch with its subfolders (IDE 1.6.10 and later)
SOURCES = 'src'
README = 'README.txt'
NOTICES = re.compile(r'^(LICEN[CS]E|COPYING|README)|^library\.properties$', re.IGNORECASE)


def _copy(library, target):
    for name in library.files():
        path = os.path.join(target, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        shutil.copyfile(os.path.join(library.root, name), path)
    for name in sorted(os.listdir(library.path)):
        if NOTICES.match(name) and os.path.isfile(os.path.join(library.path, name)):
            shutil.copyfile(os.path.join(library.path, name), os.path.join(target, name))


def _rewrite(directory, headers):
    """Point the includes of the copied headers at the copies."""
    for top, dirs, files in os.walk(directory):
        dirs.sort()
        for name in sorted(files):
            if not name.endswith(arduino.PROGRAM_SUFFIXES):
                continue
            path = os.path.join(top, name)

            def relative(match, top=top):
                # <header> never looks beside the file, "header" does
                header = match.group(3)
                if header not in headers or (match.group(2) == '"' and
                                             os.path.isfile(os.path.join(top, header))):
                    return match.group(0)
                target = os.path.relpath(headers[header], top).replace(os.sep, '/')
                return '{}"{}"'.format(match.group(1), target)

            with open(path, encoding='utf-8', errors='surrogateescape') as source:
                text = source.read()
            changed = arduino.INCLUDE.sub(relative, text)
            if changed != text:
                with open(path, 'w', encoding='utf-8', errors='surrogateescape') as out:
                    out.write(changed)


def _readme(generator, sketch, copied):
    lines = ['{}: the Arduino IDE sketch of the diagram {}, written by hsm-to-c.'.format(
                 sketch, os.path.basename(generator.diagram)),
             '',
             'Open {}.ino in the Arduino IDE (1.8 or 2.x), choose the board {}'.format(
                 sketch, generator.platform.arduino['board']),
             '(Tools > Board) and upload it.',
             '']
    if copied:
        lines.append('The libraries copied with their licenses:')
        lines += ['  {} - {}/{}'.format(library.title, SOURCES, library.name) for library in copied]
    else:
        lines.append('No libraries are copied: the sketch needs none or only those of the IDE.')
    return '\n'.join(lines) + '\n'


def export(generator, folder):
    """Write the sketch into folder/<sketch>: (its directory, the copied libraries)."""
    platform = generator.platform
    if platform.arduino is None:
        raise ManifestError("the platform {} has no Arduino IDE export".format(platform.id))
    sketch = sketch_name(os.path.splitext(os.path.basename(generator.diagram))[0])
    directory = os.path.join(folder, sketch)
    generator.write(directory, toolchains=False)
    libraries, missing = arduino.resolve(platform, directory, generator.libraries())
    if missing:
        raise ManifestError("the Arduino libraries are not installed: {} ({})".format(
            ', '.join(missing), arduino.install_hint(missing)))
    copied = [library for library in libraries if not library.bundled]
    headers = {}
    for library in copied:
        target = os.path.join(directory, SOURCES, library.name)
        _copy(library, target)
        for header in sorted(library.headers):
            headers.setdefault(header, os.path.join(target, header))
    _rewrite(directory, headers)
    with open(os.path.join(directory, README), 'w', encoding='utf-8') as out:
        out.write(_readme(generator, sketch, copied))
    return directory, copied
