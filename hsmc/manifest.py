# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The HAL descriptions: the platform file and the project file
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
import platform as host
import re

C_IDENTIFIER = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')

# the fields of a component (the lapki-compiler Component subset)
LIST_FIELDS = ('importFiles', 'buildFiles', 'loopActions', 'libraries')
DICT_FIELDS = ('signals', 'methods')
FLAG_FIELDS = ('optional', 'inputEvents')
FUNCTION_FIELD = 'initializationFunction'
PARAMETERS_FIELD = 'parameters'
PARAMETER_FIELDS = ('macro', 'type', 'default', 'optional', 'name', 'description')
DRIVER_PARAMETER_FIELDS = ('type', 'default', 'optional', 'port', 'wiring', 'shared', 'capability',
                           'name', 'description')
# the conditions of a wiring row: the port on a board pin, on a supply, on the ground
WIRING_CONDITIONS = ('pin', 'power', 'ground')
WIRING_FIELDS = ('value',) + WIRING_CONDITIONS
DRIVER_FIELDS = LIST_FIELDS + (FUNCTION_FIELD, PARAMETERS_FIELD, 'config', 'state', 'input',
                               'events', 'methods', 'software', 'limit', 'limitGroup', 'settings',
                               'name', 'description')
METHOD_FIELDS = ('returns', 'parameters', 'call', 'description')
# the C functions a call names
CALLED = re.compile(r'([A-Za-z_][A-Za-z0-9_]*)\s*\(')
# the lapki-compiler fields this tool does not use
IGNORED_FIELDS = ('constructorParameters', 'variables', 'singletone', 'img', 'name',
                  'description', 'initializationParameters')
# a name of `names`: an identifier, a prefix* or a *suffix
NAME_PATTERN = re.compile(r'\A(?:\*?[A-Za-z_][A-Za-z0-9_]*|[A-Za-z_][A-Za-z0-9_]*\*)\Z')
PLATFORM_FIELDS = ('id', 'language', 'description', 'files', 'templates', 'build', 'upload',
                   'run', 'session', 'toolchains', 'arduino', 'drive', 'display', 'runEnd',
                   'runOn', 'components', 'drivers', 'instances', 'board', 'types',
                   'ignore', 'names')
TOOLCHAIN_FIELDS = ('id', 'requires', 'env', 'probe', 'install', 'templates', 'build', 'upload',
                    'run', 'session', 'runRequires', 'runInstall')
PROBE_FIELDS = ('argv', 'output', 'anyFile')
# the systems of an install hint: platform.system() to the key
SYSTEMS = {'Linux': 'linux', 'Windows': 'windows', 'Darwin': 'macos'}
ARDUINO_FIELDS = ('board', 'fqbn', 'usb')
DRIVE_FIELDS = ('label', 'marker', 'file', 'usb')
DISPLAY_FIELDS = ('glyphs', 'pictures', 'texts')
PROJECT_FIELDS = ('platform', 'components', 'drivers')
COMMAND_FIELDS = ('build', 'upload', 'run', 'session')
PLATFORM_FILE = 'platform.json'
USB_ID = re.compile(r'^[0-9a-f]{4}:[0-9a-f]{4}$')
# the value of a parameter: an integer literal takes the suffix of its type,
# a single token is written as it is, other text in parentheses
INTEGER = re.compile(r'^-?(0[xX][0-9a-fA-F]+|[0-9]+)$')
TOKEN = re.compile(r'^(-?[0-9][0-9A-Za-z_.]*|[A-Za-z_][A-Za-z0-9_]*'
                   r'|"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')$')
SUFFIXES = {'unsigned': 'U', 'unsigned int': 'U', 'long': 'L', 'long int': 'L',
            'unsigned long': 'UL', 'unsigned long int': 'UL', 'long unsigned': 'UL'}


class ManifestError(Exception):
    pass


def c_text(value, ctype=None):
    """A value as C text: an integer literal with the suffix of the type, a
    single literal, name or string as it is, other text in parentheses."""
    value = value.strip()
    if INTEGER.match(value):
        return value + SUFFIXES.get(ctype, '')
    if TOKEN.match(value):
        return value
    return '(' + value + ')'


def read_json(path):
    try:
        with open(path, encoding='utf-8') as source:
            data = json.load(source)
    except OSError as e:
        raise ManifestError("{}: {}".format(path, e.strerror)) from e
    except ValueError as e:
        raise ManifestError("{}: {}".format(path, e)) from e
    if not isinstance(data, dict):
        raise ManifestError("{}: not a JSON object".format(path))
    return data


