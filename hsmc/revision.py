# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The build of a program: its diagram in the project and the git commit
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

# the marker of a Cyberiada project (the PROJECT.md of CyberiadaPro)
PROJECT_FILE = 'CYBERIADA.md'
UNKNOWN = 'unknown'
DIRTY = '+'
TIMEOUT_S = 10


def _git(git, folder, *args):
    """The output of git in the folder; None when it fails."""
    try:
        result = subprocess.run([git, '-C', folder] + list(args), capture_output=True,
                                text=True, stdin=subprocess.DEVNULL, timeout=TIMEOUT_S,
                                check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def project_folder(path, top):
    """The folder of the nearest CYBERIADA.md up to the work tree top; else the top."""
    folder = os.path.dirname(path)
    while True:
        if os.path.isfile(os.path.join(folder, PROJECT_FILE)):
            return folder
        parent = os.path.dirname(folder)
        if folder == top or parent == folder:
            return top
        folder = parent


def build_id(diagram):
    """CYB_BUILD: '<the diagram in its project> <commit>', '+' after the commit
    when the diagram or a tracked file of the project differs from it;
    '<file name> unknown' outside git."""
    path = os.path.realpath(diagram)
    unknown = '{} {}'.format(os.path.basename(path), UNKNOWN)
    git = shutil.which('git')
    if git is None:
        return unknown
    folder = os.path.dirname(path)
    top = _git(git, folder, 'rev-parse', '--show-toplevel')
    commit = _git(git, folder, 'rev-parse', 'HEAD')
    if not top or not commit:
        return unknown
    top = os.path.realpath(top)
    project = project_folder(path, top)
    changed = _git(git, top, 'status', '--porcelain', '--untracked-files=no', '--',
                   os.path.relpath(project, top))
    tracked = _git(git, top, 'ls-files', '--error-unmatch', '--', os.path.relpath(path, top))
    dirty = changed is None or changed != '' or tracked is None
    return '{} {}{}'.format(os.path.relpath(path, project).replace(os.sep, '/'), commit,
                            DIRTY if dirty else '')
