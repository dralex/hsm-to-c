# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The session test: the editor's messages piped into hsmc session, the replies checked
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

import importlib.util
import json
import os
import re
import select
import shutil
import subprocess
import sys
import tempfile
import time

import testenv
from hsmc import platform as places  # pylint: disable=wrong-import-order

GRAPHS = os.path.join(testenv.TEST_DIR, 'graphs')
MICROBIT = os.path.join(testenv.TEST_DIR, 'microbit')
HEART = 'DISPLAY .#.#./#####/#####/.###./..#..'
BOX = os.path.join(os.path.dirname(testenv.REPOSITORY), 'hsm-box', 'diagrams', 'hsm-box.graphml')
TIMEOUT = 120
# the board side of a pty: how long to wait for a line of the monitor
BOARD_WAIT_S = 10
RELAY_WAIT_S = 1
WAIT_STEP_S = 0.1


def session(diagram, messages, tick=None, version=1):
    """The messages of the session, one script piped in."""
    lines = [json.dumps(dict(m, jsonrpc='2.0')) for m in
             [{'id': 1, 'method': 'initialize', 'params': {'session': version}}] + messages +
             [{'id': 2, 'method': 'shutdown'}]]
    argv = [sys.executable, '-m', 'hsmc', 'session', diagram]
    if tick is not None:
        argv += ['--tick', str(tick)]
    result = subprocess.run(argv, input='\n'.join(lines) + '\n', capture_output=True, text=True,
                            timeout=TIMEOUT, check=False)
    return result.returncode, [json.loads(line) for line in result.stdout.splitlines()]


def event(name):
    return {'method': 'event', 'params': {'name': name}}


def step(unit):
    return {'method': 'control', 'params': {'command': 'step', 'unit': unit}}


def kinds(replies, kind):
    return [r['params'] for r in replies if r.get('method') == kind]


def test_basic():
    """The event and the step come at once: one state answers both."""
    code, replies = session(os.path.join(GRAPHS, 'basic.graphml'), [
        event('GO'), step('event'), step('time'),
        {'method': 'control', 'params': {'command': 'restart'}}])
    states = kinds(replies, 'state')
    history = kinds(replies, 'history')
    model = replies[0].get('result', {})
    got = ([s['active'] for s in states], [s['fired'] for s in states],
           [s['time'] for s in states], history, replies[-1])
    expected = ([['n1'], ['n2'], ['n2'], ['n1']], [['e0'], ['e1'], [], ['e0']],
                [0.0, 0.0, 0.1, 0.0],
                [{'event': 'GO', 'time': 0.0, 'origin': 'user', 'outcome': 'fired',
                  'fired': ['e1']}],
                {'id': 2, 'result': {}, 'jsonrpc': '2.0'})
    if code != 0 or model.get('kind') != 'driven' or 'GO' not in model.get('events', []) \
       or got != expected or any(s['queue'] for s in states):
        return 'exit {}\n{}'.format(code, '\n'.join(map(str, replies)))
    return None


