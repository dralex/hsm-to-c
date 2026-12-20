# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The monitor of the editor: the serial port of a board running the program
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

import importlib
import os
import re
import sys
import threading

from hsmd.session import Channel

from hsmc import arduino
from hsmc import cli
from hsmc.gencode import Generator, GeneratorError
from hsmc.manifest import ManifestError
from hsmc.session import ERROR_INTERNAL, ERROR_UNKNOWN_METHOD, FINISHED, RUNNING, protocol, \
    program_line

SERIAL = 'serial'
BAUD = 'baud'
# the speed of a platform without the baud parameter (the micro:bit)
DEFAULT_BAUD = 115200
READ_TIMEOUT_S = 0.2
PYSERIAL_HINT = 'the monitor needs pyserial: {}'.format(
    'sudo apt install python3-serial (or pip install pyserial)'
    if sys.platform.startswith('linux') else
    '"{}" -m pip install pyserial'.format(sys.executable))
# asks the board for its build line
BUILD_QUERY = '?'


def usb_ids(platform):
    """The USB ids of the boards of the platform; None: the platform has no board."""
    if platform.arduino is not None:
        return platform.arduino['usb']
    if platform.drive is not None:
        return platform.drive['usb']
    return None


def listed_ports():
    """The USB serial ports pyserial lists (Windows, macOS), as arduino.usb_ports."""
    ports = importlib.import_module(SERIAL + '.tools.list_ports').comports()
    return [(p.device, '{:04x}:{:04x}'.format(p.vid, p.pid), p.description or '')
            for p in ports if p.vid is not None and p.pid is not None]


def find_port(platform, ids, sysfs=arduino.SYSFS, dev=arduino.DEV):
    """The serial port of the one board of the platform; else of the one USB
    serial converter (a clone board)."""
    ports = arduino.usb_ports(sysfs, dev) if os.path.isdir(sysfs) else listed_ports()
    boards = [port for port, ident, _ in ports if ident in ids]
    if len(boards) == 1:
        return boards[0]
    if boards:
        raise ManifestError("several {} boards are connected ({}): give the port".format(
            platform.id, ', '.join(boards)))
    if len(ports) == 1:
        return ports[0][0]
    raise ManifestError("no {} is connected; the serial ports: {}".format(
        platform.id, ', '.join(p[0] for p in ports) or 'none'))


def baud(generator):
    """baud of the serial component of the program, the default without it."""
    value = generator.settings.get(SERIAL, {}).get(BAUD)
    found = re.match(r'\s*(\d+)', str(value)) if value is not None else None
    return int(found.group(1)) if found else DEFAULT_BAUD


class Monitor:
    """The observed session (CyberiadaPro session protocol 1 or 2): the lines of
    the board in, the events of the editor out."""

    def __init__(self, args):
        self.args = args
        self.channel = Channel()
        self.protocol = 1
        self.port = None
        self.serial = None             # the pyserial module
        self.lock = threading.Lock()
        self.done = False
        self.code = 0

    def serve(self):
        self.channel.listen()
        try:
            while not self.done:
                self.handle(self.channel.messages.get())
        finally:
            self.close()
        return self.code

    def handle(self, message):
        method = message.get('method')
        ident = message.get('id')
        params = message.get('params') if isinstance(message.get('params'), dict) else {}
        if method == 'initialize':
            self.protocol = protocol(params)
            self.initialize(ident)
        elif method == 'event':
            self.post(params)
        elif method == 'shutdown':
            self.close()
            self.channel.reply(ident, {})
            self.done = True
        elif ident is not None and method is not None:
            self.channel.reply_error(ident, ERROR_UNKNOWN_METHOD, 'unknown method ' + method)

    def refuse(self, ident, text):
        self.channel.reply_error(ident, ERROR_INTERNAL, text)
        self.done = True
        self.code = 1

    def initialize(self, ident):
        args = self.args
        try:
            generator = Generator(args.diagram, main=args.main, platform=args.platform,
                                  project=args.project)
        except (GeneratorError, ManifestError) as e:
            self.refuse(ident, str(e))
            return
        ids = usb_ids(generator.platform)
        if ids is None:
            self.refuse(ident, 'the platform {} has no board to monitor: run the diagram '
                               'step by step'.format(generator.platform.id))
            return
        if SERIAL not in [c.name for c in generator.components]:
            self.refuse(ident, 'the program does not use the serial port: the board '
                               'prints nothing')
            return
        try:
            self.serial = importlib.import_module(SERIAL)
        except ImportError:
            self.refuse(ident, PYSERIAL_HINT)
            return
        self.channel.reply(ident, {'kind': 'observed', 'events': list(generator.signals),
                                   'save': True})
        for warning in generator.warnings:
            self.channel.log(warning, 'warning')
        speed = baud(generator)
        try:
            name = args.port or find_port(generator.platform, ids)
            self.port = self.serial.Serial(port=name, baudrate=speed, timeout=READ_TIMEOUT_S)
        except (ManifestError, OSError, self.serial.SerialException) as e:
            self.finish(str(e))
            return
        self.channel.notify('state', {'status': RUNNING,
                                      'text': '{} at {} baud'.format(name, speed)})
        threading.Thread(target=self.read, daemon=True).start()
        self.write(BUILD_QUERY)

    def finish(self, reason):
        self.channel.log(reason, 'error')
        self.channel.notify('state', {'status': FINISHED, 'text': reason})

    def read(self):
        """The lines of the board until the port is closed or lost."""
        pending = b''
        port = self.port
        while True:
            try:
                data = port.readline()
            except (OSError, self.serial.SerialException, TypeError, AttributeError) as e:
                # a port closed by the shutdown raises too
                if self.port is not None:
                    self.finish('the port is lost: {}'.format(e))
                return
            if not data:
                continue
            pending += data
            if not pending.endswith(b'\n'):
                continue
            text = pending.decode('utf-8', errors='replace').rstrip('\r\n')
            pending = b''
            program_line(self.channel, self.protocol, text)

    def write(self, text):
        with self.lock:
            if self.port is None:
                return
            try:
                self.port.write((text + '\n').encode('utf-8'))
            except (OSError, self.serial.SerialException) as e:
                self.channel.log('cannot write to the port: {}'.format(e), 'error')

    def post(self, params):
        name = params.get('name')
        if isinstance(name, str) and name.strip():
            self.write(name.strip())

    def close(self):
        with self.lock:
            port, self.port = self.port, None
        if port is not None:
            try:
                port.close()
            except (OSError, self.serial.SerialException):
                pass


def run(argv=None):
    parser = cli.make_parser('python3 -m hsmc monitor',
                             'Relay the serial port of the board running the program of a '
                             'diagram to the editor session')
    parser.add_argument('--port', metavar='PORT',
                        help='the serial port; the connected board of the platform by default')
    args = parser.parse_args(argv)
    return Monitor(args).serve()


if __name__ == '__main__':
    sys.exit(run())
