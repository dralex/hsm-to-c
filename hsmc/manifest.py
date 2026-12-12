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
import re

C_IDENTIFIER = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')

# the fields of a component (the lapki-compiler Component subset)
LIST_FIELDS = ('importFiles', 'buildFiles', 'loopActions', 'libraries')
DICT_FIELDS = ('signals', 'methods')
FLAG_FIELDS = ('optional', 'inputEvents')
FUNCTION_FIELD = 'initializationFunction'
PARAMETERS_FIELD = 'parameters'
PARAMETER_FIELDS = ('macro', 'type', 'default', 'optional', 'name', 'description')
# the lapki-compiler fields this tool does not use
IGNORED_FIELDS = ('constructorParameters', 'variables', 'singletone', 'img', 'name',
                  'description', 'initializationParameters')
PLATFORM_FIELDS = ('id', 'language', 'description', 'files', 'templates', 'build', 'upload',
                   'run', 'session', 'toolchains', 'arduino', 'drive', 'display', 'inputEvents',
                   'runEnd', 'runOn', 'components')
TOOLCHAIN_FIELDS = ('id', 'requires', 'env', 'probe', 'install', 'templates', 'build', 'upload',
                    'run', 'session', 'runRequires', 'runInstall')
PROBE_FIELDS = ('argv', 'output', 'anyFile')
ARDUINO_FIELDS = ('board', 'fqbn', 'usb')
DRIVE_FIELDS = ('label', 'marker', 'file', 'usb')
DISPLAY_FIELDS = ('glyphs', 'pictures', 'texts')
PROJECT_FIELDS = ('platform', 'components')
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


class Parameter:
    """A compile-time parameter of a component: a macro of cyb_config.h."""

    def __init__(self, name, data, where, warnings):
        self.name = name
        if not isinstance(data, dict):
            raise ManifestError("{}: an object expected".format(where))
        _unknown(data, PARAMETER_FIELDS, where, warnings)
        self.macro = data.get('macro')
        if not isinstance(self.macro, str) or not C_IDENTIFIER.match(self.macro):
            raise ManifestError("{}: the macro is not a C identifier".format(where))
        self.type, self.choices = _parameter_type(data.get('type'), where + ', type')
        self.default = None
        if 'default' in data:
            self.default = _value_text(data['default'], where + ', default')
            if self.choices is not None and self.default not in self.choices:
                raise ManifestError("{}: the default {} is not one of the values".format(
                    where, self.default))
        self.optional = _flag(data, 'optional', where)
        self.description = data.get('description', '')

    def c_text(self, value):
        """The value as the text of the macro."""
        value = value.strip()
        if INTEGER.match(value):
            return value + SUFFIXES.get(self.type, '')
        if TOKEN.match(value):
            return value
        return '(' + value + ')'


def _parameters(data, where, warnings):
    """The parameters of a component by their names."""
    parameters = data.get(PARAMETERS_FIELD, {})
    if not isinstance(parameters, dict):
        raise ManifestError("{}, {}: an object expected".format(where, PARAMETERS_FIELD))
    return {name: Parameter(name, value, "{}, parameter '{}'".format(where, name), warnings)
            for name, value in parameters.items()}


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
        self.methods = values['methods']
        self.init = data.get(FUNCTION_FIELD)
        # in a program only when it is used
        self.optional = _flag(data, 'optional', where)
        # delivers any event of the diagram by its name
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
        self.install = data.get('install', '')
        # the programs of a run beyond the build, the hint when one is missing
        self.run_requires = _strings(data.get('runRequires', []), where + ', runRequires')
        self.run_install = data.get('runInstall', '')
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
        # the platform delivers any event of the diagram (a console)
        self.input_events = bool(data.get('inputEvents', False))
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


def load_project(path, platform, warnings):
    """The components of the project HAL file."""
    data = read_json(path)
    _unknown(data, PROJECT_FIELDS, path, warnings)
    if data.get('platform', platform) != platform:
        raise ManifestError("{}: the file of the platform '{}', not '{}'".format(
            path, data.get('platform'), platform))
    return _components(data, os.path.dirname(os.path.abspath(path)), path, warnings)