def test_queue():
    """An event posted alone: a state shows it queued, the step takes it."""
    process = subprocess.Popen([sys.executable, '-m', 'hsmc', 'session',
                                os.path.join(GRAPHS, 'basic.graphml')],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def send(message):
        process.stdin.write(json.dumps(dict(message, jsonrpc='2.0')) + '\n')
        process.stdin.flush()

    def next_state():
        for line in process.stdout:
            reply = json.loads(line)
            if reply.get('method') == 'state':
                return reply['params']
        return {}

    send({'id': 1, 'method': 'initialize', 'params': {'session': 1}})
    states = [next_state()]
    send(event('GO'))
    states.append(next_state())
    send(step('event'))
    states.append(next_state())
    send({'id': 2, 'method': 'shutdown'})
    process.stdin.close()
    process.stdout.read()
    code = process.wait(timeout=TIMEOUT)
    got = [(s.get('active'), s.get('queue')) for s in states]
    if code != 0 or got != [(['n1'], []), (['n1'], ['GO']), (['n2'], [])]:
        return 'exit {} {}'.format(code, states)
    return None


def test_timer():
    code, replies = session(os.path.join(GRAPHS, 'timer.graphml'),
                            [step('time'), step('time'), step('time'), step('time')], tick=1000)
    history = [(h['event'], h['outcome'], h['fired']) for h in kinds(replies, 'history')]
    logs = [l['text'] for l in kinds(replies, 'log')]
    last = kinds(replies, 'state')[-1]
    expected = [('TIME_TICK_1S', 'fired', ['n1']), ('TIME_TICK_1S', 'fired', ['n1']),
                ('timer.ELAPSED', 'fired', ['e1'])]
    if code != 0 or history != expected or last['status'] != 'finished' \
       or last['active'] != ['n2'] or 'elapsed at 2500' not in logs:
        return 'exit {}\n{}'.format(code, '\n'.join(map(str, replies)))
    return None


def test_aliases():
    """The session offers the aliases after the events and takes one; the program tells its
    events by their own names."""
    code, replies = session(os.path.join(GRAPHS, 'aliases.graphml'),
                            [event('START'), step('event'), event('START'), step('event'),
                             step('time')], tick=300)
    names = replies[0].get('result', {}).get('events', [])
    history = [(h['event'], h['outcome'], h['fired']) for h in kinds(replies, 'history')]
    expected = [('START', 'fired', ['n1']), ('START', 'fired', ['e1']),
                ('timer.ELAPSED', 'fired', ['n2'])]
    if code != 0 or names[-3:] != ['START', 'TIMER_ELAPSED', 'HALT'] or \
       'buttonA.CLICK' not in names or history != expected:
        return 'exit {} {}\n{}'.format(code, names, '\n'.join(map(str, replies)))
    return None


def test_lines():
    """The session protocol 2: the lines of the program are `line`, not `log`."""
    code, replies = session(os.path.join(GRAPHS, 'timer.graphml'),
                            [step('time'), step('time'), step('time')], tick=1000, version=2)
    lines = [l['text'] for l in kinds(replies, 'line')]
    logs = [l['text'] for l in kinds(replies, 'log')]
    if code != 0 or 'elapsed at 2500' not in lines or 'elapsed at 2500' in logs:
        return 'exit {}\n{}'.format(code, '\n'.join(map(str, replies)))
    return None


def stream(params):
    return {'id': 3, 'method': 'input', 'params': params}


def play(speed):
    return {'method': 'control', 'params': {'command': 'run', 'speed': speed}}


def live(diagram, messages, version=2, end='paused'):
    """The messages up to the end of the run, then those of the shutdown."""
    process = subprocess.Popen([sys.executable, '-m', 'hsmc', 'session', diagram],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def send(message):
        process.stdin.write(json.dumps(dict(message, jsonrpc='2.0')) + '\n')
        process.stdin.flush()

    send({'id': 1, 'method': 'initialize', 'params': {'session': version}})
    for message in messages:
        send(message)
    replies = []
    running = False
    for line in process.stdout:
        replies.append(json.loads(line))
        if replies[-1].get('method') == 'state':
            status = replies[-1]['params']['status']
            if running and status == end:
                break
            running = running or status == 'running'
    send({'id': 2, 'method': 'shutdown'})
    process.stdin.close()
    replies += [json.loads(line) for line in process.stdout]
    return process.wait(timeout=TIMEOUT), replies


def test_scenario():
    """A run of a scenario prints the lines of the scenario action and stops at
    its end; the build line is the first; a paced run prints the same."""
    diagram = os.path.join(GRAPHS, 'components.graphml')
    scenario = os.path.join(GRAPHS, 'components.in')
    with open(scenario, encoding='utf-8') as f:
        text = f.read()
    items = [line for line in text.splitlines() if line and not line.startswith('#')]
    with open(os.path.join(GRAPHS, 'components.txt'), encoding='utf-8') as f:
        expected = [line for line in f.read().splitlines()
                    if not line.startswith(('> ', 'ENTER ', 'EXIT ', 'EVENT '))]
    for params, speed in [({'path': scenario}, 0), ({'text': text}, 10)]:
        code, replies = live(diagram, [stream(params), play(speed)])
        reply = [i for i, r in enumerate(replies) if r.get('id') == 3][0]
        lines = [l['text'] for l in kinds(replies[reply:], 'line')]
        states = kinds(replies, 'state')
        rows = [h['event'] for h in kinds(replies, 'history') if h['origin'] == 'input']
        if code != 0 or not replies[0]['result'].get('stream') \
           or [i['event'] for i in replies[reply]['result']['items']] != items \
           or not lines or not re.match(r'# cyberiada \S*components.graphml \S+$', lines[0]) \
           or lines[1:] != expected or rows != items \
           or states[-1]['position'] != len(items):
            return 'speed {}: exit {} {}\n{}'.format(speed, code, expected,
                                                     '\n'.join(map(str, replies)))
    return None


def test_scenario_steps():
    """A step takes the next line; a file that is not there is refused."""
    code, replies = session(os.path.join(GRAPHS, 'basic.graphml'), [
        stream({'path': os.path.join(GRAPHS, 'missing.in')}),
        stream({'text': '# a comment\nGO\n\n+50\nNOBODY\n'}),
        step('event'), step('event'), step('event')])
    answers = [r for r in replies if r.get('id') == 3]
    history = [(h['event'], h['origin'], h.get('outcome')) for h in kinds(replies, 'history')]
    last = kinds(replies, 'state')[-1]
    if code != 0 or answers[0].get('error', {}).get('code') != -32602 \
       or [i['event'] for i in answers[1]['result']['items']] != ['GO', '+50', 'NOBODY'] \
       or history != [('GO', 'input', 'fired'), ('+50', 'input', None),
                      ('NOBODY', 'input', 'dropped')] \
       or (last['position'], last['time']) != (3, 0.05):
        return 'exit {}\n{}'.format(code, '\n'.join(map(str, replies)))
    return None


def monitor(diagram, messages=(), args=(), env=None):
    """The messages of a monitor refusing to start, one script piped in."""
    lines = [json.dumps(dict(m, jsonrpc='2.0')) for m in
             [{'id': 1, 'method': 'initialize', 'params': {'session': 2}}] + list(messages) +
             [{'id': 2, 'method': 'shutdown'}]]
    result = subprocess.run([sys.executable, '-m', 'hsmc', 'monitor', diagram] + list(args),
                            input='\n'.join(lines) + '\n', capture_output=True, text=True,
                            timeout=TIMEOUT, env=env, check=False)
    return result.returncode, [json.loads(line) for line in result.stdout.splitlines()]


def test_monitor_refused():
    """No board on the console, no serial port in the program, no pyserial."""
    shadow = tempfile.mkdtemp(prefix='hsmc-noserial-')
    try:
        os.makedirs(os.path.join(shadow, 'serial'))
        with open(os.path.join(shadow, 'serial', '__init__.py'), 'w', encoding='utf-8') as f:
            f.write("raise ImportError('hidden by the test')\n")
        hidden = dict(os.environ, PYTHONPATH=os.pathsep.join(
            [shadow, os.environ.get('PYTHONPATH', '')]))
        cases = [(os.path.join(GRAPHS, 'basic.graphml'), [], None, 'no board to monitor'),
                 (os.path.join(GRAPHS, 'timer.graphml'), ['--platform', 'ArduinoUno'], None,
                  'does not use the serial port'),
                 (os.path.join(GRAPHS, 'components_uno.graphml'), [], hidden, 'python3-serial')]
        for diagram, args, env, text in cases:
            code, replies = monitor(diagram, args=args, env=env)
            error = replies[0].get('error', {}) if replies else {}
            if code != 1 or error.get('code') != -32603 or text not in error.get('message', ''):
                return '{}: exit {} {}'.format(os.path.basename(diagram), code, replies)
    finally:
        shutil.rmtree(shadow)
    return None


def board_line(master):
    """A line the monitor wrote to the board."""
    data = b''
    end = time.monotonic() + BOARD_WAIT_S
    while time.monotonic() < end and not data.endswith(b'\n'):
        ready, _, _ = select.select([master], [], [], WAIT_STEP_S)
        if ready:
            data += os.read(master, 1)
    return data.decode('utf-8', errors='replace')


def relay(version, lose):
    """The monitor on a pty: ? out, the board lines in, an event out; the
    board end of the pty closed first when lose."""
    master, slave = os.openpty()
    process = subprocess.Popen([sys.executable, '-m', 'hsmc', 'monitor',
                                os.path.join(GRAPHS, 'components_uno.graphml'),
                                '--port', os.ttyname(slave)],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    def send(message):
        process.stdin.write(json.dumps(dict(message, jsonrpc='2.0')) + '\n')
        process.stdin.flush()
    try:
        send({'id': 1, 'method': 'initialize', 'params': {'session': version}})
        asked = board_line(master)
        os.write(master, b'# cyberiada test 1234\r\n12;34\n')
        time.sleep(RELAY_WAIT_S)
        send(event('GO'))
        posted = board_line(master)
        if lose:
            os.close(master)
            time.sleep(RELAY_WAIT_S)
        send({'id': 2, 'method': 'shutdown'})
        out, _ = process.communicate(timeout=TIMEOUT)
    finally:
        os.close(slave)
        if not lose:
            os.close(master)
    return asked, posted, process.returncode, [json.loads(line) for line in out.splitlines()]


def test_monitor_relay():
    if importlib.util.find_spec('serial') is None:
        print('skip monitor relay: pyserial is not installed')
        return None
    for version, lose, kind in [(2, True, 'line'), (1, False, 'log')]:
        asked, posted, code, replies = relay(version, lose)
        texts = [p['text'] for p in kinds(replies, kind)]
        states = [(s['status'], s.get('text', '')) for s in kinds(replies, 'state')]
        model = replies[0].get('result', {}) if replies else {}
        finished = [s for s in states if s[0] == 'finished']
        if code != 0 or asked != '?\n' or posted != 'GO\n' or model.get('kind') != 'observed' \
           or texts[:2] != ['# cyberiada test 1234', '12;34'] \
           or not states or not states[0][1].endswith('at 9600 baud') \
           or (lose and not finished[0][1].startswith('the port is lost')) \
           or (not lose and finished) or replies[-1].get('result') != {}:
            return 'protocol {}: exit {} {!r} {!r}\n{}'.format(
                version, code, asked, posted, '\n'.join(map(str, replies)))
    return None


def test_box():
    if not os.path.isfile(BOX):
        return None
    code, replies = session(BOX, [event('keyOk.DOWN'), step('event'), event('keyRed.DOWN'),
                                  step('event')])
    states = kinds(replies, 'state')
    # the setup starts at 5 minutes (300 s) through the choice; its branch edge is not pinned
    expected = [(['n0', 'n0::n3'], ['n3-n0', 'n0::n0-n0::n5', 'n0::n5']),
                (['n1', 'n1::n0'], ['n0-n1', 'n1::n3-n1::n0']),
                (['n1', 'n1::n1'], ['n1::n0-n1::n1'])]
    got = [(s['active'], s['fired'][:len(fired)]) for s, (_, fired) in
           zip([s for s in states if s['fired']], expected)]
    if code != 0 or got != expected:
        return 'exit {}\n{}'.format(code, '\n'.join(map(str, replies)))
    return None


def test_refused():
    code, replies = session(os.path.join(GRAPHS, 'history.graphml'), [])
    error = replies[0].get('error', {}) if replies else {}
    if code != 1 or error.get('code') != -32603 or 'history' not in error.get('message', ''):
        return 'exit {} {}'.format(code, replies)
    return None


def test_build_failed():
    code, replies = session(os.path.join(testenv.TEST_DIR, 'check', 'bad.graphml'), [step('event')])
    diagnostics = kinds(replies, 'diagnostics')
    elements = {d.get('element') for d in (diagnostics[0] if diagnostics else [])}
    states = kinds(replies, 'state')
    if code != 0 or not {'n1', 'e1'} <= elements or not states \
       or any(s['status'] != 'finished' for s in states):
        return 'exit {}\n{}'.format(code, '\n'.join(map(str, replies)))
    return None


def test_run():
    """A run as fast as possible to the end of the machine, then the shutdown."""
    process = subprocess.Popen([sys.executable, '-m', 'hsmc', 'session',
                                os.path.join(GRAPHS, 'timer.graphml')],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def send(message):
        process.stdin.write(json.dumps(dict(message, jsonrpc='2.0')) + '\n')
        process.stdin.flush()

    send({'id': 1, 'method': 'initialize', 'params': {'session': 1}})
    send({'method': 'control', 'params': {'command': 'run', 'speed': 0}})
    replies = []
    for line in process.stdout:
        replies.append(json.loads(line))
        params = replies[-1].get('params', {})
        if replies[-1].get('method') == 'state' and params.get('status') == 'finished':
            break
    send({'id': 2, 'method': 'shutdown'})
    process.stdin.close()
    replies += [json.loads(line) for line in process.stdout]
    code = process.wait(timeout=TIMEOUT)
    events = [h['event'] for h in kinds(replies, 'history')]
    if code != 0 or events != ['TIME_TICK_1S', 'TIME_TICK_1S', 'timer.ELAPSED'] \
       or replies[-1].get('result') != {}:
        return 'exit {}\n{}'.format(code, '\n'.join(map(str, replies)))
    return None


def test_microbit():
    """A micro:bit diagram on the emulator: the marks of the console, the
    display in the log; the restart ends QEMU by EOT at once."""
    toolchain = places.load_platform('MicrobitV1', []).toolchains[0]
    missing = places.probe(toolchain) or \
        ('' if shutil.which('qemu-system-arm') else 'qemu-system-arm is not found')
    if missing:
        print('skip micro:bit: {}'.format(missing))
        return None
    started = time.monotonic()
    code, replies = session(os.path.join(MICROBIT, 'display.graphml'), [
        event('NEXT'), step('event'), {'method': 'control', 'params': {'command': 'restart'}}])
    elapsed = time.monotonic() - started
    states = kinds(replies, 'state')
    logs = [l['text'] for l in kinds(replies, 'log')]
    got = ([s['active'] for s in states], [s['fired'] for s in states])
    expected = ([['n1'], ['n2'], ['n1']], [['e0'], ['e1'], ['e0']])
    if code != 0 or got != expected or logs.count(HEART) != 2:
        return 'exit {} in {:.1f} s\n{}'.format(code, elapsed, '\n'.join(map(str, replies)))
    return None


def main():
    failed = 0
    for name, case in [('basic', test_basic), ('queue', test_queue), ('timer', test_timer),
                       ('lines', test_lines), ('aliases', test_aliases),
                       ('scenario', test_scenario),
                       ('scenario steps', test_scenario_steps), ('hsm-box', test_box),
                       ('micro:bit', test_microbit), ('run', test_run),
                       ('refused', test_refused),
                       ('build failed', test_build_failed),
                       ('monitor refused', test_monitor_refused),
                       ('monitor relay', test_monitor_relay)]:
        problem = case()
        if problem:
            print('FAIL {}: {}'.format(name, problem))
            failed += 1
        else:
            print('ok   {}'.format(name))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
