# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The editor plugin: the installer, the texts, the actions in the batch mode of CyberiadaPro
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
import shutil
import subprocess
import sys
import tempfile

import testenv
from hsmc import plugin  # pylint: disable=wrong-import-order

PLUGIN = 'hsm-to-c'
REPOSITORY = testenv.REPOSITORY
SOURCES = os.path.dirname(REPOSITORY)


def starts(path):
    """The editor starts here: a build of another machine cannot load its libraries."""
    try:
        result = subprocess.run([path, '--help'],
                                env=dict(os.environ, QT_QPA_PLATFORM='offscreen'),
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                check=False, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0


def editor():
    """The editor binary that starts: CYBERIADA_PRO, PATH, or the sibling build."""
    candidates = [os.environ.get('CYBERIADA_PRO'), shutil.which('CyberiadaPro'),
                  os.path.join(SOURCES, 'CyberiadaHSM-Editor', 'build', 'CyberiadaPro')]
    for path in candidates:
        if path and os.path.isfile(path) and os.access(path, os.X_OK) and starts(path):
            return path
    return None


def batch(binary, *args):
    # a private profile: the run neither reads nor writes the user's settings
    with tempfile.TemporaryDirectory() as profile:
        env = dict(os.environ, QT_QPA_PLATFORM='offscreen',
                   XDG_CONFIG_HOME=os.path.join(profile, 'config'),
                   XDG_DATA_HOME=os.path.join(profile, 'data'))
        result = subprocess.run([binary, '--batch'] + list(args), stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, universal_newlines=True, env=env,
                                cwd=REPOSITORY, check=False, timeout=300)
    return result.returncode, result.stdout + result.stderr


def installer():
    """The copy bound to this Python, the same folder on a second install, a
    foreign folder refused."""
    with tempfile.TemporaryDirectory() as directory:
        folder = plugin.install(directory)
        with open(os.path.join(folder, 'plugin.json'), encoding='utf-8') as f:
            descriptor = json.load(f)
        argv = descriptor['actions'][0]['argv']
        if 'interpreter' in descriptor or argv[0] != sys.executable \
           or descriptor['env'].get('PYTHONPATH') != REPOSITORY:
            print('FAIL install: {} {}'.format(folder, descriptor.get('actions')))
            return 1
        if plugin.install(directory) != folder:
            print('FAIL install twice')
            return 1
        foreign = os.path.join(directory, 'other')
        os.makedirs(os.path.join(foreign, PLUGIN))
        try:
            plugin.install(foreign)
        except plugin.PluginError:
            print('ok   install')
            return 0
        print('FAIL install: a foreign folder replaced')
        return 1


def translation():
    """Every text of the descriptor is translated, no stale translation."""
    with open(os.path.join(REPOSITORY, 'editor-plugin', 'plugin.json'), encoding='utf-8') as f:
        descriptor = json.load(f)
    with open(os.path.join(REPOSITORY, 'editor-plugin', 'i18n', 'ru.json'), encoding='utf-8') as f:
        ru = json.load(f)
    texts = {descriptor['name'], descriptor.get('description', '')}
    for item in descriptor.get('parameters', []) + descriptor['actions']:
        texts.update([item.get('label', ''), item.get('description', '')])
    texts.discard('')
    stale = sorted(set(ru) - texts)
    missing = sorted(texts - set(ru))
    if stale or missing:
        print('FAIL translation: stale {} missing {}'.format(stale, missing))
        return 1
    print('ok   translation')
    return 0


def actions(binary):
    failed = 0
    with tempfile.TemporaryDirectory() as directory:
        for folder in ('graphs', 'check'):
            shutil.copytree(os.path.join(testenv.TEST_DIR, folder),
                            os.path.join(directory, folder))
        good = os.path.join(directory, 'graphs', 'basic.graphml')
        bad = os.path.join(directory, 'check', 'bad.graphml')
        code, out = batch(binary, good, '--plugin-path', '.', '--run-plugin', PLUGIN + ':check',
                          '--dump-plugin')
        if code != 0 or 'count: 0' not in out:
            print('FAIL check good: exit {}\n{}'.format(code, out))
            failed += 1
        else:
            print('ok   check good')
        code, out = batch(binary, bad, '--plugin-path', '.', '--run-plugin', PLUGIN + ':check',
                          '--dump-plugin')
        if code != 0 or 'undeclared_name' not in out or 'n1' not in out:
            print('FAIL check bad: exit {}\n{}'.format(code, out))
            failed += 1
        else:
            print('ok   check bad')
        # the platform language is filled in a diagram without one
        bare = os.path.join(directory, 'graphs', 'bare.graphml')
        with open(good, encoding='utf-8') as f:
            text = f.read()
        with open(bare, 'w', encoding='utf-8') as f:
            f.write(text.replace('\n\nplatformLanguage/ C', ''))
        code, out = batch(binary, bare, '--plugin-path', '.', '--run-plugin', PLUGIN + ':check',
                          '--dump-plugin')
        with open(bare, encoding='utf-8') as f:
            saved = f.read()
        if code != 0 or 'platformLanguage/ C' not in saved:
            print('FAIL platform language: exit {}\n{}'.format(code, out))
            failed += 1
        else:
            print('ok   platform language')
        program_dir = os.path.join(directory, 'program')
        code, out = batch(binary, good, '--plugin-path', '.', '--run-plugin', PLUGIN + ':generate',
                          '--plugin-param', 'dir=' + program_dir, '--dump-plugin')
        if code != 0 or not os.path.isfile(os.path.join(program_dir, 'basic', 'sm.c')):
            print('FAIL generate: exit {}\n{}'.format(code, out))
            failed += 1
        else:
            print('ok   generate')
    return failed


def main():
    failed = installer() + translation()
    binary = editor()
    if binary is None:
        print('skipped the editor part: no CyberiadaPro binary')
        return 1 if failed else 0
    print('editor: {}'.format(os.path.realpath(binary)))
    code, out = batch(binary, '--plugin-path', '.', '--list-plugins')
    if code != 0 or PLUGIN not in out or 'enabled' not in out:
        print('FAIL list: exit {}\n{}'.format(code, out))
        failed += 1
    else:
        print('ok   list')
    failed += actions(binary)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
