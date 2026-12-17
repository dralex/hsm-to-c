# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The editor plugin: the descriptor, the commands it runs, the actions in the batch mode of CyberiadaPro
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
import re
import shutil
import stat
import subprocess
import sys
import tempfile

import testenv
from hsmc import platform as places  # pylint: disable=wrong-import-order
from hsmc import plugin  # pylint: disable=wrong-import-order

PLUGIN = 'hsm-to-c'
REPOSITORY = testenv.REPOSITORY
SOURCES = os.path.dirname(REPOSITORY)
GRAPHS = os.path.join(testenv.TEST_DIR, 'graphs')
MICROBIT_DIAGRAM = os.path.join(testenv.TEST_DIR, 'microbit', 'buttons')
BOX = os.path.join(SOURCES, 'hsm-box', 'diagrams', 'hsm-box.graphml')
DESCRIPTOR = os.path.join(REPOSITORY, 'editor-plugin', 'plugin.json')
FAKE_ARDUINO = '''#!{python}
import os, sys
with open(os.environ['FAKE_ARDUINO_LOG'], 'a') as log:
    log.write(' '.join(sys.argv[1:]) + '\\n')
if sys.argv[1:3] == ['board', 'list']:
    print('{{"detected_ports": [{{"port": {{"address": "%s"}}, "matching_boards": '
          '[{{"name": "Arduino Uno", "fqbn": "arduino:avr:uno"}}]}}]}}' % os.environ['FAKE_PORT'])
if sys.argv[1:3] == ['core', 'list']:
    print('arduino:avr 1.8.8 1.8.8 Arduino AVR Boards')
'''
# the texts of the actions name no platform (D24)
PLATFORM_NAMES = re.compile(r'Arduino Uno|ArduinoUno|micro:?bit|Microbit|Linux|console',
                            re.IGNORECASE)
# a second machine named as the first: the editor lists both by their ids (EDIT-PLUG-66)
SECOND_MACHINE = '''  <graph id="G1" edgedefault="directed">
    <data key="dStateMachine"/>
    <data key="dName">basic</data>
    <node id="m0">
      <data key="dVertex">initial</data>
    </node>
    <node id="m1">
      <data key="dName">Other</data>
    </node>
    <edge id="f0" source="m0" target="m1"/>
  </graph>
'''
SESSION_BASIC = '''expect-active n1
event GO
step event
expect-active n2
expect-fired e1
step time
restart
expect-active n1
stop
'''
SESSION_BOX = '''expect-active n0 n0::n3
event keyOk.DOWN
step event
expect-active n1 n1::n0
expect-fired n0-n1 n1::n3-n1::n0
stop
'''


def descriptor():
    with open(DESCRIPTOR, encoding='utf-8') as f:
        return json.load(f)


def all_actions(data):
    return data['actions'] + data.get('session', {}).get('actions', [])


def port_file(directory, name):
    """A plain file standing for a serial port."""
    path = os.path.join(directory, name)
    with open(path, 'w', encoding='utf-8'):
        pass
    return path


def fake_arduino(directory):
    """A fake arduino-cli on PATH: every call logged, one Uno connected."""
    bindir = os.path.join(directory, 'fakebin')
    os.makedirs(bindir, exist_ok=True)
    path = os.path.join(bindir, 'arduino-cli')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(FAKE_ARDUINO.format(python=sys.executable))
    os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)
    log = os.path.join(directory, 'arduino.log')
    return dict(os.environ, PATH=bindir + os.pathsep + os.environ['PATH'],
                FAKE_ARDUINO_LOG=log, FAKE_PORT=port_file(directory, 'ttyACM5')), log


def uno_copy(directory, name='uno', platform='platform/ ArduinoUno'):
    """basic.graphml for Arduino Uno (or with another platform line)."""
    with open(os.path.join(GRAPHS, 'basic.graphml'), encoding='utf-8') as f:
        text = f.read()
    path = os.path.join(directory, name + '.graphml')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text.replace('platform/ LinuxConsole', platform))
    return path


# ----------------------------------------------------------------------------
# the descriptor and its commands, without the editor

