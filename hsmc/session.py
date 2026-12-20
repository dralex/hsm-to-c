# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The session of the editor: the console program of a diagram run step by step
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
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import time

from hsmd.session import Channel, element, unique

from hsmc import cli
from hsmc import findings as found
from hsmc import platform as places
from hsmc.gencode import Generator, GeneratorError, sketch_name
from hsmc.manifest import ManifestError

DEFAULT_TICK_MS = 100
SPEEDS = [1, 10, 0]
# a step of the event unit and a run as fast as possible give up after these ticks
IDLE_TICKS = 1000
WAIT_SLICE_S = 0.05
RUN_STATE_INTERVAL_S = 0.1
# the state of a posted event waits for a step sent with it, which reports both: one
# state answers the step (the editor posts and steps at once)
POSTED_STATE_DELAY_S = 0.1
STOP_TIMEOUT_S = 2
MS_IN_SECOND = 1000.0
PAUSED, RUNNING, WAITING, FINISHED = 'paused', 'running', 'waiting', 'finished'
ERROR_INTERNAL = -32603
ERROR_UNKNOWN_METHOD = -32601
ERROR_INVALID_PARAMS = -32602
# the session protocol of CyberiadaPro that takes the lines of a program as `line`
LINE_PROTOCOL = 2
# asks the program for its build line
BUILD_QUERY = '?'
# a line of a scenario that advances the clock
ADVANCE = re.compile(r'\+(\d+)$')
COMMENT = '#'
# a line of a scenario that drives a device of the simulation, no event
DEVICE = '@'


def protocol(params):
    """The session protocol the editor runs, from the initialize parameters."""
    version = params.get('session')
    return version if isinstance(version, int) and version > 0 else 1


def program_line(channel, version, text):
    """A line the program printed: `line` (protocol 2, a recording), else `log`."""
    if version >= LINE_PROTOCOL:
        channel.notify('line', {'text': text})
    else:
        channel.log(text)


def scenario_lines(text):
    """The lines of a scenario sent to the program: no comments, no empty ones."""
    lines = [line.strip() for line in text.splitlines()]
    return [line for line in lines if line and not line.startswith(COMMENT)]


class Program:
    """The program in its session mode: a line in, the trace up to READY out;
    the end text (the EOT of an emulator) sent before the input closes."""

    def __init__(self, argv, end=None):
        self.process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        text=True, bufsize=1, errors='replace')
        self.end = end
        self.time_ms = 0
        self.ended = False

    def read(self):
        lines = []
        while True:
            line = self.process.stdout.readline()
            if not line:
                self.ended = True
                return lines
            line = line.rstrip('\n')
            if line.startswith('READY '):
                self.time_ms = int(line.split()[1])
                return lines
            lines.append(line)

    def send(self, text):
        if self.ended:
            return []
        try:
            self.process.stdin.write(text + '\n')
            self.process.stdin.flush()
        except (BrokenPipeError, OSError):
            self.ended = True
            return []
        return self.read()

    def stop(self):
        try:
            if self.end and not self.ended:
                self.process.stdin.write(self.end)
                self.process.stdin.flush()
            self.process.stdin.close()
            self.process.wait(timeout=STOP_TIMEOUT_S)
        except (OSError, subprocess.TimeoutExpired):
            self.process.kill()
            self.process.wait()