def _strings(value, where):
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ManifestError("{}: a list of strings expected".format(where))
    return list(value)


def _names(value, where):
    """Identifiers, prefixes ending with '*' and suffixes starting with it."""
    names = _strings(value, where)
    for name in names:
        if not NAME_PATTERN.match(name):
            raise ManifestError("{}: '{}' is no identifier, prefix* or *suffix".format(where, name))
    return names


def _limit(data, where):
    """The most instances of a program, None for any number."""
    limit = data.get('limit')
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int) or limit < 1):
        raise ManifestError("{}, limit: a positive number expected".format(where))
    return limit


def _signal_pins(signals, where):
    """The pins of the signals that have one, as the values of a parameter."""
    pins = {name: data['pin'] for name, data in signals.items()
            if isinstance(data, dict) and 'pin' in data}
    for name, pin in pins.items():
        if isinstance(pin, bool) or not isinstance(pin, int):
            raise ManifestError("{}, {}, pin: a number expected".format(where, name))
    return {name: str(pin) for name, pin in pins.items()}


def _hint(data, key, where, system=None):
    """An install hint: one text, or a text by system; the one of this system."""
    value = data.get(key, '')
    if isinstance(value, str):
        return value
    if not isinstance(value, dict) or not all(
            k in SYSTEMS.values() and isinstance(v, str) for k, v in value.items()):
        raise ManifestError("{}, {}: a text or a text by system ({}) expected".format(
            where, key, ', '.join(SYSTEMS.values())))
    return value.get(SYSTEMS.get(system or host.system(), 'linux'), '')


def _flag(data, key, where):
    value = data.get(key, False)
    if not isinstance(value, bool):
        raise ManifestError("{}, {}: true or false expected".format(where, key))
    return value


