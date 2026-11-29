# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The build test: the diagnostics of a build, the scenario input, the detected port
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
import stat
import subprocess
import sys
import tempfile

import testenv
from hsmc import platform as places  # pylint: disable=wrong-import-order
from hsmc.manifest import ManifestError  # pylint: disable=wrong-import-order

GRAPHS = os.path.join(testenv.TEST_DIR, 'graphs')
BAD = os.path.join(testenv.TEST_DIR, 'check', 'bad.graphml')
UNO = '{"name": "Arduino Uno", "fqbn": "arduino:avr:uno"}'
NANO = '{"name": "Arduino Nano", "fqbn": "arduino:avr:nano"}'
FAKE = '''#!{python}
import os, sys
args = sys.argv[1:]
with open(os.environ['FAKE_ARDUINO_LOG'], 'a') as log:
    log.write(' '.join(args) + '\\n')
if args[:2] == ['board', 'list']:
    print(os.environ.get('FAKE_BOARDS', '{{"detected_ports": []}}'))
'''


def ports(*items):
    return json.dumps({'detected_ports': [
        {'port': {'address': address, 'protocol': 'serial'},
         'matching_boards': [json.loads(board)] if board else []} for address, board in items]})


def hsmc(args, env=None, stdin=None):
    return subprocess.run([sys.executable, '-m', 'hsmc'] + args, capture_output=True, text=True,
                          env=env, stdin=stdin, check=False)


def test_diagnostics(work):
    diagnostics = os.path.join(work, 'bad.json')
    result = hsmc(['build', '--platform', 'LinuxConsole', '--out', os.path.join(work, 'bad'),
                   '--diagnostics', diagnostics, BAD])
    with open(diagnostics, encoding='utf-8') as f:
        entries = json.load(f)
    errors = {e.get('element') for e in entries if e['severity'] == 'error'}
    if result.returncode != 1 or not {'n1', 'e1'} <= errors:
        return 'exit {} {}\n{}'.format(result.returncode, entries, result.stdout + result.stderr)
    clean = os.path.join(work, 'clean.json')
    result = hsmc(['build', '--platform', 'LinuxConsole', '--out', os.path.join(work, 'basic'),
                   '--diagnostics', clean, os.path.join(GRAPHS, 'basic.graphml')])
    with open(clean, encoding='utf-8') as f:
        entries = json.load(f)
    if result.returncode != 0 or entries:
        return 'clean: exit {} {}'.format(result.returncode, entries)
    return None


def test_input(work):
    result = hsmc(['build', '--platform', 'LinuxConsole', '--out', os.path.join(work, 'basic'),
                   '--run', '--input', os.path.join(GRAPHS, 'basic.in'),
                   os.path.join(GRAPHS, 'basic.graphml')], stdin=subprocess.DEVNULL)
    with open(os.path.join(GRAPHS, 'basic.txt'), encoding='utf-8') as f:
        expected = f.read()
    if result.returncode != 0 or result.stdout != expected:
        return 'exit {}\n{}{}'.format(result.returncode, result.stdout, result.stderr)
    return None


def fake_arduino(work):
    directory = os.path.join(work, 'fakebin')
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, 'arduino-cli')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(FAKE.format(python=sys.executable))
    os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)
    log = os.path.join(work, 'arduino.log')
    if os.path.exists(log):
        os.remove(log)
    env = dict(os.environ, PATH=directory + os.pathsep + os.environ['PATH'],
               FAKE_ARDUINO_LOG=log)
    return env, log


def test_detect(work):
    env, _ = fake_arduino(work)
    saved = dict(os.environ)
    os.environ.update(env)
    try:
        platform = places.load_platform('ArduinoUno', [])
        cases = [(ports(('/dev/ttyACM0', UNO)), '/dev/ttyACM0', None),
                 (ports(('/dev/ttyUSB0', NANO), ('/dev/ttyACM1', UNO)), '/dev/ttyACM1', None),
                 (json.dumps([{'port': {'address': 'COM3'}, 'matching_boards':
                               [json.loads(UNO)]}]), 'COM3', None),
                 (ports(('/dev/ttyUSB0', NANO), ('/dev/ttyS0', None)), None,
                  'no arduino:avr:uno board is connected; the ports: /dev/ttyUSB0 (Arduino Nano)'
                  '; /dev/ttyS0'),
                 (ports(('/dev/ttyACM0', UNO), ('/dev/ttyACM1', UNO)), None,
                  'several arduino:avr:uno boards')]
        for boards, port, error in cases:
            os.environ['FAKE_BOARDS'] = boards
            try:
                got = places.detect_port(platform)
            except ManifestError as e:
                if error is None or error not in str(e):
                    return '{}: {}'.format(boards, e)
                continue
            if got != port:
                return '{}: {}'.format(boards, got)
    finally:
        os.environ.clear()
        os.environ.update(saved)
    return None


def test_upload(work):
    env, log = fake_arduino(work)
    env['FAKE_BOARDS'] = ports(('/dev/ttyACM7', UNO))
    out = os.path.join(work, 'uno', 'basic')
    result = hsmc(['build', '--platform', 'ArduinoUno', '--out', out, '--upload',
                   os.path.join(GRAPHS, 'basic.graphml')], env=env)
    with open(log, encoding='utf-8') as f:
        calls = f.read().splitlines()
    upload = [c for c in calls if c.startswith('upload ')]
    if result.returncode != 0 or not calls[0].startswith('board list') \
       or upload != ['upload --fqbn arduino:avr:uno --port /dev/ttyACM7 ' + os.path.abspath(out)]:
        return 'exit {} {}\n{}'.format(result.returncode, calls, result.stdout + result.stderr)
    return None


def test_missing_tool(work):
    empty = os.path.join(work, 'empty')
    os.makedirs(empty, exist_ok=True)
    diagnostics = os.path.join(work, 'missing.json')
    result = hsmc(['build', '--platform', 'LinuxConsole', '--out', os.path.join(work, 'nomake'),
                   '--diagnostics', diagnostics, os.path.join(GRAPHS, 'basic.graphml')],
                  env=dict(os.environ, PATH=empty))
    with open(diagnostics, encoding='utf-8') as f:
        rules = [e['rule'] for e in json.load(f)]
    if result.returncode != 3 or rules != ['toolchain']:
        return 'exit {} {}\n{}'.format(result.returncode, rules, result.stderr)
    return None


def main():
    work = tempfile.mkdtemp(prefix='hsmc-build-')
    failed = 0
    try:
        for name, case in [('diagnostics', test_diagnostics), ('input', test_input),
                           ('detect', test_detect), ('upload', test_upload),
                           ('missing tool', test_missing_tool)]:
            problem = case(work)
            if problem:
                print('FAIL {}: {}'.format(name, problem))
                failed += 1
            else:
                print('ok   {}'.format(name))
    finally:
        shutil.rmtree(work)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