def installer():
    """The copy bound to this Python, the same folder on a second install, a
    foreign folder refused."""
    with tempfile.TemporaryDirectory() as directory:
        folder = plugin.install(directory)
        with open(os.path.join(folder, 'plugin.json'), encoding='utf-8') as f:
            installed = json.load(f)
        heads = [a['argv'][0] for a in all_actions(installed)]
        if 'interpreter' in installed or set(heads) != {sys.executable} \
           or installed['env'].get('PYTHONPATH') != REPOSITORY:
            print('FAIL install: {} {}'.format(folder, heads))
            return 1
        # the platforms the descriptor names for the projects of the editor
        brought = [os.path.join(folder, name, ident, 'platform.json')
                   for name in installed.get('platforms', []) for ident in places.platforms()]
        if not brought or not all(os.path.isfile(path) for path in brought):
            print('FAIL install: the platforms {}'.format(brought))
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
    data = descriptor()
    with open(os.path.join(REPOSITORY, 'editor-plugin', 'i18n', 'ru.json'), encoding='utf-8') as f:
        ru = json.load(f)
    texts = {data['name'], data.get('description', '')}
    for item in data.get('parameters', []) + all_actions(data):
        texts.update([item.get('label', ''), item.get('description', ''), item.get('reason', '')])
    texts.discard('')
    stale = sorted(set(ru) - texts)
    missing = sorted(texts - set(ru))
    if stale or missing:
        print('FAIL translation: stale {} missing {}'.format(stale, missing))
        return 1
    print('ok   translation')
    return 0


def expand(argv, values):
    """The argv of an action as the editor makes it."""
    result = []
    for item in argv:
        if isinstance(item, dict):
            if values.get('param:' + item['if']):
                result += expand(item['argv'], values)
            continue
        for key, value in values.items():
            item = item.replace('${' + key + '}', str(value))
        if '${' in item:
            raise ValueError('an unknown variable in ' + item)
        result.append(item)
    return result


def microbit_ready():
    """The ARM compiler and QEMU of the micro:bit are installed."""
    toolchain = places.load_platform('MicrobitV1', []).toolchains[0]
    return places.probe(toolchain) is None and shutil.which('qemu-system-arm') is not None


def neutral():
    """The same actions on every platform (D24): no platform in their texts, the list
    of the machines, the port and the toolchain of the diagram."""
    data = descriptor()
    named = ['{} {}'.format(item['id'], key) for item in all_actions(data) + data['parameters']
             for key in ('label', 'description', 'reason')
             if PLATFORM_NAMES.search(item.get(key, ''))]
    params = {p['id']: p for p in data['parameters']}
    scopes = [params[ident]['scope'] for ident in ('port', 'toolchain')]
    if named or not params['main'].get('machine') or scopes != ['document', 'document']:
        print('FAIL neutral: {}, machine {}, scopes {}'.format(
            named, params['main'].get('machine'), scopes))
        return 1
    print('ok   neutral')
    return 0


