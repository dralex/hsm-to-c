# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The editor plugin of an installation copied into a plugin folder of the editor, its commands bound to one Python (after hsmplugin.py of hsm-to-python)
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
import json
import os
import platform
import shutil
import site
import sys

PLUGIN_ID = 'hsm-to-c'
DESCRIPTOR = 'plugin.json'
SOURCE_DIR = 'editor-plugin'
# the platform descriptions the editor reads, in the plugin and in the source tree
PLATFORM_DIR = 'platforms'
PLATFORM_FILE = 'platform.json'
SHARE = ('share', 'cyberiada-pro', 'plugins', PLUGIN_ID)
EDITOR_FOLDER = ('Cyberiada', 'CyberiadaPro', 'plugins')
# the source tree of this tool, when it runs from one
SOURCE_TREE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class PluginError(Exception):
    """No plugin to install, or the copy failed."""


def source():
    """The plugin directory of this installation: editor-plugin/ of a source
    tree, else the data files of the prefix or of the user base."""
    for path in (os.path.join(SOURCE_TREE, SOURCE_DIR),
                 os.path.join(sys.prefix, *SHARE),
                 os.path.join(site.getuserbase(), *SHARE)):
        if os.path.isfile(os.path.join(path, DESCRIPTOR)):
            return path
    return None


def user_folder(environ=None, system=None):
    """The user plugin folder of the editor."""
    environ = os.environ if environ is None else environ
    system = system or platform.system()
    home = environ.get('HOME') or os.path.expanduser('~')
    if system == 'Windows':
        base = environ.get('APPDATA') or os.path.join(home, 'AppData', 'Roaming')
    elif system == 'Darwin':
        base = os.path.join(home, 'Library', 'Application Support')
    else:
        base = environ.get('XDG_DATA_HOME') or os.path.join(home, '.local', 'share')
    return os.path.join(base, *EDITOR_FOLDER)


def _ours(folder):
    try:
        with open(os.path.join(folder, DESCRIPTOR), encoding='utf-8') as file:
            return json.load(file).get('id') == PLUGIN_ID
    except (OSError, ValueError, AttributeError):
        return False


def pinned(descriptor, executable):
    """The descriptor whose commands start with the given Python instead of
    the interpreter the editor would look up."""
    if descriptor.pop('interpreter', None) is not None:
        sessions = descriptor.get('session', {}).get('actions', [])
        for action in descriptor.get('actions', []) + sessions:
            action['argv'] = [executable] + list(action.get('argv', []))
    return descriptor


def with_path(descriptor, environ=None, system=None):
    """On macOS the PATH of this shell for the commands: an app opened from the
    Finder has the system folders only, no compiler installed beside them."""
    path = (os.environ if environ is None else environ).get('PATH')
    if (system or platform.system()) == 'Darwin' and path:
        descriptor.setdefault('env', {})['PATH'] = path
    return descriptor


def copy_platforms(origin, folder):
    """The descriptions of the platforms without their sources, as an installation
    of the plugin has them."""
    for ident in sorted(os.listdir(origin)):
        path = os.path.join(origin, ident, PLATFORM_FILE)
        if os.path.isfile(path):
            os.makedirs(os.path.join(folder, ident))
            shutil.copy(path, os.path.join(folder, ident))


def install(target=None, executable=None):
    """Copy the plugin into target/hsm-to-c (the user plugin folder of the
    editor by default), replacing an earlier copy; return the directory."""
    origin = source()
    if origin is None:
        raise PluginError('the editor plugin is not found in this installation')
    folder = os.path.join(target or user_folder(), PLUGIN_ID)
    if os.path.abspath(folder) == os.path.abspath(origin):
        raise PluginError('{} is the plugin itself'.format(folder))
    if os.path.lexists(folder) and not _ours(folder):
        raise PluginError('{} exists and is not the plugin {}'.format(folder, PLUGIN_ID))
    try:
        with open(os.path.join(origin, DESCRIPTOR), encoding='utf-8') as file:
            descriptor = with_path(pinned(json.load(file), executable or sys.executable))
        if origin == os.path.join(SOURCE_TREE, SOURCE_DIR):
            # a source tree is not installed: the modules come from it
            descriptor.setdefault('env', {})['PYTHONPATH'] = SOURCE_TREE
        if os.path.lexists(folder):
            shutil.rmtree(folder)
        shutil.copytree(origin, folder)
        if origin == os.path.join(SOURCE_TREE, SOURCE_DIR):
            copy_platforms(os.path.join(SOURCE_TREE, PLATFORM_DIR),
                           os.path.join(folder, PLATFORM_DIR))
        with open(os.path.join(folder, DESCRIPTOR), 'w', encoding='utf-8') as file:
            json.dump(descriptor, file, ensure_ascii=False, indent=2)
            file.write('\n')
    except (OSError, ValueError) as error:
        raise PluginError(str(error)) from error
    return folder


def run(argv=None):
    parser = argparse.ArgumentParser(prog='python3 -m hsmc plugin',
                                     description='Install the CyberiadaPro plugin of this '
                                     'installation, bound to this Python')
    parser.add_argument('folder', nargs='?',
                        help='the plugin folder; the user plugin folder of the editor by default')
    args = parser.parse_args(argv)
    try:
        folder = install(args.folder)
    except PluginError as e:
        print('error: {}'.format(e), file=sys.stderr)
        return 1
    print('the plugin is installed into {}; restart the editor'.format(folder))
    return 0