class Session:
    """The editor's session (CyberiadaPro session protocol 1 or 2) of the console
    program built from a diagram."""

    def __init__(self, args):
        self.args = args
        self.tick = args.tick
        self.channel = Channel()
        self.generator = None
        self.protocol = 1
        self.argv = None               # the session command of the program
        self.end = None
        self.workdir = None
        self.program = None
        self.broken = None             # the reason the program cannot run
        self.queue = []
        self.scenario = None           # the lines of the scenario given as the stream
        self.position = 0              # the next of them
        self.raw_active = []           # the ids entered and not left, in their order
        self.fired = []
        self.status = PAUSED
        self.running = False
        self.speed = SPEEDS[0]
        self.run_wall = 0.0
        self.run_virtual = 0.0
        self.idle = 0
        self.last_state = 0.0
        self.posted = False            # a posted event not reported yet
        self.done = False
        self.code = 0

    # ------------------------------------------------------------------------
    # the channel

    def serve(self):
        messages = self.channel.messages
        self.channel.listen()
        try:
            while not self.done:
                if self.running:
                    while not messages.empty() and not self.done:
                        self.handle(messages.get())
                    if self.running and not self.done:
                        self.run_once()
                else:
                    try:
                        message = messages.get(timeout=POSTED_STATE_DELAY_S if self.posted else None)
                    except queue.Empty:
                        self.report([])
                        continue
                    self.handle(message)
        finally:
            if self.program is not None:
                self.program.stop()
            if self.workdir is not None:
                shutil.rmtree(self.workdir, ignore_errors=True)
        return self.code

    def handle(self, message):
        method = message.get('method')
        ident = message.get('id')
        params = message.get('params') if isinstance(message.get('params'), dict) else {}
        if method == 'initialize':
            self.protocol = protocol(params)
            self.initialize(ident)
        elif method == 'control':
            self.control(params)
        elif method == 'event':
            self.post(params)
        elif method == 'input':
            self.load(ident, params)
        elif method == 'shutdown':
            self.channel.reply(ident, {})
            self.done = True
        elif ident is not None and method is not None:
            self.channel.reply_error(ident, ERROR_UNKNOWN_METHOD, 'unknown method ' + method)

    def initialize(self, ident):
        args = self.args
        try:
            self.generator = Generator(args.diagram, main=args.main,
                                       platform=cli.run_platform(args, []), project=args.project)
        except (GeneratorError, ManifestError) as e:
            self.channel.reply_error(ident, ERROR_INTERNAL, str(e))
            self.done = True
            self.code = 1
            return
        self.channel.reply(ident, {'kind': 'driven',
                                   'controls': ['step', 'run', 'pause', 'restart'],
                                   'steps': ['event', 'time'], 'speeds': SPEEDS,
                                   'events': list(self.generator.signals), 'stream': True})
        for warning in self.generator.warnings:
            self.channel.log(warning, 'warning')
        self.build()
        if self.broken is None:
            self.start()
        self.report([])

    def build(self):
        generator = self.generator
        self.workdir = tempfile.mkdtemp(prefix='hsmc-session-')
        outdir = os.path.join(self.workdir, sketch_name(
            os.path.splitext(os.path.basename(self.args.diagram))[0]))
        findings = []
        try:
            generator.write(outdir)
            findings = found.generator_findings(generator)
            values = {'dir': outdir, 'sketch': generator.sketch, 'port': '', 'fqbn': ''}
            toolchain = places.select_toolchain(generator.platform)
            command = places.command(toolchain, 'build', values)
            result = subprocess.run(command, capture_output=True, text=True, errors='replace',
                                    check=False)
            output = result.stdout + result.stderr
            findings += found.compiler_findings(generator, output, result.returncode)
            if result.returncode != 0:
                for line in output.splitlines():
                    self.channel.log(line, 'error')
                self.broken = 'the build failed'
            self.argv = places.command(toolchain, 'session', values)
            if self.argv is None:
                raise ManifestError('the platform {} has no session'.format(
                    generator.platform.id))
            places.check_run_tools(toolchain)
            self.argv = places.executable(self.argv)
            self.end = generator.platform.run_end
        except OSError as e:
            findings.append(found.error_finding(e, found.RULE_TOOLCHAIN))
            self.broken = 'cannot run {}: {}'.format(e.filename or 'the build', e.strerror)
        except (GeneratorError, ManifestError) as e:
            findings.append(found.error_finding(e))
            self.broken = str(e)
        if self.broken is not None:
            self.channel.log(self.broken, 'error')
        if findings:
            self.channel.notify('diagnostics', [f.diagnostic() for f in findings])

    def start(self):
        self.queue = []
        self.position = 0
        self.raw_active = []
        self.fired = []
        self.status = PAUSED
        self.program = Program(self.argv, self.end)
        lines = self.program.read()
        if self.protocol >= LINE_PROTOCOL:
            # the build line goes first, as a board prints it
            lines = self.program.send(BUILD_QUERY) + lines
        self.absorb(lines)

    def restart(self):
        self.running = False
        if self.broken is None:
            if self.program is not None:
                self.program.stop()
            self.start()
        self.report([])

    def load(self, ident, params):
        """The scenario of the stream; the program starts again with it."""
        path = params.get('path')
        text = params.get('text')
        if isinstance(path, str):
            try:
                with open(path, encoding='utf-8') as source:
                    text = source.read()
            except (OSError, UnicodeDecodeError) as e:
                self.channel.reply_error(ident, ERROR_INVALID_PARAMS,
                                         'the scenario cannot be read: {}'.format(e))
                return
        self.scenario = scenario_lines(text if isinstance(text, str) else '')
        self.channel.reply(ident, {'items': [{'event': line} for line in self.scenario]})
        self.restart()

    # ------------------------------------------------------------------------
    # the trace

    def absorb(self, lines, event=None, origin='user'):
        """The trace of a step: the active states, the fired transitions, the
        history rows; the other lines go to the log."""
        rows = []
        current = {'event': event, 'origin': origin, 'fired': []} if event else None
        fired = []
        for line in lines:
            kind, _, rest = line.partition(' ')
            if kind == 'ENTER':
                self.raw_active.append(rest)
            elif kind == 'EXIT':
                if rest in self.raw_active:
                    self.raw_active.remove(rest)
            elif kind == 'FIRE':
                fired.append(element(rest))
                if current is not None:
                    current['fired'].append(element(rest))
            elif kind == 'EVENT':
                if current is not None:
                    rows.append(self.row(current))
                current = {'event': rest, 'origin': 'model', 'fired': []}
            elif kind == 'ERROR':
                self.channel.log(rest, 'error')
            elif line.startswith('unknown event: '):
                self.channel.log(line, 'warning')
            else:
                program_line(self.channel, self.protocol, line)
        if current is not None:
            rows.append(self.row(current))
        self.fired = unique(self.fired + fired)
        return rows

    def row(self, current):
        row = {'event': current['event'], 'time': self.program.time_ms / MS_IN_SECOND,
               'origin': current['origin'], 'fired': unique(current['fired'])}
        if current['fired']:
            row['outcome'] = 'fired'
        elif not (ADVANCE.match(current['event']) or current['event'].startswith(DEVICE)):
            row['outcome'] = 'dropped'
        return row

    def report(self, rows, throttled=False):
        self.posted = False
        for row in rows:
            self.channel.notify('history', row)
        if throttled and time.monotonic() - self.last_state < RUN_STATE_INTERVAL_S:
            return
        self.last_state = time.monotonic()
        ended = self.broken is not None or self.program is None or self.program.ended
        params = {'status': FINISHED if ended else (RUNNING if self.running else self.status),
                  'active': unique(element(i) for i in self.raw_active),
                  'fired': self.fired, 'queue': list(self.queue),
                  'time': (self.program.time_ms if self.program else 0) / MS_IN_SECOND}
        if self.scenario is not None:
            params['position'] = self.position
        if self.broken is not None:
            params['text'] = self.broken
        elif self.program is not None and self.program.ended:
            params['text'] = 'the program has ended'
        self.fired = []
        self.channel.notify('state', params)

    # ------------------------------------------------------------------------
    # the steps

    def runnable(self):
        return self.program is not None and not self.program.ended and self.broken is None

    def control(self, params):
        command = params.get('command')
        if command == 'restart':
            self.restart()
        elif command == 'pause':
            self.running = False
            self.status = PAUSED
            self.report([])
        elif command == 'run':
            speed = params.get('speed', SPEEDS[0])
            self.speed = speed if isinstance(speed, (int, float)) and speed >= 0 else SPEEDS[0]
            self.running = self.runnable()
            self.run_wall = time.monotonic()
            self.run_virtual = self.program.time_ms / MS_IN_SECOND if self.program else 0.0
            self.idle = 0
            self.report([])
        elif command == 'step':
            self.running = False
            self.status = PAUSED
            rows = []
            if self.runnable():
                rows = self.step_time() if params.get('unit') == 'time' else self.step_event()
            self.report(rows)

    def post(self, params):
        name = params.get('name')
        if isinstance(name, str) and name.strip():
            self.queue.append(name.strip())
            self.posted = not self.running

    def send_queued(self):
        name = self.queue.pop(0)
        return self.absorb(self.program.send(name), name, 'user')

    def remains(self):
        """The scenario has not ended."""
        return self.position < len(self.scenario or [])

    def send_scenario(self):
        """The next line of the scenario."""
        line = self.scenario[self.position]
        self.position += 1
        return self.absorb(self.program.send(line), line, 'input')

    def next_advance(self):
        """The ms the next step of a run advances the clock by; a +N line goes whole,
        so the program prints the same at any speed."""
        if not self.remains():
            return self.tick
        step = ADVANCE.match(self.scenario[self.position])
        return int(step.group(1)) if step else 0

    def step_time(self):
        return self.absorb(self.program.send('+{}'.format(self.tick)))

    def step_event(self):
        """The next queued event, else the next line of the scenario; else the clock
        goes on until a time event."""
        if self.queue:
            return self.send_queued()
        if self.remains():
            return self.send_scenario()
        for _ in range(IDLE_TICKS):
            rows = self.step_time()
            if rows or not self.runnable():
                return rows
        self.status = WAITING
        return []

    def run_once(self):
        if not self.runnable():
            self.running = False
            self.report([])
            return
        if self.queue:
            self.report(self.send_queued(), throttled=True)
            return
        if self.speed > 0:
            # the virtual clock follows the wall clock times the speed
            allowed = self.run_virtual + (time.monotonic() - self.run_wall) * self.speed
            due = (self.program.time_ms + self.next_advance()) / MS_IN_SECOND
            if due > allowed:
                time.sleep(min(WAIT_SLICE_S, (due - allowed) / self.speed))
                return
        if self.remains():
            rows = self.send_scenario()
            if not self.remains():
                # a run stops at the end of the scenario
                self.running = False
                self.status = PAUSED
            self.report(rows, throttled=self.running and self.runnable())
            return
        rows = self.step_time()
        if rows:
            self.idle = 0
        elif self.speed == 0:
            self.idle += 1
            if self.idle >= IDLE_TICKS:
                self.running = False
                self.status = WAITING
        self.report(rows, throttled=self.running and self.runnable())


def run(argv=None):
    parser = cli.make_parser('python3 -m hsmc session',
                             'Serve the editor session of a diagram run on the console or '
                             'the emulator of its platform')
    parser.add_argument('--tick', type=int, default=DEFAULT_TICK_MS, metavar='MS',
                        help='the step of the clock, ms ({} by default)'.format(DEFAULT_TICK_MS))
    args = parser.parse_args(argv)
    if args.tick <= 0:
        parser.error('the tick must be positive')
    return Session(args).serve()


if __name__ == '__main__':
    sys.exit(run())
