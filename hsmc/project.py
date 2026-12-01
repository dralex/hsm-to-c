# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The new project: the folder, the diagram of the platform, the git repository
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
import shutil
import subprocess
import sys

import hsmd.reader
from hsmd import conventions

from hsmc import VERSION
from hsmc import platform as places
from hsmc.gencode import LANGUAGE, SECTION_TITLES

DEFAULT_PLATFORM = 'ArduinoUno'
DIAGRAM_EXTENSION = '.graphml'
STATE_NAME = 'State'
# the empty comment: CyberiadaML reads no comment without a text
EMPTY_BODY = ' '
# the program directory and the IDE export of the editor plugin
GITIGNORE = 'build/\narduino/\n'
# not in a folder name on any system, Windows being the strictest
FORBIDDEN = '/\\:*?"<>|'

# the drawing, as CGML 1.0 writes it: the top left corners within the machine
MACHINE = (420, 360)
COMMENT = (20, 44, 240, 80)
INITIAL = (120, 174)
STATE = (20, 214, 200, 110)


class ProjectError(Exception):
    pass


def check_name(name):
    """Why the name is not a folder name; None when it is one."""
    if not name.strip():
        return 'the project name is empty'
    if name in ('.', '..'):
        return "'{}' is not a folder name".format(name)
    if any(c in FORBIDDEN or ord(c) < 32 for c in name):
        return "the project name '{}' holds one of {} or a control character".format(
            name, ' '.join(FORBIDDEN))
    return None


def _rect(backend, left, top, width, height):
    # the library takes the centres, from the centre of the machine
    return backend.Rect(left + (width - MACHINE[0]) // 2, top + (height - MACHINE[1]) // 2,
                        width, height)


def _point(backend, left, top):
    return backend.Point(left - MACHINE[0] // 2, top - MACHINE[1] // 2)


def write_diagram(path, name, platform):
    """The diagram of a new project: an initial pseudostate, a state, an empty Global
    Initialization comment."""
    backend = hsmd.reader.CyberiadaML
    document = backend.Document()
    machine = document.new_state_machine(name, backend.Rect(0, 0, *MACHINE))
    meta = document.get_meta()
    meta.set_string('platform', platform)
    meta.set_string('platformLanguage', LANGUAGE)
    document.new_formal_comment(machine, SECTION_TITLES[conventions.SECTION_INIT], EMPTY_BODY,
                                _rect(backend, *COMMENT))
    initial = document.new_initial(machine, _point(backend, *INITIAL))
    state = document.new_state(machine, STATE_NAME, backend.Action(), _rect(backend, *STATE))
    document.new_transition(machine, backend.TransitionType.transitionExternal, initial, state,
                            backend.Action(backend.ActionType.actionTransition))
    backend.LocalDocument(document, path, backend.DocumentFormat.formatCyberiada10).save()


def git_init(folder):
    """The notice of the repository."""
    git = shutil.which('git')
    if not git:
        return 'git is not found: the project has no repository'
    result = subprocess.run([git, 'init', '-q', folder], capture_output=True, text=True,
                            stdin=subprocess.DEVNULL, check=False)
    if result.returncode != 0:
        return 'git init failed, the project has no repository: {}'.format(
            ' '.join(result.stderr.split()))
    return 'the git repository is initialized'


def create(folder, name, platform=DEFAULT_PLATFORM):
    """Makes folder/name; returns the path of the diagram and the notice of git."""
    reason = check_name(name)
    if reason:
        raise ProjectError(reason)
    known = places.platforms()
    if platform not in known:
        raise ProjectError("unknown platform '{}'; the platforms: {}".format(
            platform, ', '.join(known)))
    project = os.path.abspath(os.path.join(folder, name))
    made = not os.path.exists(project)
    if not made and (not os.path.isdir(project) or os.listdir(project)):
        raise ProjectError("'{}' exists and is not an empty folder".format(project))
    diagram = os.path.join(project, name + DIAGRAM_EXTENSION)
    try:
        os.makedirs(project, exist_ok=True)
        write_diagram(diagram, name, platform)
        with open(os.path.join(project, '.gitignore'), 'w', encoding='utf-8') as out:
            out.write(GITIGNORE)
    except Exception as e:  # pylint: disable=broad-except
        # OSError or the error of the CyberiadaML module: nothing is left behind
        if made:
            shutil.rmtree(project, ignore_errors=True)
        raise ProjectError('cannot write the project: {}'.format(e)) from e
    return diagram, git_init(project)


def run(argv=None):
    parser = argparse.ArgumentParser(prog='hsmc-new',
                                     description='Make the project FOLDER/NAME: a diagram of '
                                     'the platform and a git repository')
    parser.add_argument('--version', action='version', version='%(prog)s ' + VERSION)
    parser.add_argument('--platform', metavar='ID', default=DEFAULT_PLATFORM,
                        help='the platform of the diagram; {} by default'.format(DEFAULT_PLATFORM))
    parser.add_argument('--open', metavar='FILE',
                        help='write the path of the diagram into FILE too (the editor)')
    parser.add_argument('folder', help='the folder of the project folder, created when missing')
    parser.add_argument('name', help='the name of the project, its folder and its diagram')
    args = parser.parse_args(argv)
    try:
        diagram, notice = create(args.folder, args.name, args.platform)
        if args.open:
            with open(args.open, 'w', encoding='utf-8') as out:
                out.write(diagram + '\n')
    except (ProjectError, OSError) as e:
        print('hsmc-new: error: {}'.format(e), file=sys.stderr)
        return 1
    print(diagram)
    print(notice)
    return 0