def _value_text(value, where):
    """A number or C text of the description as C text."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ManifestError("{}: a number or C text expected".format(where))
    return value if isinstance(value, str) else str(value)


def _parameter_type(ctype, where):
    """The C type and the list of the values of a parameter, None when absent."""
    if isinstance(ctype, list):
        return None, [_value_text(v, where) for v in ctype]
    if ctype is None:
        return None, None
    if not isinstance(ctype, str):
        raise ManifestError("{}: a C type or a list of values expected".format(where))
    return ' '.join(ctype.split()), None


def _ports(port, where):
    """The ports the pin of a parameter may be on, in the order of the choice."""
    if port is None:
        return []
    ports = port if isinstance(port, list) else [port]
    if not ports or not all(isinstance(p, str) and p for p in ports):
        raise ManifestError("{}: the name of a port or a list of them expected".format(where))
    return list(ports)


class Parameter:
    """A compile-time parameter of a component (a macro of cyb_config.h) or of
    an instance of a driver (a field of its configuration)."""

    def __init__(self, name, data, where, warnings, driver=False):
        self.name = name
        if not isinstance(data, dict):
            raise ManifestError("{}: an object expected".format(where))
        _unknown(data, DRIVER_PARAMETER_FIELDS if driver else PARAMETER_FIELDS, where, warnings)
        self.macro = data.get('macro')
        if driver:
            if not C_IDENTIFIER.match(name):
                raise ManifestError("{}: the name is not a C identifier".format(where))
            # the ports of the element whose board pin gives the value; several instances
            # may share a value of a shared one (a bus)
            self.ports = _ports(data.get('port'), where + ', port')
            self.shared = _flag(data, 'shared', where)
            # a pin of the board itself: the driver is a port
            self.capability = data.get('capability')
            if self.capability is not None and not isinstance(self.capability, str):
                raise ManifestError("{}, capability: a name expected".format(where))
        elif not isinstance(self.macro, str) or not C_IDENTIFIER.match(self.macro):
            raise ManifestError("{}: the macro is not a C identifier".format(where))
        self.type, self.choices = _parameter_type(data.get('type'), where + ', type')
        self.default = None
        if 'default' in data:
            self.default = _value_text(data['default'], where + ', default')
            if self.choices is not None and self.default not in self.choices:
                raise ManifestError("{}: the default {} is not one of the values".format(
                    where, self.default))
        # read by CyberiadaPro only, checked here: the author of a HAL runs this tool
        self.wiring = self._wiring(data.get('wiring', []), where + ', wiring', warnings)
        self.optional = _flag(data, 'optional', where)
        self.description = data.get('description', '')

    def _wiring(self, rows, where, warnings):
        """The values the wiring of a part gives: (value, {condition: port}) by rows."""
        if not isinstance(rows, list):
            raise ManifestError("{}: a list of rows expected".format(where))
        result = []
        for number, row in enumerate(rows, 1):
            here = "{}, row {}".format(where, number)
            if not isinstance(row, dict):
                raise ManifestError("{}: an object expected".format(here))
            _unknown(row, WIRING_FIELDS, here, warnings)
            if 'value' not in row:
                raise ManifestError("{}: no value".format(here))
            value = _value_text(row['value'], here + ', value')
            if self.choices is not None and value not in self.choices:
                raise ManifestError("{}: the value {} is not one of the values".format(here, value))
            conditions = {key: row[key] for key in WIRING_CONDITIONS if key in row}
            if not conditions:
                raise ManifestError("{}: no condition ({})".format(
                    here, ', '.join(WIRING_CONDITIONS)))
            for key, port in conditions.items():
                if not isinstance(port, str) or not port:
                    raise ManifestError("{}, {}: the name of a port expected".format(here, key))
            result.append((value, conditions))
        return result

    def c_text(self, value):
        """The value as the text of the macro."""
        return c_text(value, self.type)


def _parameters(data, where, warnings, driver=False):
    """The parameters of a component or a driver by their names."""
    parameters = data.get(PARAMETERS_FIELD, {})
    if not isinstance(parameters, dict):
        raise ManifestError("{}, {}: an object expected".format(where, PARAMETERS_FIELD))
    return {name: Parameter(name, value, "{}, parameter '{}'".format(where, name), warnings,
                            driver)
            for name, value in parameters.items()}


def _module_methods(methods, where, warnings):
    """The methods of the object of a module (with a call) and the C functions the diagram
    may call: those of the calls, the other methods by their names."""
    objects = [Method(n, m, "{}, method '{}'".format(where, n), warnings)
               for n, m in methods.items() if isinstance(m, dict) and 'call' in m]
    functions = {n for n, m in methods.items() if not (isinstance(m, dict) and 'call' in m)}
    for method in objects:
        functions.update(CALLED.findall(method.call))
    return objects, functions


class Component:
    """A module of the HAL: its files, its calls, its events, its parameters."""

    def __init__(self, name, data, base, where, warnings):
        self.name = name
        self.base = base
        self.where = where
        if not isinstance(data, dict):
            raise ManifestError("{}: an object expected".format(where))
        for key in data:
            if key not in (LIST_FIELDS + DICT_FIELDS + FLAG_FIELDS + IGNORED_FIELDS +
                           (FUNCTION_FIELD, PARAMETERS_FIELD)):
                warnings.append("{}: unknown field '{}'".format(where, key))
        values = {}
        for key in LIST_FIELDS:
            values[key] = _strings(data.get(key, []), "{}, {}".format(where, key))
        for key in DICT_FIELDS:
            value = data.get(key, {})
            if not isinstance(value, dict):
                raise ManifestError("{}, {}: an object expected".format(where, key))
            values[key] = value
        self.imports = values['importFiles']
        self.files = [os.path.normpath(os.path.join(base, f)) for f in values['buildFiles']]
        self.loop = values['loopActions']
        self.libraries = values['libraries']
        self.signals = list(values['signals'])
        # the events of one pin: raised while the pin is no port
        self.signal_pins = _signal_pins(values['signals'], where)
        self.methods, self.functions = _module_methods(values['methods'], where, warnings)
        self.init = data.get(FUNCTION_FIELD)
        # in a program only when it is used
        self.optional = _flag(data, 'optional', where)
        # reads lines and dispatches the events by their names (events/ of a declaration)
        self.input_events = _flag(data, 'inputEvents', where)
        functions = self.loop + ([self.init] if self.init is not None else [])
        for function in functions:
            if not isinstance(function, str) or not C_IDENTIFIER.match(function):
                raise ManifestError("{}: '{}' is not a C function name".format(where, function))
        for signal in self.signals:
            if not C_IDENTIFIER.match(signal):
                raise ManifestError("{}: the signal '{}' is not a C identifier".format(
                    where, signal))
        for path in self.files:
            if not os.path.isfile(path):
                raise ManifestError("{}: no file {}".format(where, path))
        self.parameters = _parameters(data, where, warnings)


class Method:
    """A method of the object of an instance or a module: its C prototype and its
    call."""

    def __init__(self, name, data, where, warnings):
        self.name = name
        if not C_IDENTIFIER.match(name):
            raise ManifestError("{}: the name is not a C identifier".format(where))
        if not isinstance(data, dict):
            raise ManifestError("{}: an object expected".format(where))
        _unknown(data, METHOD_FIELDS, where, warnings)
        self.returns = data.get('returns', 'void')
        self.call = data.get('call')
        if not isinstance(self.returns, str) or not isinstance(self.call, str) or not self.call:
            raise ManifestError("{}: returns and call are C text".format(where))
        parameters = data.get('parameters', [])
        if not isinstance(parameters, list) or not all(
                isinstance(p, dict) and isinstance(p.get('name'), str) and
                C_IDENTIFIER.match(p['name']) and isinstance(p.get('type'), str)
                for p in parameters):
            raise ManifestError("{}, parameters: a list of a name and a C type each "
                                "expected".format(where))
        self.parameters = [(p['name'], p['type']) for p in parameters]
        self.description = data.get('description', '')


class Driver:
    """A part type: the code of its instances, their parameters, events and
    methods."""

    def __init__(self, name, data, base, where, warnings):
        self.name = name
        self.base = base
        self.where = where
        if not isinstance(data, dict):
            raise ManifestError("{}: an object expected".format(where))
        _unknown(data, DRIVER_FIELDS, where, warnings)
        # the C name of the tables: lcd1602-i2c gives cyb_lcd1602_i2c_config
        self.c_name = name.replace('-', '_')
        if not C_IDENTIFIER.match(self.c_name):
            raise ManifestError("{}: the type is not a C identifier with '-'".format(where))
        lists = {key: _strings(data.get(key, []), "{}, {}".format(where, key))
                 for key in LIST_FIELDS}
        self.imports = lists['importFiles']
        self.files = [os.path.normpath(os.path.join(base, f)) for f in lists['buildFiles']]
        self.loop = lists['loopActions']
        self.libraries = lists['libraries']
        self.init = data.get(FUNCTION_FIELD)
        self.config = data.get('config')
        self.state = data.get('state')
        self.input = data.get('input')
        # no element of an architecture (a timer): for the editors
        self.software = _flag(data, 'software', where)
        # the most instances of a program, the parameters of the modules common to all of them
        self.limit = _limit(data, where)
        # the drivers of one group count together against their limits
        self.limit_group = data.get('limitGroup', name)
        if not isinstance(self.limit_group, str) or not self.limit_group:
            raise ManifestError("{}, limitGroup: a name expected".format(where))
        self.settings = _strings(data.get('settings', []), where + ', settings')
        for function in self.loop + [f for f in (self.init, self.config, self.state, self.input)
                                     if f is not None]:
            if not isinstance(function, str) or not C_IDENTIFIER.match(function):
                raise ManifestError("{}: '{}' is not a C name".format(where, function))
        events = data.get('events', {})
        if not isinstance(events, dict):
            raise ManifestError("{}, events: an object expected".format(where))
        for event in events:
            if not C_IDENTIFIER.match(event):
                raise ManifestError("{}: the event '{}' is not a C identifier".format(
                    where, event))
        self.events = list(events)
        methods = data.get('methods', {})
        if not isinstance(methods, dict):
            raise ManifestError("{}, methods: an object expected".format(where))
        self.methods = [Method(n, m, "{}, method '{}'".format(where, n), warnings)
                        for n, m in methods.items()]
        for path in self.files:
            if not os.path.isfile(path):
                raise ManifestError("{}: no file {}".format(where, path))
        self.parameters = _parameters(data, where, warnings, driver=True)
        clash = set(self.parameters) & set(self.events)
        if clash:
            raise ManifestError("{}: '{}' is a parameter and an event".format(where, clash.pop()))


def _drivers(data, base, where, warnings):
    drivers = data.get('drivers', {})
    if not isinstance(drivers, dict):
        raise ManifestError("{}: drivers: an object expected".format(where))
    return [Driver(name, value, base, "{}, driver '{}'".format(where, name), warnings)
            for name, value in drivers.items()]


def _check_settings(drivers, components, where):
    """The settings of the drivers name parameters of the modules."""
    known = {c.name + '.' + p for c in components for p in c.parameters}
    for driver in drivers:
        for setting in driver.settings:
            if setting not in known:
                raise ManifestError("{}, driver '{}': the setting '{}' is no parameter of a "
                                    "module".format(where, driver.name, setting))


def _instances(data, drivers, where):
    """The built-in instances of a board: id -> (type, the values the
    platform gives)."""
    instances = data.get('instances', {})
    if not isinstance(instances, dict):
        raise ManifestError("{}: instances: an object expected".format(where))
    known = {d.name: d for d in drivers}
    result = {}
    for ident, value in instances.items():
        here = "{}, instance '{}'".format(where, ident)
        if not C_IDENTIFIER.match(ident) or not isinstance(value, dict):
            raise ManifestError("{}: a C identifier and an object expected".format(here))
        values = dict(value)
        driver = known.get(values.pop('type', None))
        if driver is None:
            raise ManifestError("{}: the type is not a driver of the platform".format(here))
        for name, text in values.items():
            if name not in driver.parameters:
                raise ManifestError("{}: the driver has no parameter '{}'".format(here, name))
            values[name] = _value_text(text, "{}, {}".format(here, name))
        result[ident] = (driver.name, values)
    return result


def _templates(data, directory, where):
    templates = data.get('templates', {})
    if not isinstance(templates, dict) or not all(isinstance(v, str) for v in templates.values()):
        raise ManifestError("{}, templates: an object of names expected".format(where))
    return [(os.path.join(directory, source), target) for source, target in templates.items()]


def _commands(data, where):
    commands = {}
    for key in COMMAND_FIELDS:
        value = data.get(key)
        commands[key] = None if value is None else _strings(value, where + ', ' + key)
    return commands


def _unknown(data, fields, where, warnings):
    for key in data:
        if key not in fields:
            warnings.append("{}: unknown field '{}'".format(where, key))


class Toolchain:
    """A way to build and upload the programs of a platform: the programs it
    needs, the probe telling it is installed, its commands and build files."""

    def __init__(self, data, directory, where, warnings):
        if not isinstance(data, dict):
            raise ManifestError("{}: an object expected".format(where))
        _unknown(data, TOOLCHAIN_FIELDS, where, warnings)
        self.id = data.get('id')
        if not isinstance(self.id, str) or not self.id:
            raise ManifestError("{}: no id".format(where))
        where = "{} '{}'".format(where, self.id)
        self.requires = _strings(data.get('requires', []), where + ', requires')
        self.env = data.get('env', {})
        if not isinstance(self.env, dict) or not all(isinstance(v, str)
                                                     for v in self.env.values()):
            raise ManifestError("{}, env: an object of strings expected".format(where))
        self.probe = data.get('probe', {})
        if not isinstance(self.probe, dict):
            raise ManifestError("{}, probe: an object expected".format(where))
        _unknown(self.probe, PROBE_FIELDS, where + ', probe', warnings)
        for key in ('argv', 'anyFile'):
            if key in self.probe:
                _strings(self.probe[key], "{}, probe, {}".format(where, key))
        self.install = _hint(data, 'install', where)
        # the programs of a run beyond the build, the hint when one is missing
        self.run_requires = _strings(data.get('runRequires', []), where + ', runRequires')
        self.run_install = _hint(data, 'runInstall', where)
        self.templates = _templates(data, directory, where)
        self.commands = _commands(data, where)

    @classmethod
    def implicit(cls, commands):
        """The one toolchain of a platform with its commands at the top."""
        build = commands.get('build') or ['']
        toolchain = cls({'id': os.path.basename(build[0]) or 'none'}, '', '', [])
        toolchain.commands = commands
        return toolchain


def _usb(data, where):
    usb = [v.lower() for v in _strings(data.get('usb', []), where + ', usb')]
    for ident in usb:
        if not USB_ID.match(ident):
            raise ManifestError("{}: '{}' is not a USB vid:pid".format(where, ident))
    return usb


def _arduino(data, where):
    if data is None:
        return None
    if not isinstance(data, dict) or not isinstance(data.get('fqbn'), str):
        raise ManifestError("{}: an object with fqbn expected".format(where))
    return {'board': data.get('board', data['fqbn']), 'fqbn': data['fqbn'],
            'usb': _usb(data, where)}


def _drive(data, where, warnings):
    """A board uploaded by a copy to its USB drive."""
    if data is None:
        return None
    if not isinstance(data, dict) or not all(isinstance(data.get(k), str)
                                             for k in ('label', 'file')):
        raise ManifestError("{}: an object with label and file expected".format(where))
    _unknown(data, DRIVE_FIELDS, where, warnings)
    marker = data.get('marker', '')
    if not isinstance(marker, str):
        raise ManifestError("{}, marker: a file name expected".format(where))
    return {'label': data['label'], 'marker': marker, 'file': data['file'],
            'usb': _usb(data, where)}


def _display(data, directory, where, warnings):
    """A LED matrix: the font file, the functions taking pictures and texts."""
    if data is None:
        return None
    if not isinstance(data, dict) or not isinstance(data.get('glyphs'), str):
        raise ManifestError("{}: an object with glyphs expected".format(where))
    _unknown(data, DISPLAY_FIELDS, where, warnings)
    glyphs = os.path.join(directory, data['glyphs'])
    if not os.path.isfile(glyphs):
        raise ManifestError("{}: no file {}".format(where, glyphs))
    return {'glyphs': glyphs,
            'pictures': _strings(data.get('pictures', []), where + ', pictures'),
            'texts': _strings(data.get('texts', []), where + ', texts')}


def _components(data, base, where, warnings):
    components = data.get('components', {})
    if not isinstance(components, dict):
        raise ManifestError("{}: components: an object expected".format(where))
    return [Component(name, value, base, "{}, component '{}'".format(where, name), warnings)
            for name, value in components.items()]


class Platform:
    """The platform: its templates, its files, its commands, its HAL."""

    def __init__(self, directory, warnings):
        path = os.path.join(directory, PLATFORM_FILE)
        data = read_json(path)
        _unknown(data, PLATFORM_FIELDS, path, warnings)
        self.directory = directory
        self.id = data.get('id')
        if not isinstance(self.id, str) or not self.id:
            raise ManifestError("{}: no id".format(path))
        self.language = data.get('language', 'C')
        self.description = data.get('description', '')
        # the text that ends the input file of a run (an emulator)
        self.run_end = data.get('runEnd')
        if self.run_end is not None and not isinstance(self.run_end, str):
            raise ManifestError("{}, runEnd: a string expected".format(path))
        # the platform whose program runs the diagrams when this one runs none
        self.run_on = data.get('runOn')
        if self.run_on is not None and not isinstance(self.run_on, str):
            raise ManifestError("{}, runOn: a platform expected".format(path))
        self.files = [os.path.join(directory, f)
                      for f in _strings(data.get('files', []), path + ', files')]
        self.templates = _templates(data, directory, path)
        commands = _commands(data, path)
        toolchains = data.get('toolchains')
        if toolchains is None:
            self.toolchains = [Toolchain.implicit(commands)]
        elif isinstance(toolchains, list) and toolchains:
            self.toolchains = [Toolchain(t, directory, path + ', toolchain', warnings)
                               for t in toolchains]
            for toolchain in self.toolchains:
                for key, value in commands.items():
                    if toolchain.commands[key] is None:
                        toolchain.commands[key] = value
        else:
            raise ManifestError("{}, toolchains: a list of toolchains expected".format(path))
        self.arduino = _arduino(data.get('arduino'), path + ', arduino')
        self.drive = _drive(data.get('drive'), path + ', drive', warnings)
        self.display = _display(data.get('display'), directory, path + ', display', warnings)
        for source in self.files + [source for source, _ in self.templates] + \
                [source for t in self.toolchains for source, _ in t.templates]:
            if not os.path.isfile(source):
                raise ManifestError("{}: no file {}".format(path, source))
        self.components = _components(data, directory, path, warnings)
        self.drivers = _drivers(data, directory, path, warnings)
        self.instances = _instances(data, self.drivers, path)
        _check_settings(self.drivers, self.components, path)
        # the board element of CyberiadaPro and the bits of the C types: for the editor
        for key in ('board', 'types'):
            if not isinstance(data.get(key, {}), dict):
                raise ManifestError("{}, {}: an object expected".format(path, key))
        # what the tools write beside a diagram: the .gitignore of a new project
        self.ignore = _strings(data.get('ignore', ['build/']), path + ', ignore')
        # the identifiers of the HAL the code may use: for the checks of CyberiadaPro
        self.names = _names(data.get('names', []), path + ', names')


def load_project(path, platform, warnings):
    """The components and the drivers of the project HAL file."""
    data = read_json(path)
    _unknown(data, PROJECT_FIELDS, path, warnings)
    if data.get('platform', platform) != platform:
        raise ManifestError("{}: the file of the platform '{}', not '{}'".format(
            path, data.get('platform'), platform))
    base = os.path.dirname(os.path.abspath(path))
    return _components(data, base, path, warnings), _drivers(data, base, path, warnings)