def commands():
    """Every action's argv expanded and run by the real commands."""
    data = descriptor()
    by_id = {a['id']: a for a in all_actions(data)}
    params = {p['id'] for p in data['parameters']}
    for action in by_id.values():
        unknown = set(action.get('parameters', [])) - params
        if unknown or (action.get('outdir') and action['outdir'] not in params):
            print('FAIL descriptor {}: {}'.format(action['id'], unknown or action['outdir']))
            return 1
    sources = {a['record']: a['id'] for a in all_actions(data) if 'record' in a}
    if sources != {'simulator': 'run', 'device': 'monitor'}:
        print('FAIL descriptor record: {}'.format(sources))
        return 1
    choices = [p for p in data['parameters'] if p['id'] == 'platform'][0]['choices']
    if choices != places.platforms():
        print('FAIL descriptor platform: {} for {}'.format(choices, places.platforms()))
        return 1
    failed = 0
    with tempfile.TemporaryDirectory() as directory:
        env, log = fake_arduino(directory)
        basic = os.path.join(GRAPHS, 'basic.graphml')
        other_port = port_file(directory, 'ttyUSB3')
        cases = [('check', basic, {}, 0), ('generate', basic, {}, 0), ('build', basic, {}, 0),
                 ('build', basic, {'param:main': 'basic'}, 0),
                 ('scenario', basic, {'param:scenario': os.path.join(GRAPHS, 'basic.in')}, 0),
                 ('upload', uno_copy(directory), {}, 0), ('upload', basic, {}, 0),
                 ('upload', uno_copy(directory), {'param:port': other_port,
                                                  'param:toolchain': 'arduino-cli'}, 0),
                 ('export', uno_copy(directory), {}, 0), ('export', basic, {}, 1)]
        if microbit_ready():
            # the scenario of a micro:bit diagram runs on its emulator
            cases.append(('scenario', MICROBIT_DIAGRAM + '.graphml',
                          {'param:scenario': MICROBIT_DIAGRAM + '.in'}, 0))
        for number, (ident, diagram, extra, code) in enumerate(cases):
            run_dir = os.path.join(directory, 'run{}'.format(number))
            os.makedirs(run_dir)
            values = {'document': diagram, 'document_name': 'basic',
                      'document_dir': os.path.dirname(diagram), 'rundir': run_dir,
                      'outdir': os.path.join(run_dir, 'out'),
                      'diagnostics': os.path.join(run_dir, 'diagnostics.json'),
                      'param:tick': '100', 'param:main': '',
                      'param:port': '', 'param:scenario': '', 'param:toolchain': '',
                      'param:ide': ''}
            values.update(extra)
            argv = [sys.executable] + expand(by_id[ident]['argv'], values)
            result = subprocess.run(argv, capture_output=True, text=True, env=env,
                                    stdin=subprocess.DEVNULL, check=False)
            exported = ident != 'export' or code != 0 or os.path.isfile(
                os.path.join(values['outdir'], 'uno', 'uno.ino'))
            if result.returncode != code or not exported:
                print('FAIL command {} {}: exit {}\n{}'.format(
                    ident, extra, result.returncode, result.stdout + result.stderr))
                failed += 1
        with open(log, encoding='utf-8') as f:
            uploads = [line.split()[4] for line in f if line.startswith('upload ')]
        if uploads != [env['FAKE_PORT'], other_port]:
            print('FAIL command upload ports: {}'.format(uploads))
            failed += 1
        # new project: the path of the diagram in ${open}
        folder = os.path.join(directory, 'projects')
        opened = os.path.join(directory, 'open.txt')
        argv = [sys.executable] + expand(by_id['new']['argv'], {
            'param:folder': folder, 'param:name': 'blink', 'param:platform': 'LinuxConsole',
            'open': opened})
        result = subprocess.run(argv, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                                check=False)
        diagram = os.path.join(folder, 'blink', 'blink.graphml')
        listed = ''
        if os.path.isfile(opened):
            with open(opened, encoding='utf-8') as f:
                listed = f.read()
        if result.returncode != 0 or listed != diagram + '\n' or not os.path.isfile(diagram):
            print('FAIL command new: exit {}, {!r}\n{}'.format(
                result.returncode, listed, result.stdout + result.stderr))
            failed += 1
        # the session: the model and the shutdown
        argv = [sys.executable] + expand(by_id['run']['argv'], {
            'document': basic, 'param:tick': '100', 'param:main': ''})
        script = ('{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"session":1}}\n'
                  '{"jsonrpc":"2.0","id":2,"method":"shutdown"}\n')
        result = subprocess.run(argv, input=script, capture_output=True, text=True, check=False)
        replies = [json.loads(line) for line in result.stdout.splitlines()]
        if result.returncode != 0 or replies[0].get('result', {}).get('kind') != 'driven':
            print('FAIL command run: exit {}\n{}'.format(result.returncode, result.stdout))
            failed += 1
    if not failed:
        print('ok   commands')
    return failed


# ----------------------------------------------------------------------------
# the editor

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


def newer_actions(out):
    """The actions of the plugin the listing greys as needing a newer editor."""
    found, ours = set(), False
    for line in out.splitlines():
        if not line.startswith(' '):
            ours = line.startswith(PLUGIN + ' ')
        elif ours and line.strip().startswith('unavailable:') and 'newer editor' in line:
            found.add(line.split(':')[1].strip())
    return found


