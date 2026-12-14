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

import json
import os
import shutil
import subprocess
import sys
import time

import testenv
from hsmc import platform as places  # pylint: disable=wrong-import-order

GRAPHS = os.path.join(testenv.TEST_DIR, 'graphs')
MICROBIT = os.path.join(testenv.TEST_DIR, 'microbit')
HEART = 'DISPLAY .#.#./#####/#####/.###./..#..'
BOX = os.path.join(os.path.dirname(testenv.REPOSITORY), 'hsm-box', 'diagrams', 'hsm-box.graphml')
TIMEOUT = 120


def session(diagram, messages, tick=None):
    """The messages of the session, one script piped in."""
    lines = [json.dumps(dict(m, jsonrpc='2.0')) for m in
             [{'id': 1, 'method': 'initialize', 'params': {'session': 1}}] + messages +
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
                ('TIMER_ELAPSED', 'fired', ['e1'])]
    if code != 0 or history != expected or last['status'] != 'finished' \
       or last['active'] != ['n2'] or 'elapsed at 2500' not in logs:
        return 'exit {}\n{}'.format(code, '\n'.join(map(str, replies)))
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
    if code != 0 or events != ['TIME_TICK_1S', 'TIME_TICK_1S', 'TIMER_ELAPSED'] \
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
    for name, case in [('basic', test_basic), ('queue', test_queue), ('timer', test_timer), ('hsm-box', test_box),
                       ('micro:bit', test_microbit), ('run', test_run),
                       ('refused', test_refused),
                       ('build failed', test_build_failed)]:
        problem = case()
        if problem:
            print('FAIL {}: {}'.format(name, problem))
            failed += 1
        else:
            print('ok   {}'.format(name))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
