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
import types

import testenv
from hsmc import arduino  # pylint: disable=wrong-import-order
from hsmc import monitor  # pylint: disable=wrong-import-order
from hsmc import platform as places  # pylint: disable=wrong-import-order
from hsmc import revision  # pylint: disable=wrong-import-order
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
if args[:2] == ['core', 'list']:
    print('arduino:avr 1.8.8 1.8.8 Arduino AVR Boards')
'''
# the programs of the toolchain make: they log their arguments
FAKE_TOOL = '''#!{python}
import os, sys
with open(os.environ['FAKE_ARDUINO_LOG'], 'a') as log:
    log.write(' '.join([os.path.basename(sys.argv[0])] + sys.argv[1:]) + '\\n')
'''
CH340 = ('1a86', '7523', 'QinHeng USB Serial')
UNO_USB = ('2341', '0043', 'Arduino (www.arduino.cc)')
MICROBIT_USB = ('0d28', '0204', 'ARM DAPLink CMSIS-DAP')


def ports(*items, usb=()):
    return json.dumps({'detected_ports': [
        {'port': dict({'address': address, 'protocol': 'serial'},
                      **({'properties': {'vid': '0x1a86', 'pid': '0x7523'}}
                         if address in usb else {})),
         'matching_boards': [json.loads(board)] if board else []} for address, board in items]})


def device_file(work, name, mode=0o666):
    """A plain file standing for a serial port."""
    path = os.path.join(work, name)
    with open(path, 'w', encoding='utf-8'):
        pass
    os.chmod(path, mode)
    return path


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


def test_upload_here(work):
    """--upload of the console: the program built and named, no port asked."""
    out = os.path.join(work, 'here')
    result = hsmc(['build', '--platform', 'LinuxConsole', '--out', out, '--upload',
                   os.path.join(GRAPHS, 'basic.graphml')])
    program = os.path.join(out, 'here')     # the sketch takes the name of its directory
    if (result.returncode != 0 or not os.access(program, os.X_OK)
            or 'the program runs on this computer: {}'.format(program) not in result.stdout):
        return 'exit {}\n{}{}'.format(result.returncode, result.stdout, result.stderr)
    return None


def _program(directory, name, text):
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, name)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text.format(python=sys.executable))
    os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)


def fake_arduino(work):
    directory = os.path.join(work, 'fakebin')
    _program(directory, 'arduino-cli', FAKE)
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
                 (ports(('/dev/ttyUSB0', None), ('/dev/ttyS0', None), usb=['/dev/ttyUSB0']),
                  '/dev/ttyUSB0', None),
                 (ports(('/dev/ttyUSB0', NANO), ('/dev/ttyS0', None)), None,
                  'no Arduino Uno is connected; the ports: /dev/ttyUSB0 (Arduino Nano)'
                  '; /dev/ttyS0'),
                 (ports(('/dev/ttyUSB0', None), ('/dev/ttyUSB1', None),
                        usb=['/dev/ttyUSB0', '/dev/ttyUSB1']), None,
                  'several serial ports, none known as Arduino Uno'),
                 (ports(('/dev/ttyACM0', UNO), ('/dev/ttyACM1', UNO)), None,
                  'several Arduino Uno boards')]
        for boards, port, error in cases:
            os.environ['FAKE_BOARDS'] = boards
            try:
                got = arduino.detect_port(platform, platform.toolchains[0])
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


def fake_sysfs(work, devices):
    """A /sys holding the tty devices, each (name, (vid, pid, product)) or
    (name, None) for one without a USB parent."""
    root = os.path.join(work, 'sys')
    shutil.rmtree(root, ignore_errors=True)
    for number, (name, usb) in enumerate(devices):
        where = os.path.join(root, 'devices', 'pci0', 'usb1', '1-{}'.format(number))
        interface = os.path.join(where, '1-{}:1.0'.format(number))
        os.makedirs(interface)
        if usb is not None:
            for key, value in zip(('idVendor', 'idProduct', 'product'), usb):
                with open(os.path.join(where, key), 'w', encoding='utf-8') as f:
                    f.write(value + '\n')
        tty = os.path.join(root, 'class', 'tty', name)
        os.makedirs(tty)
        os.symlink(interface, os.path.join(tty, 'device'))
    os.makedirs(os.path.join(root, 'class', 'tty', 'console'), exist_ok=True)
    return root


def test_detect_sysfs(work):
    platform = places.load_platform('ArduinoUno', [])
    make = platform.toolchains[1]
    cases = [([('ttyUSB0', CH340), ('ttyACM0', UNO_USB)], '/dev/ttyACM0', None),
             ([('ttyUSB0', CH340), ('ttyS0', None)], '/dev/ttyUSB0', None),
             ([('ttyUSB0', CH340), ('ttyUSB1', CH340)], None,
              'several serial ports, none known as Arduino Uno: give the port (/dev/ttyUSB0 '
              '(1a86:7523 QinHeng USB Serial); /dev/ttyUSB1'),
             ([('ttyACM0', UNO_USB), ('ttyACM1', UNO_USB)], None, 'several Arduino Uno boards'),
             ([('ttyS0', None)], None, 'no Arduino Uno is connected; the ports: none')]
    for devices, port, error in cases:
        sysfs = fake_sysfs(work, devices)
        try:
            got = arduino.detect_port(platform, make, sysfs=sysfs)
        except ManifestError as e:
            if error is None or error not in str(e):
                return '{}: {}'.format(devices, e)
            continue
        if got != port:
            return '{}: {}'.format(devices, got)
    return None


def test_monitor_port(work):
    """The monitor finds the serial port of the board of the diagram's platform."""
    platform = places.load_platform('MicrobitV1', [])
    ids = monitor.usb_ids(platform)
    cases = [([('ttyACM0', UNO_USB), ('ttyACM1', MICROBIT_USB)], '/dev/ttyACM1', None),
             ([('ttyUSB0', CH340)], '/dev/ttyUSB0', None),
             ([('ttyACM0', MICROBIT_USB), ('ttyACM1', MICROBIT_USB)], None,
              'several MicrobitV1 boards are connected (/dev/ttyACM0, /dev/ttyACM1)'),
             ([('ttyS0', None)], None, 'no MicrobitV1 is connected; the serial ports: none')]
    for devices, port, error in cases:
        sysfs = fake_sysfs(work, devices)
        try:
            got = monitor.find_port(platform, ids, sysfs=sysfs)
        except ManifestError as e:
            if error is None or error not in str(e):
                return '{}: {}'.format(devices, e)
            continue
        if got != port:
            return '{}: {}'.format(devices, got)
    if monitor.usb_ids(places.load_platform('LinuxConsole', [])) is not None:
        return 'the console has a board'
    return None


def test_listed_ports(work):
    """The ports pyserial lists where there is no sysfs (Windows, macOS)."""
    class Port:  # pylint: disable=too-few-public-methods
        """A port of serial.tools.list_ports."""
        def __init__(self, device, vid=None, pid=None):
            self.device, self.vid, self.pid, self.description = device, vid, pid, device
    names = ('serial', 'serial.tools', 'serial.tools.list_ports')
    listing = types.ModuleType(names[-1])
    listing.comports = lambda: [Port('COM1'), Port('COM3', 0x2341, 0x43),
                                Port('COM4', 0x0d28, 0x204)]
    saved = {name: sys.modules.get(name) for name in names}
    sys.modules.update({name: types.ModuleType(name) for name in names[:-1]})
    sys.modules[names[-1]] = listing
    try:
        for ident, port in (('ArduinoUno', 'COM3'), ('MicrobitV1', 'COM4')):
            platform = places.load_platform(ident, [])
            got = monitor.find_port(platform, monitor.usb_ids(platform),
                                    sysfs=os.path.join(work, 'no sysfs'))
            if got != port:
                return '{}: {}'.format(ident, got)
    finally:
        for name, module in saved.items():
            if module is None:
                del sys.modules[name]
            else:
                sys.modules[name] = module
    return None


def test_windows_console(work):
    """The console code of Windows, standard C only: the same trace, no real time mode."""
    out = os.path.join(work, 'windows', 'basic')
    result = hsmc(['gencode', os.path.join(GRAPHS, 'basic.graphml'), out])
    if result.returncode != 0:
        return result.stderr
    result = subprocess.run(['make', '-s', '-C', out, 'CFLAGS=-std=c99 -Wall -Wextra -Werror '
                             '-D_WIN32'], capture_output=True, text=True, check=False)
    if result.returncode != 0:
        return result.stdout + result.stderr
    program = os.path.join(out, 'basic')
    with open(os.path.join(GRAPHS, 'basic.in'), encoding='utf-8') as source:
        run = subprocess.run([program], stdin=source, capture_output=True, text=True, check=False)
    with open(os.path.join(GRAPHS, 'basic.txt'), encoding='utf-8') as source:
        if run.returncode != 0 or run.stdout != source.read():
            return 'exit {}\n{}'.format(run.returncode, run.stdout)
    run = subprocess.run([program, '--realtime'], stdin=subprocess.DEVNULL, capture_output=True,
                         text=True, check=False)
    return None if run.returncode == 2 else '--realtime: exit {}'.format(run.returncode)


def git(folder, *args):
    return subprocess.run(['git', '-C', folder, '-c', 'user.name=hsm-to-c',
                           '-c', 'user.email=hsm-to-c@localhost'] + list(args),
                          capture_output=True, text=True, check=True).stdout.strip()


def test_build_line(work):
    """? prints CYB_BUILD: the diagram in its project (CYBERIADA.md), the commit,
    + when a tracked file of the project changed."""
    folder = os.path.join(work, 'line')
    os.makedirs(folder)
    diagram = shutil.copy(os.path.join(GRAPHS, 'basic.graphml'), folder)
    question = os.path.join(folder, 'build.in')
    with open(question, 'w', encoding='utf-8') as f:
        f.write('?\n')
    result = hsmc(['build', '--platform', 'LinuxConsole', '--out', os.path.join(work, 'program'),
                   '--run', '--input', question, diagram], stdin=subprocess.DEVNULL)
    expected = '> ?\n# cyberiada {}\n'.format(revision.build_id(diagram))
    if result.returncode != 0 or expected not in result.stdout:
        return 'exit {}\n{}{}'.format(result.returncode, result.stdout, result.stderr)
    if shutil.which('git') is None:
        return None
    repo = os.path.join(work, 'repo')
    project = os.path.join(repo, 'voltmeter')
    os.makedirs(os.path.join(project, 'prog'))
    diagram = shutil.copy(os.path.join(GRAPHS, 'basic.graphml'), os.path.join(project, 'prog'))
    marker = os.path.join(project, revision.PROJECT_FILE)
    other = os.path.join(repo, 'README.md')
    for path in (marker, other):
        with open(path, 'w', encoding='utf-8') as f:
            f.write('# text\n')
    git(work, 'init', '-q', repo)
    git(repo, 'add', '-A')
    git(repo, 'commit', '-qm', 'one')
    commit = git(repo, 'rev-parse', 'HEAD')
    fresh = os.path.join(project, 'prog', 'fresh.graphml')
    steps = [(None, None, 'prog/basic.graphml ' + commit),
             (other, None, 'prog/basic.graphml ' + commit),
             (marker, None, 'prog/basic.graphml {}+'.format(commit)),
             (None, fresh, 'prog/fresh.graphml {}+'.format(commit))]
    for changed, path, expected in steps:
        if changed is not None:
            with open(changed, 'a', encoding='utf-8') as f:
                f.write('changed\n')
        if path is not None:
            git(repo, 'checkout', '--', '.')
            shutil.copy(diagram, path)
        got = revision.build_id(path or diagram)
        if got != expected:
            return 'expected {}, got {}'.format(expected, got)
    os.remove(fresh)
    git(repo, 'rm', '-q', marker)
    git(repo, 'commit', '-qm', 'two')
    expected = 'voltmeter/prog/basic.graphml ' + git(repo, 'rev-parse', 'HEAD')
    got = revision.build_id(diagram)
    if got != expected:
        return 'without the project: expected {}, got {}'.format(expected, got)
    return None


def test_upload(work):
    env, log = fake_arduino(work)
    port = device_file(work, 'ttyACM7')
    env['FAKE_BOARDS'] = ports((port, UNO))
    out = os.path.join(work, 'uno', 'basic')
    result = hsmc(['build', '--platform', 'ArduinoUno', '--toolchain', 'arduino-cli', '--out',
                   out, '--upload', os.path.join(GRAPHS, 'basic.graphml')], env=env)
    with open(log, encoding='utf-8') as f:
        calls = f.read().splitlines()
    upload = [c for c in calls if c.startswith('upload ')]
    if result.returncode != 0 or 'board list --format json' not in calls \
       or upload != ['upload --fqbn arduino:avr:uno --port {} {}'.format(port,
                                                                         os.path.abspath(out))]:
        return 'exit {} {}\n{}'.format(result.returncode, calls, result.stdout + result.stderr)
    return None


def fake_make(work):
    """The programs and the core of the toolchain make, logging their calls."""
    env, log = fake_arduino(work)
    directory = os.path.join(work, 'fakemake')
    for name in ('make', 'avr-gcc', 'avrdude'):
        _program(directory, name, FAKE_TOOL)
    core = os.path.join(work, 'arduino', 'hardware', 'arduino', 'avr', 'cores', 'arduino')
    os.makedirs(core, exist_ok=True)
    device_file(core, 'Arduino.h')
    env.update(PATH=directory + os.pathsep + env['PATH'], ARDUINO_DIR=os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(core))))))
    return env, log


def test_upload_make(work):
    env, log = fake_make(work)
    port = device_file(work, 'ttyUSB3')
    out = os.path.abspath(os.path.join(work, 'make', 'basic'))
    for chosen in (['--toolchain', 'make'], []):
        if os.path.exists(log):
            os.remove(log)
        result = hsmc(['build', '--platform', 'ArduinoUno', '--out', out, '--upload', '--port',
                       port, os.path.join(GRAPHS, 'basic.graphml')] + chosen,
                      env=dict(env, HSMC_TOOLCHAIN='make'))
        with open(log, encoding='utf-8') as f:
            calls = [c for c in f.read().splitlines() if c.startswith('make ')]
        expected = ['make -s --no-print-directory -C ' + out,
                    'make -s --no-print-directory -C {} upload PORT={}'.format(out, port)]
        if result.returncode != 0 or calls != expected or \
           'the toolchain make' not in result.stdout or \
           not os.path.isfile(os.path.join(out, 'Makefile')):
            return 'exit {} {}\n{}'.format(result.returncode, calls,
                                           result.stdout + result.stderr)
    return None


def test_no_toolchain(work):
    empty = os.path.join(work, 'empty')
    os.makedirs(empty, exist_ok=True)
    diagnostics = os.path.join(work, 'notoolchain.json')
    result = hsmc(['build', '--platform', 'ArduinoUno', '--out', os.path.join(work, 'none'),
                   '--diagnostics', diagnostics, os.path.join(GRAPHS, 'basic.graphml')],
                  env=dict(os.environ, PATH=empty, ARDUINO_DIR=empty))
    with open(diagnostics, encoding='utf-8') as f:
        rules = [e['rule'] for e in json.load(f) if e['rule'] != 'generator']
    if result.returncode != 3 or rules != ['toolchain'] or \
       'arduino-cli: arduino-cli is not found; install: ' not in result.stderr or \
       'make: make is not found; install: sudo apt install' not in result.stderr:
        return 'exit {} {}\n{}'.format(result.returncode, rules, result.stderr)
    return None


def test_port_access(work):
    env, _ = fake_make(work)
    port = device_file(work, 'ttyACM9', 0o444)
    result = hsmc(['build', '--platform', 'ArduinoUno', '--toolchain', 'make', '--out',
                   os.path.join(work, 'access'), '--upload', '--port', port,
                   os.path.join(GRAPHS, 'basic.graphml')], env=env)
    if os.access(port, os.W_OK):
        return None                  # the superuser writes it anyway
    if result.returncode != 1 or 'no access to {}: add the user to the group dialout'.format(
            port) not in result.stderr:
        return 'exit {}\n{}'.format(result.returncode, result.stderr)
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
    if result.returncode != 3 or rules != ['toolchain'] or \
       'make: make is not found; install: ' not in result.stderr:
        return 'exit {} {}\n{}'.format(result.returncode, rules, result.stderr)
    return None


def main():
    work = tempfile.mkdtemp(prefix='hsmc-build-')
    failed = 0
    try:
        for name, case in [('diagnostics', test_diagnostics), ('input', test_input),
                           ('upload here', test_upload_here),
                           ('detect', test_detect), ('detect sysfs', test_detect_sysfs),
                           ('monitor port', test_monitor_port), ('listed ports', test_listed_ports),
                           ('windows console', test_windows_console), ('build line', test_build_line),
                           ('upload', test_upload), ('upload make', test_upload_make),
                           ('no toolchain', test_no_toolchain), ('port access', test_port_access),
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