def editor():
    """(the editor binary, the actions it greys as needing a newer one): CYBERIADA_PRO,
    PATH, or the sibling build that starts and takes the plugin, one with every action
    first. An editor before v1.0-pre5 rejects the plugin, one before the result open
    (EDIT-PLUG-65) greys the action new."""
    candidates = [os.environ.get('CYBERIADA_PRO'), shutil.which('CyberiadaPro'),
                  os.path.join(SOURCES, 'CyberiadaHSM-Editor', 'build', 'CyberiadaPro')]
    fallback = (None, set())
    for path in sorted(set(candidates) - {None}, key=candidates.index):
        if path and os.path.isfile(path) and os.access(path, os.X_OK) and starts(path):
            code, out = batch(path, '--plugin-path', '.', '--list-plugins')
            if code != 0 or 'rejected' in out:
                print('editor {} skipped: {}'.format(path, ' '.join(
                    line.strip() for line in out.splitlines() if 'rejected' in line)))
                continue
            newer = newer_actions(out)
            if not newer:
                return path, newer
            if fallback[0] is None:
                fallback = (path, newer)
    return fallback


def batch(binary, *args, env=None):
    # a private profile: the run neither reads nor writes the user's settings
    with tempfile.TemporaryDirectory() as profile:
        env = dict(env or os.environ, QT_QPA_PLATFORM='offscreen',
                   XDG_CONFIG_HOME=os.path.join(profile, 'config'),
                   XDG_DATA_HOME=os.path.join(profile, 'data'),
                   XDG_RUNTIME_DIR=profile)
        result = subprocess.run([binary, '--batch'] + list(args), stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, universal_newlines=True, env=env,
                                cwd=REPOSITORY, check=False, timeout=300)
    return result.returncode, result.stdout + result.stderr


def check(name, ok, code, out):
    if ok:
        print('ok   {}'.format(name))
        return 0
    print('FAIL {}: exit {}\n{}'.format(name, code, out))
    return 1


def actions(binary):
    failed = 0
    with tempfile.TemporaryDirectory() as directory:
        for folder in ('graphs', 'check'):
            shutil.copytree(os.path.join(testenv.TEST_DIR, folder),
                            os.path.join(directory, folder))
        good = os.path.join(directory, 'graphs', 'basic.graphml')
        bad = os.path.join(directory, 'check', 'bad.graphml')
        run = ('--plugin-path', '.', '--dump-plugin')
        code, out = batch(binary, good, '--run-plugin', PLUGIN + ':check', *run)
        failed += check('check good', code == 0 and 'count: 0' in out, code, out)
        code, out = batch(binary, bad, '--run-plugin', PLUGIN + ':check', *run)
        failed += check('check bad', code == 0 and 'undeclared_name' in out and 'n1' in out,
                        code, out)
        bare = os.path.join(directory, 'graphs', 'bare.graphml')
        with open(good, encoding='utf-8') as f:
            text = f.read()
        with open(bare, 'w', encoding='utf-8') as f:
            f.write(text.replace('\n\nplatformLanguage/ C', ''))
        code, out = batch(binary, bare, '--run-plugin', PLUGIN + ':check', *run)
        with open(bare, encoding='utf-8') as f:
            saved = f.read()
        failed += check('platform language', code == 0 and 'platformLanguage/ C' in saved,
                        code, out)
        program_dir = os.path.join(directory, 'program')
        code, out = batch(binary, good, '--run-plugin', PLUGIN + ':generate',
                          '--plugin-param', 'dir=' + program_dir, *run)
        failed += check('generate', code == 0 and os.path.isfile(
            os.path.join(program_dir, 'basic', 'sm.c')), code, out)
        code, out = batch(binary, bad, '--run-plugin', PLUGIN + ':build', '--plugin-param',
                          'dir=' + program_dir, *run)
        failed += check('build diagnostics', code == 0 and 'compiler n1' in out
                        and 'compiler e1' in out, code, out)
        code, out = batch(binary, good, '--run-plugin', PLUGIN + ':scenario', '--plugin-param',
                          'scenario=' + os.path.join(directory, 'graphs', 'basic.in'), *run)
        failed += check('scenario', code == 0 and 'unknown event: NOPE' in out
                        and 'leave busy' in out, code, out)
        env, log = fake_arduino(directory)
        uno = uno_copy(directory)
        code, out = batch(binary, uno, '--run-plugin', PLUGIN + ':upload', '--plugin-param',
                          'dir=' + program_dir, *run, env=env)
        uploaded = False
        if os.path.isfile(log):
            with open(log, encoding='utf-8') as f:
                uploaded = '--port {} '.format(env['FAKE_PORT']) in f.read()
        failed += check('upload', code == 0 and uploaded, code, out)
        bare = uno_copy(directory, 'bare', 'name/ bare')
        code, out = batch(binary, bare, '--run-plugin', PLUGIN + ':upload', *run, env=env)
        failed += check('upload refused', code == 6 and 'Set platform/ in' in out, code, out)
        code, out = batch(binary, good, '--run-plugin', PLUGIN + ':upload', *run, env=env)
        failed += check('upload console', code == 0
                        and 'the program runs on this computer' in out, code, out)
        ide = os.path.join(directory, 'ide')
        code, out = batch(binary, uno, '--run-plugin', PLUGIN + ':export', '--plugin-param',
                          'ide=' + ide, *run)
        failed += check('export', code == 0 and os.path.isfile(os.path.join(ide, 'uno', 'uno.ino'))
                        and not os.path.exists(os.path.join(ide, 'uno', 'Makefile')), code, out)
        code, out = batch(binary, good, '--run-plugin', PLUGIN + ':export', *run)
        failed += check('export refused', code == 6 and 'Arduino IDE' in out, code, out)
        failed += session(binary, good, SESSION_BASIC, directory, 'session basic')
        if os.path.isfile(BOX):
            box = os.path.join(directory, 'box')
            shutil.copytree(os.path.dirname(os.path.dirname(BOX)), box,
                            ignore=shutil.ignore_patterns('.git', 'build'))
            failed += session(binary, os.path.join(box, 'diagrams', 'hsm-box.graphml'),
                              SESSION_BOX, directory, 'session hsm-box')
    return failed


