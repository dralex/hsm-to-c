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
FUNCTION_FIELD = 'initializationFunction'
# the lapki-compiler fields this tool does not use
IGNORED_FIELDS = ('constructorParameters', 'variables', 'singletone', 'img', 'name',
                  'description', 'initializationParameters')
PLATFORM_FIELDS = ('id', 'language', 'description', 'files', 'templates', 'build', 'upload',
                   'run', 'inputEvents', 'components')
PROJECT_FIELDS = ('platform', 'components')
COMMAND_FIELDS = ('build', 'upload', 'run')
PLATFORM_FILE = 'platform.json'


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


class Component:
    """A module of the HAL: its files, its calls, its events."""

    def __init__(self, name, data, base, where, warnings):
        self.name = name
        self.base = base
        self.where = where
        if not isinstance(data, dict):
            raise ManifestError("{}: an object expected".format(where))
        for key in data:
            if key not in LIST_FIELDS + DICT_FIELDS + IGNORED_FIELDS + (FUNCTION_FIELD,):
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
        for key in data:
            if key not in PLATFORM_FIELDS:
                warnings.append("{}: unknown field '{}'".format(path, key))
        self.directory = directory
        self.id = data.get('id')
        if not isinstance(self.id, str) or not self.id:
            raise ManifestError("{}: no id".format(path))
        self.language = data.get('language', 'C')
        self.description = data.get('description', '')
        # the platform delivers any event of the diagram (a console)
        self.input_events = bool(data.get('inputEvents', False))
        self.files = [os.path.join(directory, f)
                      for f in _strings(data.get('files', []), path + ', files')]
        templates = data.get('templates', {})
        if not isinstance(templates, dict):
            raise ManifestError("{}, templates: an object expected".format(path))
        self.templates = [(os.path.join(directory, source), target)
                          for source, target in templates.items()]
        for source in self.files + [source for source, _ in self.templates]:
            if not os.path.isfile(source):
                raise ManifestError("{}: no file {}".format(path, source))
        self.commands = {}
        for key in COMMAND_FIELDS:
            value = data.get(key)
            self.commands[key] = None if value is None else _strings(value, path + ', ' + key)
        self.components = _components(data, directory, path, warnings)


def load_project(path, platform, warnings):
    """The components of the project HAL file."""
    data = read_json(path)
    for key in data:
        if key not in PROJECT_FIELDS:
            warnings.append("{}: unknown field '{}'".format(path, key))
    if data.get('platform', platform) != platform:
        raise ManifestError("{}: the file of the platform '{}', not '{}'".format(
            path, data.get('platform'), platform))
    return _components(data, os.path.dirname(os.path.abspath(path)), path, warnings)