def machines(binary):
    """Two machines of one name: the editor passes the first by its id, an editor
    before the machine list none (EDIT-PLUG-66)."""
    with tempfile.TemporaryDirectory() as directory:
        with open(os.path.join(GRAPHS, 'basic.graphml'), encoding='utf-8') as f:
            text = f.read()
        shared = os.path.join(directory, 'shared.graphml')
        with open(shared, 'w', encoding='utf-8') as f:
            f.write(text.replace('</graphml>', SECOND_MACHINE + '</graphml>'))
        code, out = batch(binary, shared, '--run-plugin', PLUGIN + ':check', '--plugin-path', '.',
                          '--dump-plugin')
    return check('check two machines', code == 0 and "'basic' ignored" in out, code, out)


def new_project(binary, newer):
    """No document: the diagram of the new project opens in the untitled tab."""
    if 'new' in newer:
        print('skip new project: {} has no result open (EDIT-PLUG-65)'.format(binary))
        return 0
    failed = 0
    with tempfile.TemporaryDirectory() as directory:
        folder = os.path.join(directory, 'projects')
        code, out = batch(binary, '--run-plugin', PLUGIN + ':new', '--plugin-param',
                          'folder=' + folder, '--plugin-param', 'name=blink', '--plugin-param',
                          'platform=LinuxConsole', '--plugin-path', '.', '--dump', '--dump-tabs')
        failed += check('new project', code == 0 and '0 blink.graphml hsm active' in out
                        and 'open:\n  0 blink.graphml' in out and "platform: 'LinuxConsole'" in out
                        and "name: 'Global Initialization'" in out and "name: 'State'" in out,
                        code, out)
        code, out = batch(binary, '--run-plugin', PLUGIN + ':new', '--plugin-param',
                          'folder=' + folder, '--plugin-param', 'name=blink', '--plugin-path', '.',
                          '--dump-plugin')
        failed += check('new project taken', code == 6 and 'not an empty folder' in out
                        and 'open:' not in out, code, out)
    return failed


def session(binary, diagram, script, directory, name):
    path = os.path.join(directory, name.replace(' ', '-') + '.session')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(script)
    code, out = batch(binary, diagram, '--plugin-path', '.', '--run-plugin', PLUGIN + ':run',
                      '--session-script', path, '--dump-session')
    return check(name, code == 0, code, out)


def main():
    failed = installer() + translation() + neutral() + commands()
    binary, newer = editor()
    if binary is None:
        print('skipped the editor part: no CyberiadaPro binary')
        return 1 if failed else 0
    print('editor: {}'.format(os.path.realpath(binary)))
    code, out = batch(binary, '--plugin-path', '.', '--list-plugins')
    failed += check('list', code == 0 and PLUGIN in out and 'enabled' in out, code, out)
    failed += actions(binary)
    failed += machines(binary)
    failed += new_project(binary, newer)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
