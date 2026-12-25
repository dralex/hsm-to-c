# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The generator: the C machine of a diagram and its program for a platform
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

import difflib
import os
import re
import shutil
import string

import hsmd.reader
from hsmd import conventions
from hsmd.model import (ROOT, STATE, COMPOSITE, FINAL, CHOICE, SHALLOW, DEEP, ENTRY, EXIT, INITIAL,
                        TERMINATE, EVENT_ANY, EVENT_UNKNOWN, EXIT_FIRST)

from hsmc import VERSION
from hsmc import arduino
from hsmc import microbit
from hsmc import platform as places
from hsmc import revision
from hsmc.manifest import ManifestError, C_IDENTIFIER, load_project, c_text

LANGUAGE = 'C'
MAX_DEPTH = 8                   # CYB_MAX_DEPTH of the dispatcher: the path holds the top too
HEADER = 'sm.h'
MACHINE = 'sm.c'
TRACE_HEADER = 'cyb_trace.h'
CONFIG_HEADER = 'cyb_config.h'
PARTS_HEADER = 'cyb_parts.h'
PARTS_SOURCE = 'cyb_parts.c'
CONSTANTS = 'constants'         # the built-in open component of the program constants
ALIASES = 'aliases'             # the one of the program's own names of the events
OPEN_COMPONENTS = (CONSTANTS, ALIASES)
TITLE = 'name'                  # the record of an instance giving its title
EVENTS = 'events'               # the record of a module listing the events typed in
EVENT_LIST = re.compile(r'[\s,]+')
NEAREST_RATIO = 0.8             # the least likeness of the nearest event to a misspelt one
# the names of 0.14 that are gone: what replaces them
TIMER_PART = 'a timer part: CGML_COMPONENT timer, type/ timer; timer.'
GONE = {'TIMER_ELAPSED': TIMER_PART + 'ELAPSED', 'hal_timer_start': TIMER_PART + 'start(ms)',
        'hal_timer_stop': TIMER_PART + 'stop()', 'hal_timer_left': TIMER_PART + 'left()'}
# <module>.<method> of 0.15
GONE_METHODS = {'sensors.random': 'rng.range(min, max)'}
GONE_METHOD = re.compile(r'(?<![\w.])(' + '|'.join(map(re.escape, GONE_METHODS)) + r')\b')
GONE_PARAMETERS = {('timer', 'tickMs'): 'of clock'}
TOP = '&CybHsm_top'
ROOT_INITIAL = 'initial_machine'
TERMINATED = 'sm_terminated'
RESERVED_SIGNALS = ('SM_LAST',)
INDENT = ' ' * 4
HANDLER_KINDS = (STATE, COMPOSITE, FINAL)
SCRIPT_KINDS = ('.h', '.c', '.cpp')
SOURCE_KINDS = ('.c', '.cpp')
SKETCH_CHARS = re.compile(r'[^A-Za-z0-9_.-]')
IDENTIFIER = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')
SKETCH_LENGTH = 63
PLACEHOLDER_LINE = re.compile(r'^(\s*)\$\{(\w+)\}\s*$')
SECTION_TITLES = {conventions.SECTION_INIT: 'Global Initialization',
                  conventions.SECTION_SCRIPTS: 'Init Scripts',
                  conventions.SECTION_LOOP: 'Loop'}


class GeneratorError(Exception):
    """A refused diagram; element: the identifier of its element, if known."""

    def __init__(self, message, element=None):
        super().__init__(message)
        self.element = element


class Remark(str):
    """A warning; element: the identifier of the diagram element it is about."""

    def __new__(cls, text, element=None):
        remark = super().__new__(cls, text)
        remark.element = element
        return remark


def vertex_text(vertex):
    """A vertex for the user: a state by its name, a pseudostate by its parent."""
    if vertex.is_state() or vertex.name:
        return "'{}'".format(vertex.name or vertex.id)
    parent = vertex.parent
    if parent is None or parent.kind == ROOT:
        return vertex.kind
    return "{} in '{}'".format(vertex.kind, parent.name or parent.id)


def transition_text(reaction, source=True):
    """A transition for the user: [the source,] the event as drawn, the guard, the target."""
    parts = [vertex_text(reaction.source)] if source else []
    parts += [getattr(reaction, 'alias', reaction.trigger)] if reaction.trigger else []
    parts += ['[{}]'.format(reaction.guard)] if reaction.guard else []
    parts.append('(internal)' if reaction.target is None else '-> ' + vertex_text(reaction.target))
    return ' '.join(parts)


def sketch_name(text):
    """A program name: a sketch name of arduino-cli and the Arduino IDE."""
    name = SKETCH_CHARS.sub('_', conventions.latin(text)) or 'program'
    if not name[0].isalnum() and name[0] != '_':
        name = '_' + name
    return name[:SKETCH_LENGTH]


def _write_text(path, text):
    with open(path, 'w', encoding='utf-8') as out:
        out.write(text)
    return path


def c_string(text):
    return '"' + text.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'


def comment(text):
    return '/* ' + text.replace('*/', '* /') + ' */'


def open_document(diagram):
    """The CyberiadaML document, for what hsmd does not keep."""
    backend = hsmd.reader.CyberiadaML
    document = backend.LocalDocument()
    try:
        document.open(diagram, backend.formatDetect, backend.geometryFormatNone)
    except Exception as e:  # pylint: disable=broad-except
        raise GeneratorError(str(e)) from e
    return document


def meta_of(document):
    """platform and platformLanguage of CGML_META, empty when absent."""
    meta = document.get_meta()
    return meta.get_string('platform').strip(), meta.get_string('platformLanguage').strip()


def read_meta(diagram):
    """platform and platformLanguage of the diagram."""
    return meta_of(open_document(diagram))


def component_elements(document):
    """The elements of the component comments, which hsmd does not keep:
    (machine, component) -> element."""
    backend = hsmd.reader.CyberiadaML
    prefix = hsmd.reader.COMPONENT_PREFIX
    found = {}

    def walk(machine, elements):
        for element in elements:
            etype = element.get_type()
            if etype == backend.elementFormalComment and element.get_name().startswith(prefix):
                found[(machine, element.get_name()[len(prefix):].strip())] = element.get_id()
            elif etype in (backend.elementSimpleState, backend.elementCompositeState):
                walk(machine, element.get_children())

    for machine in document.get_state_machines():
        walk(machine.get_id(), machine.get_children())
    return found


def fill(text, values):
    """A template filled: a placeholder alone on its line gives its lines
    indented as the placeholder, or nothing when it is empty."""
    lines = []
    for line in text.split('\n'):
        match = PLACEHOLDER_LINE.match(line)
        if match and match.group(2) in values:
            value = values[match.group(2)]
            lines += [match.group(1) + v.replace('$', '$$') for v in value.split('\n') if value]
        else:
            lines.append(line)
    try:
        return string.Template('\n'.join(lines)).substitute(values)
    except (KeyError, ValueError) as e:
        raise GeneratorError("a template: the unknown placeholder {}".format(e)) from e


def c_signal(signal):
    """The C name of a signal: ok.CLICK gives ok_CLICK."""
    return signal.replace('.', '_')


class Instance:
    """A part of the program: a declared or a used built-in instance of a
    driver, the values of its parameters."""

    def __init__(self, ident, driver, values, title='', element=None):
        self.id = ident
        self.driver = driver
        self.values = values
        self.title = title
        self.element = element

    def value(self, name):
        """The value of a parameter: of the diagram, of the platform or the default."""
        return self.values.get(name, self.driver.parameters[name].default)


class Writer:
    """The lines of a generated file; a block of the diagram goes with the
    #line directives naming its element."""

    def __init__(self, name):
        self.name = name
        self.lines = []

    def add(self, *lines):
        self.lines.extend(lines)

    def code(self, text, label, indent):
        self.lines.append('#line 1 ' + c_string(label))
        for line in text.split('\n'):
            self.lines.append(indent + line if line.strip() else '')
        self.lines.append('#line {} {}'.format(len(self.lines) + 2, c_string(self.name)))

    def text(self):
        return '\n'.join(self.lines) + '\n'


class Generator:
    """The program of one machine of a diagram for a platform."""

    def __init__(self, diagram, main=None, platform=None, project=None):
        self.diagram = diagram
        self.label = os.path.basename(diagram)
        self.warnings = []
        try:
            machines = hsmd.reader.load(diagram)
        except hsmd.reader.DocumentError as e:
            raise GeneratorError(str(e)) from e
        self.machine = self.__select(machines, main)
        document = open_document(diagram)
        meta_platform, language = meta_of(document)
        self.elements = component_elements(document)
        ident = platform or meta_platform
        if not ident:
            raise GeneratorError("{}: no platform: set platform/ in CGML_META or use "
                                 "--platform".format(diagram))
        if language and language != LANGUAGE:
            raise GeneratorError("{}: the platform language is {}, not {}".format(
                diagram, language, LANGUAGE))
        try:
            self.platform = places.load_platform(ident, self.warnings)
            self.project = places.project_dir(diagram, project)
            self.own, own_drivers = self.__project(self.platform, self.warnings)
            components = self.platform.components + self.own
            self.target, targets, own_names, builtins = self.__target(meta_platform, components)
            self.dispatcher = places.dispatcher_dir()
        except ManifestError as e:
            raise GeneratorError(str(e)) from e
        # a project driver of a platform type replaces it
        self.drivers = {d.name: d for d in self.platform.drivers + own_drivers}
        self.sections = conventions.sections(machines)
        modules, self.instances, self.constants = self.__declared(targets, components, builtins)
        self.__resolve_aliases()
        # a name of both HALs declares the project component
        declared = {name: (declaration, name in own_names)
                    for name, declaration in modules.items()}
        self.names, self.triggers = self.__names_used()
        self.instances += self.__builtins_used(builtins)
        self.__check_instances()
        self.parts = []
        for instance in self.instances:
            if instance.driver not in self.parts:
                self.parts.append(instance.driver)
        self.components = self.__used(components, declared)
        # component -> parameter -> the value of the program (the monitor reads baud)
        self.settings = {}
        self.config = self.__config(declared)
        if conventions.SECTION_ARGUMENTS in self.sections:
            self.warnings.append("the Arguments comment is ignored by this generator")
        self.__check()
        self.reachable = self.__reachable()
        self.signals = self.__signals()
        self.__check_display()
        self.handlers = self.__names()
        self.terminates = any(r.target is not None and r.target.kind == TERMINATE
                              for v in self.__vertices() for r in v.reactions)
        self.sketch = None
        self.missing_libraries = []

    # ------------------------------------------------------------------------
    # the model

    def __select(self, machines, main):
        chosen = machines[0]
        if main is not None:
            for machine in machines:
                if main in (machine.id, machine.name):
                    chosen = machine
                    break
            else:
                raise GeneratorError("{}: no state machine '{}'".format(self.diagram, main))
        others = ["'{}'".format(m.name or m.id) for m in machines if m is not chosen]
        if others:
            self.warnings.append("one machine a program: {} ignored".format(', '.join(others)))
        return chosen

    def __project(self, platform, warnings):
        """The components and the drivers of the project HAL of a platform."""
        path = places.hal_file(self.project, platform.id)
        return load_project(path, platform.id, warnings) if os.path.isfile(path) else ([], [])

    def __target(self, meta, components):
        """The platform the diagram sets the components of, its own on its runOn
        one too: its id, its components, the names of its project components,
        its built-in instances."""
        own = self.__own_platform(meta, self.platform.id)
        if own is None:
            return (self.platform.id, components, {c.name for c in self.own},
                    self.platform.instances)
        project, _ = self.__project(own, [])
        return own.id, own.components + project, {c.name for c in project}, own.instances

    def __declaration(self, component, declared):
        """The declaration of a component of the program: of its name and of
        its HAL, the project or the platform; else None."""
        declaration, project = declared.get(component.name, (None, False))
        return declaration if project == any(component is c for c in self.own) else None

    @staticmethod
    def __own_platform(meta, ident):
        """The platform of the diagram when the program is built for its runOn
        platform: it owns the parameters; else None."""
        if not meta or meta == ident:
            return None
        try:
            own = places.load_platform(meta, [])
        except ManifestError:
            return None
        return own if own.run_on == ident else None

    def __declared(self, targets, components, builtins):
        """The CGML_COMPONENT declarations of the machine, checked against the
        components and the drivers of the target: the modules (type ->
        declaration), the instances, the constants ((name, value) pairs)."""
        known = {c.name: c for c in targets}  # the project component of a name comes last
        # an instance is named as no module: the C objects of both
        taken = set(known) | {c.name for c in components if c.methods}
        modules, instances, constants = {}, [], []
        self.constants_element = None
        # the modules reading the events typed in, the events their declarations list
        self.readers = [c.name for c in known.values() if c.input_events]
        self.typed = []
        self.listed = {}        # an event typed in -> the component listing it
        self.aliases = {}       # alias -> event, in the order of the diagram
        self.aliases_element = aliases = None
        for declaration in self.machine.components:
            element = self.elements.get((declaration.machine, declaration.id))
            where = "{}: the component '{}'".format(self.machine.where(), declaration.id)
            if declaration.priority is not None or declaration.shared is not None:
                self.warnings.append(Remark("{}: priority and shared are ignored by this "
                                            "generator".format(where), element))
            component = known.get(declaration.type)
            if component is None and declaration.type in self.drivers:
                if declaration.id in taken:
                    raise GeneratorError("{}: '{}' is the name of a module of {}".format(
                        where, declaration.id, self.target), element)
                instances.append(self.__instance(declaration, builtins, element, where))
                continue
            if component is None and declaration.type not in OPEN_COMPONENTS:
                raise GeneratorError("{}: '{}' is neither a component nor a driver of {}".format(
                    where, declaration.type, self.target), element)
            if declaration.id != declaration.type:
                raise GeneratorError("{} has the type '{}': the identifier is the type".format(
                    where, declaration.type), element)
            if component is None and declaration.type == ALIASES:
                aliases = (declaration, element, where)
                continue
            if component is None:
                self.constants_element = element
                constants += self.__constants(declaration, element, where)
                continue
            self.__module_values(component, declaration, element, where)
            modules[declaration.type] = declaration
        if aliases is not None:     # after the events/ of the modules
            self.__aliases(known.values(), *aliases)
        return modules, instances, constants

    def __module_values(self, component, declaration, element, where):
        """The values of a declared module checked, its events/ taken."""
        for name, value in declaration.parameters.items():
            if name == EVENTS:
                self.__typed_events(component, value, element, where)
                continue
            parameter = component.parameters.get(name)
            if parameter is None:
                raise GeneratorError("{} has no parameter '{}' on {}".format(
                    where, name, self.target), element)
            value = value.strip()
            if not value or '\n' in value:
                raise GeneratorError("{}: {} takes one line".format(where, name), element)
            if parameter.choices is not None and value not in parameter.choices:
                raise GeneratorError("{}: {} is '{}', not one of {}".format(
                    where, name, value, ', '.join(parameter.choices)), element)

    def __typed_events(self, component, listed, element, where):
        """The events/ of a module reading the input: (name, where, element)."""
        if not component.input_events:
            raise GeneratorError("{} reads no events{}".format(
                where, ': events/ of ' + ', '.join(self.readers) if self.readers else ''), element)
        for name in EVENT_LIST.split(listed.strip()):
            if not C_IDENTIFIER.match(name):
                raise GeneratorError("{}: the event '{}' is not a C identifier".format(
                    where, name), element)
            if name in self.listed:
                raise GeneratorError("{}: the event '{}' is listed twice".format(where, name),
                                     element)
            self.listed[name] = component.name
            self.typed.append((name, where, element))

    @staticmethod
    def __one_line(where, name, value, element):
        value = value.strip()
        if not value or '\n' in value:
            raise GeneratorError("{}: {} takes one line".format(where, name), element)
        return value

    def __constants(self, declaration, element, where):
        """The program constants of the open component: (name, value) pairs."""
        result = []
        for name, value in declaration.parameters.items():
            if not C_IDENTIFIER.match(name):
                raise GeneratorError("{}: '{}' is not a C identifier".format(where, name), element)
            result.append((name, self.__one_line(where, name, value, element)))
        return result

    def __aliases(self, components, declaration, element, where):
        """The program's own names of the events: each of one event, none of its own."""
        owners = {s: c.name for c in components for s in c.signals}
        for name, value in declaration.parameters.items():
            names = EVENT_LIST.split(value.strip())
            problem = None
            if not C_IDENTIFIER.match(name):
                problem = "'{}' is not a C identifier".format(name)
            elif name in (EVENT_ANY, EVENT_UNKNOWN) + RESERVED_SIGNALS:
                problem = "the event name '{}' is reserved".format(name)
            elif name in owners:
                problem = "'{}' is an event of {}".format(name, owners[name])
            elif name in self.listed:
                problem = "'{}' is listed in events/ of '{}'".format(name, self.listed[name])
            elif len(names) != 1 or not names[0]:
                problem = "{} takes one event".format(name)
            elif names[0] in declaration.parameters:
                problem = "{} is the alias of an alias, '{}'".format(name, names[0])
            if problem is not None:
                raise GeneratorError('{}: {}'.format(where, problem), element)
            self.aliases[name] = names[0]
        self.aliases_element = element

    def __resolve_aliases(self):
        """The triggers with the events of their aliases: one event, one signal."""
        used = set()
        for vertex in self.machine.vertices.values():
            for reaction in vertex.reactions:
                if reaction.trigger in self.aliases:
                    reaction.alias = reaction.trigger
                    reaction.trigger = self.aliases[reaction.alias]
                    used.add(reaction.alias)
        self.warnings += [Remark("{}: no transition uses the alias '{}'".format(
            self.machine.where(), name), self.aliases_element)
                          for name in self.aliases if name not in used]

    @staticmethod
    def __of_alias(reaction):
        """The start of a message about the event of a reaction: its alias."""
        alias = getattr(reaction, 'alias', None)
        return 'the alias {} of {}: '.format(alias, reaction.trigger) if alias else ''

    def __instance(self, declaration, builtins, element, where):
        """A declared instance of a driver, its values checked."""
        driver = self.drivers[declaration.type]
        ident = declaration.id
        if not C_IDENTIFIER.match(ident):
            raise GeneratorError("{}: '{}' is not a C identifier".format(where, ident), element)
        values = dict(declaration.parameters)
        title = values.pop(TITLE, '').strip()
        given = {}
        if ident in builtins:
            builtin, given = builtins[ident]
            if builtin != driver.name:
                raise GeneratorError("{}: '{}' is the built-in {} of {}".format(
                    where, ident, builtin, self.target), element)
        for name, value in values.items():
            parameter = driver.parameters.get(name)
            if parameter is None and (driver.name, name) in GONE_PARAMETERS:
                raise GeneratorError("{}: {} is gone: {}".format(
                    where, name, GONE_PARAMETERS[(driver.name, name)]), element)
            if parameter is None:
                raise GeneratorError("{} has no parameter '{}' on {}".format(
                    where, name, self.target), element)
            if name in given:
                raise GeneratorError("{}: {} is given by the platform".format(where, name),
                                     element)
            value = self.__one_line(where, name, value, element)
            if parameter.choices is not None and value not in parameter.choices:
                raise GeneratorError("{}: {} is '{}', not one of {}".format(
                    where, name, value, ', '.join(parameter.choices)), element)
            values[name] = value
        values.update(given)
        return Instance(ident, driver, values, title, element)

    def __names_used(self):
        """The identifiers of the code of the diagram and its triggers."""
        texts = []
        triggers = set()
        for vertex in self.machine.vertices.values():
            texts += [block.text for block in vertex.entry + vertex.exit]
            for reaction in vertex.reactions:
                texts += [reaction.guard or '', reaction.behavior or '']
                if reaction.trigger:
                    triggers.add(reaction.trigger)
        for key in (conventions.SECTION_INIT, conventions.SECTION_LOOP):
            texts += self.sections.get(key, [])
        return set(IDENTIFIER.findall('\n'.join(texts))), triggers

    def __builtins_used(self, builtins):
        """The built-in instances the diagram uses and does not declare: its id in
        the code, its event a trigger."""
        declared = {i.id for i in self.instances}
        used = self.names | {t.split('.', 1)[0] for t in self.triggers if '.' in t}
        result = []
        for ident, (dtype, values) in builtins.items():
            if ident in declared or ident not in used:
                continue
            driver = self.drivers.get(dtype)
            if driver is None:
                raise GeneratorError("the built-in instance '{}' of {} has the type '{}', not a "
                                     "driver of {}".format(ident, self.target, dtype,
                                                           self.platform.id))
            result.append(Instance(ident, driver, dict(values)))
        return result

    def __check_instances(self):
        """The required parameters; one pin a device unless it is shared (a bus),
        one a port of the board, a pin of both a warning; the limit of a driver."""
        where = self.machine.where()
        ports = {}
        self.__check_limits(where)
        for instance in self.instances:
            for name, parameter in instance.driver.parameters.items():
                value = instance.value(name)
                if value is None:
                    if parameter.optional:
                        continue
                    raise GeneratorError("{}: the component '{}' needs the parameter '{}'".format(
                        where, instance.id, name), instance.element)
                if not parameter.ports and parameter.capability is None:
                    continue
                for (pin, capability), (other, shared) in ports.items():
                    if pin != value or (parameter.shared and shared):
                        continue
                    if (capability is None) != (parameter.capability is None):
                        self.warnings.append(Remark("{}: '{}' and '{}' use one {} {}".format(
                            where, other, instance.id, name, value), instance.element))
                        continue
                    raise GeneratorError("{}: the components '{}' and '{}' have the same {} "
                                         "{}".format(where, other, instance.id, name, value),
                                         instance.element)
                ports[(value, parameter.capability)] = (instance.id, parameter.shared)

    def __check_limits(self, where):
        """No more instances of a driver, or of its group, than its limit."""
        for driver in {i.driver.name: i.driver for i in self.instances}.values():
            named = [i for i in self.instances if i.driver.limit_group == driver.limit_group]
            if driver.limit is None or len(named) <= driver.limit:
                continue
            types = list(dict.fromkeys(i.driver.name for i in named))
            raise GeneratorError("{}: {} at most {} instances {}on {}: {}".format(
                where, ', '.join("'{}'".format(t) for t in types) +
                (' has' if len(types) == 1 else ' have'), driver.limit,
                '' if len(types) == 1 else 'together ', self.target,
                ', '.join(i.id for i in named)), named[driver.limit].element)

    def __config(self, declared):
        """The lines of cyb_config.h: every parameter of the components of the
        program, the value of the diagram or the default."""
        lines = []
        macros = {}
        for component in self.components:
            declaration = self.__declaration(component, declared)
            values = declaration.parameters if declaration is not None else {}
            settings = self.settings.setdefault(component.name, {})
            group = []
            for parameter in component.parameters.values():
                if parameter.macro in macros:
                    raise GeneratorError("{}: the macro {} is defined by {} too".format(
                        component.where, parameter.macro, macros[parameter.macro]))
                macros[parameter.macro] = component.where
                value = values.get(parameter.name, parameter.default)
                settings[parameter.name] = value
                if value is None:
                    if parameter.optional:
                        continue
                    element = None if declaration is None else self.elements.get(
                        (declaration.machine, declaration.id))
                    raise GeneratorError("{}: the component '{}' needs the parameter '{}'".format(
                        self.machine.where(), component.name, parameter.name), element)
                group.append(('#define {} {}'.format(parameter.macro, parameter.c_text(value)),
                              parameter.name))
            if group:
                title = component.name
                if declaration is not None:
                    title += ': CGML_COMPONENT ' + component.name
                width = max(len(line) for line, _ in group) + 2
                lines += [comment(title)] + [line.ljust(width) + comment(name)
                                             for line, name in group] + ['']
        if self.constants:
            for name, _ in self.constants:
                if name in macros:
                    raise GeneratorError("{}: the constant {} is a macro of {}".format(
                        self.machine.where(), name, macros[name]), self.constants_element)
                macros[name] = CONSTANTS
            lines += [comment(CONSTANTS + ': CGML_COMPONENT ' + CONSTANTS)]
            lines += ['#define {} {}'.format(name, c_text(value)) for name, value in self.constants]
            lines.append('')
        return lines

    def __used(self, components, declared):
        """The components of the program: an optional one only when it is
        declared or used."""
        if not any(c.optional and self.__declaration(c, declared) is None for c in components):
            return components
        # the calls of the instances use the modules they name
        texts = [m.call for driver in self.parts for m in driver.methods]
        triggers = self.triggers
        directory = os.path.dirname(os.path.abspath(self.diagram))
        sources = [os.path.join(directory, name)
                   for line in self.sections.get(conventions.SECTION_SCRIPTS, [])
                   for name in line.split()]
        sources += [path for c in components if not c.optional for path in c.files]
        sources += [path for driver in self.parts for path in driver.files]
        for path in sources:
            if os.path.splitext(path)[1] in SCRIPT_KINDS and os.path.isfile(path):
                with open(path, encoding='utf-8', errors='replace') as source:
                    texts.append(source.read())
        names = set(IDENTIFIER.findall('\n'.join(texts))) | self.names | triggers
        # the object by the diagram only: the files name the C functions
        return [c for c in components
                if not c.optional or self.__declaration(c, declared) is not None
                or names & (c.functions | set(c.signals)) or (c.methods and c.name in self.names)]

    def __check(self):
        machine = self.machine
        if machine.transition_order == EXIT_FIRST:
            raise GeneratorError("{}: transitionOrder/ exitFirst is not supported".format(
                machine.where()))
        if machine.propagate:
            raise GeneratorError("{}: eventPropagation/ propagate is not supported".format(
                machine.where()))
        for vertex in machine.vertices.values():
            where = "{}, {} '{}'".format(machine.where(), vertex.kind, vertex.id)
            if vertex.kind in (SHALLOW, DEEP):
                raise GeneratorError(where + ": history pseudostates are not supported", vertex.id)
            if vertex.kind in (ENTRY, EXIT):
                raise GeneratorError(where + ": entry and exit points are not supported",
                                     vertex.id)
            if len(vertex.chain()) + 1 > MAX_DEPTH:
                raise GeneratorError("{}: nested deeper than the dispatcher allows ({})".format(
                    where, MAX_DEPTH - 1), vertex.id)
            for reaction in vertex.reactions:
                self.__check_reaction(vertex, reaction)

    def __check_reaction(self, vertex, reaction):
        element = self.__element(reaction)
        problem = None
        if reaction.defer:
            problem = "defer is not supported"
        elif reaction.propagation:
            problem = "propagate is not supported"
        elif reaction.trigger in (EVENT_ANY, EVENT_UNKNOWN):
            problem = "the event {} is not supported".format(reaction.trigger)
        elif reaction.trigger and not C_IDENTIFIER.match(reaction.trigger):
            problem = self.__instance_event(reaction.trigger)
        elif vertex.is_state() and not reaction.trigger:
            problem = "a transition without an event (completion) is not supported"
        elif vertex.kind == INITIAL and reaction.guard:
            problem = "a guard on an initial transition"
        elif reaction.trigger in RESERVED_SIGNALS:
            problem = "the event name {} is reserved".format(reaction.trigger)
        target = reaction.target
        if problem is None and target is not None and target.kind == COMPOSITE \
           and target.initial is None:
            problem = "the composite state '{}' is entered without an initial pseudostate".format(
                target.name or target.id)
        if problem is not None:
            raise GeneratorError("{}: {}{}".format(reaction.where, self.__of_alias(reaction),
                                                   problem), element)

    def __instance_event(self, trigger):
        """None for an event <id>.<EVENT> of an instance, else the problem."""
        ident, _, event = trigger.partition('.')
        instance = next((i for i in self.instances if i.id == ident), None)
        if instance is None or not event:
            return "the event '{}' is neither a C identifier nor <id>.<EVENT> of an " \
                   "instance".format(trigger)
        if event not in instance.driver.events:
            return "the instance '{}' ({}) has no event '{}'".format(
                ident, instance.driver.name, event)
        return None

    def __events(self):
        """The events of the instances: ok.CLICK."""
        return [i.id + '.' + e for i in self.instances for e in i.driver.events]

    @staticmethod
    def __element(reaction):
        """The diagram element of a reaction: the state of an internal one."""
        return reaction.source.id if reaction.target is None else reaction.id

    def __reachable(self):
        seen = set()
        stack = [self.machine.root.initial]
        while stack:
            vertex = stack.pop()
            if vertex is None or vertex.id in seen:
                continue
            seen.add(vertex.id)
            stack += vertex.chain()[1:]
            stack.append(vertex.initial)
            stack += [r.target for r in vertex.reactions if r.target is not None]
        for vertex in self.machine.vertices.values():
            if vertex.id not in seen and vertex.kind in HANDLER_KINDS + (CHOICE,):
                self.warnings.append(Remark("{}: unreachable, not generated".format(
                    vertex_text(vertex)), vertex.id))
        return seen

    def __check_display(self):
        """The picture and text literals of the LED matrix calls."""
        display = self.platform.display
        if display is None:
            return
        try:
            font = microbit.load(display['glyphs'])
        except (OSError, microbit.GlyphError) as e:
            raise GeneratorError("{}: {}".format(display['glyphs'], e)) from e
        for where, text, element in self.__code_texts():
            for problem in microbit.check(text, display, font):
                self.warnings.append(Remark('{}: {}'.format(where, problem), element))

    def __code_texts(self):
        """(where, text, element) of the code of the reachable vertices and the comments."""
        texts = []
        for vertex in self.__vertices():
            for kind, blocks in (('entry', vertex.entry), ('exit', vertex.exit)):
                texts += [('{} {}'.format(vertex_text(vertex), kind), b.text, vertex.id)
                          for b in blocks]
            texts += [(transition_text(r), (r.guard or '') + '\n' + (r.behavior or ''),
                       self.__element(r)) for r in vertex.reactions if r.behavior or r.guard]
        texts += [(SECTION_TITLES[key], '\n'.join(lines), None)
                  for key, lines in self.sections.items() if key in SECTION_TITLES]
        return texts

    def __vertices(self):
        """The reachable vertices in the document order."""
        return [v for v in self.machine.vertices.values() if v.id in self.reachable]

    def __signals(self):
        names = []
        owners = {}
        for component in self.components:
            for signal in component.signals:
                if signal in owners:
                    raise GeneratorError("{}: the signal {} is declared by {} too".format(
                        component.where, signal, owners[signal].where))
                if signal in RESERVED_SIGNALS:
                    raise GeneratorError("{}: the signal name {} is reserved".format(
                        component.where, signal))
                owners[signal] = component
                names.append(signal)
        names += self.__events() + self.__typed_names(owners)
        c_names = {}
        for signal in names:
            other = c_names.setdefault(c_signal(signal), signal)
            if other != signal:
                raise GeneratorError("the events {} and {} have one C name {}_SIG".format(
                    other, signal, c_signal(signal)))
        self.__check_gone()
        for vertex in self.__vertices():
            for reaction in vertex.reactions:
                if reaction.trigger and reaction.trigger not in names:
                    raise GeneratorError(self.__unraised(reaction, names),
                                         self.__element(reaction))
                self.__check_pin(reaction)
        return names

    def __check_pin(self, reaction):
        """An event of a pin that is a port of the board never comes: refused."""
        for component in self.components:
            pin = component.signal_pins.get(reaction.trigger)
            for port in self.instances if pin is not None else []:
                if not any(p.capability is not None and port.value(name) == pin
                           for name, p in port.driver.parameters.items()):
                    continue
                own = ', '.join('{}.{}'.format(port.id, e) for e in port.driver.events)
                raise GeneratorError("{}: {}{} is not raised: the pin {} is of '{}'{}".format(
                    transition_text(reaction), self.__of_alias(reaction), reaction.trigger, pin,
                    port.id, ': ' + own if own else ''), self.__element(reaction))

    def __check_gone(self):
        """The names of the earlier versions in the code, unless a component has them."""
        functions = set().union(*[c.functions for c in self.components])
        modules = {c.name for c in self.components}
        methods = {'{}.{}'.format(c.name, m.name) for c in self.components for m in c.methods}
        gone = {name: use for name, use in GONE_METHODS.items()
                if name.split('.')[0] in modules and name not in methods}
        gone.update((name, use) for name, use in GONE.items() if name not in functions)
        for where, text, element in self.__code_texts():
            for name in sorted(set(IDENTIFIER.findall(text) + GONE_METHOD.findall(text)) &
                               set(gone)):
                raise GeneratorError("{}: {} is gone: {}".format(where, name, gone[name]),
                                     element)

    def __typed_names(self, owners):
        """The events typed in, none of a component; a warning for one nothing waits for."""
        for name, where, element in self.typed:
            if name in owners:
                raise GeneratorError("{}: the event '{}' is raised by {}".format(
                    where, name, owners[name].name), element)
            if name not in self.triggers:
                self.warnings.append(Remark("{}: no transition waits for the event '{}'".format(
                    where, name), element))
        return [name for name, _, _ in self.typed]

    def __unraised(self, reaction, names):
        """The refusal of an event nothing raises: the nearest event, the reader."""
        if reaction.trigger in GONE:
            return "{}: {}{} is gone: {}".format(
                transition_text(reaction), self.__of_alias(reaction), reaction.trigger,
                GONE[reaction.trigger])
        text = "{}: {}no component raises the event".format(transition_text(reaction),
                                                            self.__of_alias(reaction))
        nearest = difflib.get_close_matches(reaction.trigger, names, 1, NEAREST_RATIO)
        if nearest:
            text += ": {}?".format(nearest[0])
        if self.readers:
            text += "; one typed in is listed in events/ of {}".format(' or '.join(self.readers))
        return text

    def __names(self):
        taken = {ROOT_INITIAL, TERMINATED}
        handlers = {}

        def unique(base):
            name, number = base, 2
            while name in taken:
                name = '{}_{}'.format(base, number)
                number += 1
            taken.add(name)
            return name

        for vertex in self.__vertices():
            if vertex.kind in HANDLER_KINDS:
                handlers[vertex.id] = unique('state_' + conventions.ascii_name(
                    vertex.name or vertex.id))
            elif vertex.kind == CHOICE:
                parent = vertex.parent
                label = 'machine' if parent.kind == ROOT else parent.name or parent.id
                handlers[vertex.id] = unique('choice_' + conventions.ascii_name(label))
        return handlers

    # ------------------------------------------------------------------------
    # the code

    def __banner(self):
        return comment("Generated by hsm-to-c {} from {}, the machine '{}', the platform {}; "
                       "do not edit".format(VERSION, self.label,
                                            self.machine.name or self.machine.id,
                                            self.platform.id))

    def __label(self, element, block):
        return '{}#{}.{}'.format(self.label, element, block)

    def __code(self, writer, text, element, block, indent):
        writer.add(indent + '{')
        writer.code(text.rstrip(), self.__label(element, block), indent + INDENT)
        writer.add(indent + '}')

    def __super(self, vertex):
        parent = vertex.parent
        return TOP if parent.kind == ROOT else '&' + self.handlers[parent.id]

    def __outcome(self, writer, reaction, indent):
        writer.add(indent + 'CYB_TRACE_FIRE({});'.format(c_string(self.__element(reaction))))
        if reaction.behavior.strip():
            self.__code(writer, reaction.behavior, self.__element(reaction), 'action', indent)
        target = reaction.target
        if target is None:
            writer.add(indent + 'return CYB_HANDLED();')
        elif target.kind == TERMINATE:
            # no state is left, no exit runs; the events are ignored from now on
            writer.add(indent + 'the_sm_finished = 1;',
                       indent + 'CYB_MSM_UPCAST(me)->current_ = CYB_STATE_CAST(&{});'.format(
                           TERMINATED),
                       indent + 'return CYB_HANDLED();')
        else:
            writer.add(indent + 'return Q_TRAN(&{});'.format(self.handlers[target.id]))

    def __choose(self, writer, reactions, indent):
        """The transitions of one event: the guards in the document order,
        else last; True when one is taken unconditionally."""
        ordered = [r for r in reactions if not r.is_else()] + [r for r in reactions if r.is_else()]
        closed = None
        for reaction in ordered:
            if closed is not None:
                break
            if reaction.guard and not reaction.is_else():
                writer.add(indent + 'if (')
                writer.code(reaction.guard, self.__label(self.__element(reaction), 'guard'),
                            indent + INDENT)
                writer.add(indent + INDENT + ') {')
                self.__outcome(writer, reaction, indent + INDENT)
                writer.add(indent + '}')
            else:
                self.__outcome(writer, reaction, indent)
                closed = reaction
        if closed is not None:
            self.__never_taken(closed, ordered[ordered.index(closed) + 1:])
        return closed is not None

    def __never_taken(self, taken, others):
        """The warnings of a transition always taken and of those after it."""
        if not others:
            return
        why = '' if taken.is_else() else ' (no guard)'
        text = "{}: always taken{}; the transitions after it ({}) are never taken".format(
            transition_text(taken), why, len(others))
        if not (taken.trigger or taken.guard or taken.behavior.strip()):
            text += "; the edge '{}' has no label, it may be drawn under another one".format(
                taken.id)
        self.warnings.append(Remark(text, self.__element(taken)))
        for reaction in others:
            self.warnings.append(Remark("{}: never taken, the transition {}{} is taken first".format(
                transition_text(reaction), transition_text(taken, source=False), why),
                self.__element(reaction)))

    @staticmethod
    def __prototype(name):
        return 'static CybState {}(void *const me, const CybEvt *const e)'.format(name)

    def __state(self, writer, vertex):
        level = INDENT * 2
        ident = c_string(vertex.id)
        title = c_string(vertex.name or vertex.id)
        writer.add(self.__prototype(self.handlers[vertex.id]), '{', INDENT + 'switch (e->sig) {',
                   INDENT + 'case CYB_ENTRY_SIG:',
                   level + 'CYB_TRACE_ENTER({}, {});'.format(ident, title))
        if vertex.kind == FINAL and vertex.parent.kind == ROOT:
            writer.add(level + 'the_sm_finished = 1;')
        for block in vertex.entry:
            self.__code(writer, block.text, vertex.id, 'entry', level)
        writer.add(level + 'return CYB_HANDLED();',
                   INDENT + 'case CYB_EXIT_SIG:',
                   level + 'CYB_TRACE_EXIT({}, {});'.format(ident, title))
        for block in vertex.exit:
            self.__code(writer, block.text, vertex.id, 'exit', level)
        writer.add(level + 'return CYB_HANDLED();')
        if vertex.initial is not None:
            writer.add(INDENT + 'case CYB_INIT_SIG:')
            self.__outcome(writer, vertex.initial.reactions[0], level)
        events = []
        for reaction in vertex.reactions:
            if reaction.trigger not in events:
                events.append(reaction.trigger)
        for event in events:
            writer.add(INDENT + 'case {}_SIG:'.format(c_signal(event)))
            if not self.__choose(writer, [r for r in vertex.reactions if r.trigger == event], level):
                writer.add(level + 'break;')
        writer.add(INDENT + '}', INDENT + 'return Q_SUPER({});'.format(self.__super(vertex)),
                   '}', '')

    def __choice(self, writer, vertex):
        level = INDENT * 2
        writer.add(self.__prototype(self.handlers[vertex.id]), '{',
                   INDENT + 'if (e->sig == CYB_INIT_SIG) {',
                   level + 'CYB_TRACE_FIRE({});'.format(c_string(vertex.id)))
        if not self.__choose(writer, vertex.reactions, level):
            writer.add(level + 'CybHsm_error(me, CYB_ERR_CHOICE);', level + 'return CYB_HANDLED();')
        writer.add(INDENT + '}', INDENT + 'return Q_SUPER({});'.format(self.__super(vertex)),
                   '}', '')

    def __initial(self, writer):
        writer.add(self.__prototype(ROOT_INITIAL), '{', INDENT + 'if (e->sig == CYB_INIT_SIG) {')
        self.__outcome(writer, self.machine.root.initial.reactions[0], INDENT * 2)
        writer.add(INDENT + '}', INDENT + 'return Q_SUPER({});'.format(TOP), '}', '')

    def __imports(self):
        imports = []
        for component in self.components + self.parts:
            imports += [f for f in component.imports if f not in imports]
        return imports

    def event_names(self):
        """The names the input takes: of the events, then of the aliases."""
        return self.signals + list(self.aliases)

    def __scripts(self):
        """The files of the Init Scripts comment: their paths."""
        directory = os.path.dirname(os.path.abspath(self.diagram))
        scripts = []
        for line in self.sections.get(conventions.SECTION_SCRIPTS, []):
            for name in line.split():
                if os.path.splitext(name)[1] not in SCRIPT_KINDS:
                    self.warnings.append("Init Scripts: {} is not a C file, skipped".format(name))
                    continue
                path = os.path.join(directory, name)
                if not os.path.isfile(path):
                    raise GeneratorError("Init Scripts: no file {}".format(path))
                scripts.append(path)
        return scripts

    def header(self):
        """The text of sm.h."""
        writer = Writer(HEADER)
        writer.add(self.__banner(), '', '#ifndef SM_H', '#define SM_H', '', '#include "hsm.h"', '',
                   '#ifdef __cplusplus', 'extern "C" {', '#endif', '', 'enum SmSignal {')
        for number, signal in enumerate(self.signals):
            writer.add(INDENT + '{}_SIG{},'.format(c_signal(signal),
                                                  ' = CYB_USER_SIG' if number == 0 else ''))
        writer.add(INDENT + 'SM_LAST_SIG' + ('' if self.signals else ' = CYB_USER_SIG'), '};', '',
                   'extern CybHsm the_sm;', 'extern int the_sm_finished;', '',
                   'void sm_init(void);', 'void sm_loop(void);',
                   'const char *sm_signal_name(CybSignal sig);',
                   'CybSignal sm_signal_by_name(const char *name);',
                   'int sm_signal_used(CybSignal sig);', '',
                   '#ifdef __cplusplus', '}', '#endif', '', '#endif')
        return writer.text()

    def config_header(self):
        """The text of cyb_config.h."""
        writer = Writer(CONFIG_HEADER)
        writer.add(self.__banner(), '', '#ifndef CYB_CONFIG_H', '#define CYB_CONFIG_H', '',
                   *self.config)
        writer.add(comment('the build line: the diagram in its project, the commit, + when changed'),
                   '#define CYB_BUILD ' + c_string(revision.build_id(self.diagram)), '',
                   '#endif')
        return writer.text()

    def machine_code(self, scripts=()):
        """The text of sm.c."""
        writer = Writer(MACHINE)
        writer.add(self.__banner(), '', '#include "{}"'.format(CONFIG_HEADER),
                   '#include <string.h>', '', '#include "{}"'.format(HEADER),
                   '#include "{}"'.format(TRACE_HEADER))
        headers = [os.path.basename(s) for s in scripts if s.endswith('.h')]
        writer.add(*['#include "{}"'.format(f) for f in self.__imports() + headers])
        writer.add('#include "{}"'.format(PARTS_HEADER))
        init = self.sections.get(conventions.SECTION_INIT)
        if init:
            writer.add('')
            writer.code('\n'.join(init), self.__label(SECTION_TITLES[conventions.SECTION_INIT],
                                                      'init'), '')
        writer.add('', 'CybHsm the_sm;', 'int the_sm_finished;', '',
                   'static const char *const signal_names[] = {')
        writer.add(*[INDENT + c_string(s) + ',' for s in self.signals] or [INDENT + 'NULL'])
        used = {r.trigger for v in self.__vertices() for r in v.reactions}
        writer.add('};', '', '/* 1: the machine has a transition of the signal */',
                   'static const unsigned char signal_used[] = {')
        writer.add(*[INDENT + '{}, /* {} */'.format(int(s in used), s) for s in self.signals]
                   or [INDENT + '0'])
        writer.add('};', '')
        aliases = [(name, event) for name, event in self.aliases.items() if event in self.signals]
        if aliases:
            writer.add('/* the aliases of the events, names of the input */',
                       'static const struct {', INDENT + 'const char *name;',
                       INDENT + 'CybSignal sig;', '} signal_aliases[] = {')
            writer.add(*[INDENT + '{{{}, {}_SIG}},'.format(c_string(name), c_signal(event))
                         for name, event in aliases])
            writer.add('};', '')
        vertices = self.__vertices()
        names = [ROOT_INITIAL] + [self.handlers[v.id] for v in vertices if v.id in self.handlers]
        if self.terminates:
            names.append(TERMINATED)
        writer.add(*[self.__prototype(name) + ';' for name in names])
        writer.add('')
        self.__initial(writer)
        for vertex in vertices:
            if vertex.kind in HANDLER_KINDS:
                self.__state(writer, vertex)
            elif vertex.kind == CHOICE:
                self.__choice(writer, vertex)
        if self.terminates:
            writer.add(self.__prototype(TERMINATED), '{', INDENT + '(void)(me);',
                       INDENT + '(void)(e);', INDENT + 'return (CybState)(CYB_RET_IGNORED);', '}',
                       '')
        writer.add('void sm_init(void)', '{', INDENT + 'CybEvt event;',
                   INDENT + 'event.sig = CYB_INIT_SIG;', INDENT + 'the_sm_finished = 0;',
                   INDENT + 'CybHsm_ctor(&the_sm, CYB_STATE_CAST(&{}));'.format(ROOT_INITIAL),
                   INDENT + 'CybMsm_init(&the_sm, &event);', '}', '', 'void sm_loop(void)', '{')
        loop = self.sections.get(conventions.SECTION_LOOP)
        if loop:
            self.__code(writer, '\n'.join(loop), SECTION_TITLES[conventions.SECTION_LOOP], 'loop',
                        INDENT)
        writer.add('}', '',
                   'const char *sm_signal_name(CybSignal sig)', '{',
                   INDENT + 'if (sig < CYB_USER_SIG || sig >= SM_LAST_SIG) {',
                   INDENT * 2 + 'return NULL;', INDENT + '}',
                   INDENT + 'return signal_names[sig - CYB_USER_SIG];', '}', '',
                   'CybSignal sm_signal_by_name(const char *name)', '{',
                   INDENT + 'for (CybSignal sig = CYB_USER_SIG; sig < SM_LAST_SIG; sig++) {',
                   INDENT * 2 + 'if (strcmp(signal_names[sig - CYB_USER_SIG], name) == 0) {',
                   INDENT * 3 + 'return sig;', INDENT * 2 + '}', INDENT + '}')
        if aliases:
            writer.add(INDENT + 'for (size_t i = 0; i < sizeof(signal_aliases) / '
                       'sizeof(signal_aliases[0]); i++) {',
                       INDENT * 2 + 'if (strcmp(signal_aliases[i].name, name) == 0) {',
                       INDENT * 3 + 'return signal_aliases[i].sig;', INDENT * 2 + '}', INDENT + '}')
        writer.add(INDENT + 'return CYB_EMPTY_SIG;', '}', '',
                   'int sm_signal_used(CybSignal sig)', '{',
                   INDENT + 'if (sig < CYB_USER_SIG || sig >= SM_LAST_SIG) {',
                   INDENT * 2 + 'return 0;', INDENT + '}',
                   INDENT + 'return signal_used[sig - CYB_USER_SIG];', '}')
        return writer.text()

    def parts_header(self):
        """The text of cyb_parts.h: the driver headers, the methods of the
        instances and of the modules as objects of generated functions."""
        writer = Writer(PARTS_HEADER)
        writer.add(self.__banner(), '', '#ifndef CYB_PARTS_H', '#define CYB_PARTS_H', '',
                   '#include "{}"'.format(HEADER))
        # a project method replaces the platform one of its module and name
        objects = {}
        for component in self.components:
            for method in component.methods:
                objects.setdefault(component.name, {})[method.name] = method
        imports = []
        for owner in self.parts + [c for c in self.components if c.name in objects]:
            imports += [f for f in owner.imports if f not in imports]
        writer.add(*['#include "{}"'.format(f) for f in imports])
        writer.add('', '#ifdef __cplusplus', 'extern "C" {', '#endif', '',
                   '/* the line @<id> <value> of a console: 0 for no such instance */',
                   'int cyb_parts_input(const char *name, long value);', '',
                   '#ifdef __cplusplus', '}', '#endif', '')
        for instance in self.instances:
            if not instance.driver.methods:
                continue
            index = [i for i in self.instances if i.driver is instance.driver].index(instance)
            values = {name: c_text(instance.value(name) or '0', p.type)
                      for name, p in instance.driver.parameters.items()}
            values['index'] = str(index)
            writer.add(comment(self.__instance_title(instance)))
            self.__object(writer, instance.id, instance.driver.methods, values,
                          instance.driver.where)
        for name, methods in objects.items():
            writer.add(comment('{} (module)'.format(name)))
            self.__object(writer, name, list(methods.values()), {},
                          next(c.where for c in self.components if c.name == name))
        writer.add('#endif')
        return writer.text()

    @staticmethod
    def __object(writer, ident, methods, values, where):
        """The functions of the methods of an object and the object holding them."""
        fields = []
        for method in methods:
            function = '{}_{}'.format(ident, method.name)
            arguments = ', '.join('{} {}'.format(ctype, name)
                                  for name, ctype in method.parameters) or 'void'
            try:
                call = string.Template(method.call).substitute(values)
            except (KeyError, ValueError) as e:
                raise GeneratorError("{}, method '{}': the unknown placeholder {}".format(
                    where, method.name, e)) from e
            writer.add('static inline {} {}({})'.format(method.returns, function, arguments),
                       '{', INDENT + ('' if method.returns == 'void' else 'return ') + call
                       + ';', '}')
            types = ', '.join(ctype for _, ctype in method.parameters) or 'void'
            fields.append(('{} (*{})({});'.format(method.returns, method.name, types),
                           function))
        writer.add('static const struct {', *[INDENT + f for f, _ in fields])
        writer.add('}} {} = {{{}}};'.format(ident, ', '.join(f for _, f in fields)), '')

    @staticmethod
    def __instance_title(instance):
        text = '{} ({})'.format(instance.id, instance.driver.name)
        return text + ': ' + instance.title if instance.title else text

    def parts_source(self):
        """The text of cyb_parts.c: the configurations, the run-time data and
        the ids of the instances of every driver."""
        writer = Writer(PARTS_SOURCE)
        writer.add(self.__banner(), '', '#include "{}"'.format(CONFIG_HEADER),
                   '#include <string.h>', '', '#include "{}"'.format(PARTS_HEADER), '')
        inputs = []
        for driver in self.parts:
            instances = [i for i in self.instances if i.driver is driver]
            prefix = 'cyb_' + driver.c_name
            if driver.config is None and driver.state is None:
                continue
            if driver.config is not None:
                writer.add('const {} {}_config[] = {{'.format(driver.config, prefix))
                for instance in instances:
                    fields = ['.{} = {}'.format(name, c_text(instance.value(name), p.type))
                              for name, p in driver.parameters.items()
                              if instance.value(name) is not None]
                    fields += ['.{} = {}_SIG'.format(e, c_signal(instance.id + '.' + e))
                               for e in driver.events]
                    writer.add(INDENT + comment(self.__instance_title(instance)),
                               INDENT + '{{{}}},'.format(', '.join(fields)))
                writer.add('};')
            if driver.state is not None:
                writer.add('{} {}_state[{}];'.format(driver.state, prefix, len(instances)))
            writer.add('const char *const {}_ids[] = {{{}}};'.format(
                prefix, ', '.join(c_string(i.id) for i in instances)),
                       'const unsigned {}_count = {};'.format(prefix, len(instances)), '')
            if driver.input is not None:
                inputs += [(i.id, driver.input, n) for n, i in enumerate(instances)]
        writer.add('int cyb_parts_input(const char *name, long value)', '{')
        for ident, function, index in inputs:
            writer.add(INDENT + 'if (strcmp(name, {}) == 0) {{'.format(c_string(ident)),
                       INDENT * 2 + '{}({}, value);'.format(function, index),
                       INDENT * 2 + 'return 1;', INDENT + '}')
        if not inputs:
            writer.add(INDENT + '(void)name;', INDENT + '(void)value;')
        writer.add(INDENT + 'return 0;', '}')
        return writer.text()

    # ------------------------------------------------------------------------
    # the program

    def libraries(self):
        result = []
        for component in self.components + self.parts:
            result += [name for name in component.libraries if name not in result]
        return result

    def write(self, outdir, toolchains=True):
        """Write the program into the directory, with the build files of the
        toolchains or without them; the list of the written files."""
        directory = os.path.basename(os.path.normpath(os.path.abspath(outdir)))
        self.sketch = sketch_name(directory)
        if self.sketch != directory:
            self.warnings.append("the program is named {}, not {}: a sketch directory must be "
                                 "named as its program".format(self.sketch, directory))
        scripts = self.__scripts()
        copies = [(os.path.join(self.dispatcher, f), f) for f in places.DISPATCHER_FILES]
        copies += [(path, os.path.basename(path)) for path in self.platform.files]
        for component in self.components + self.parts:
            copies += [(path, os.path.basename(path)) for path in component.files]
        copies += [(path, os.path.basename(path)) for path in scripts]
        templates = list(self.platform.templates)
        if toolchains:
            templates += [t for toolchain in self.platform.toolchains for t in toolchain.templates]
        templates = [(source, string.Template(target).substitute(sketch=self.sketch))
                     for source, target in templates]
        sources = {}
        for name in [CONFIG_HEADER, HEADER, MACHINE, PARTS_HEADER, PARTS_SOURCE] + \
                [target for _, target in templates]:
            sources[name] = None
        unique = []
        for path, name in copies:
            if name in sources:
                if sources[name] != os.path.abspath(path):
                    raise GeneratorError("two files named {}: {} and {}".format(
                        name, sources[name] or 'the generated one', path))
                continue
            sources[name] = os.path.abspath(path)
            unique.append((path, name))
        values = {
            'sketch': self.sketch,
            'hal_includes': '\n'.join('#include "{}"'.format(f) for f in self.__imports()),
            'hal_init': '\n'.join('{}();'.format(c.init) for c in self.components + self.parts
                                  if c.init is not None),
            'hal_loop': '\n'.join('{}();'.format(a) for c in self.components + self.parts
                                  for a in c.loop),
            'loop_code': 'sm_loop();',
            'c_sources': ' '.join(sorted(n for n in sources if n.endswith('.c'))),
            'cpp_sources': ' '.join(sorted(n for n in sources if n.endswith('.cpp'))),
            'fqbn': self.platform.arduino['fqbn'] if self.platform.arduino else '',
            'library_dirs': '',
            'library_sources': '',
        }
        os.makedirs(outdir, exist_ok=True)
        written = []
        for name, text in [(CONFIG_HEADER, self.config_header()), (HEADER, self.header()),
                           (MACHINE, self.machine_code(scripts)),
                           (PARTS_HEADER, self.parts_header()), (PARTS_SOURCE, self.parts_source())]:
            written.append(_write_text(os.path.join(outdir, name), text))
        for path, name in unique:
            target = os.path.join(outdir, name)
            shutil.copyfile(path, target)
            written.append(target)
        if self.platform.arduino is not None and toolchains:
            # the Makefile builds with the packaged core and the libraries on disk
            libraries, self.missing_libraries = arduino.resolve(
                self.platform, outdir, self.libraries(), packaged=True)
            for name in self.missing_libraries:
                self.warnings.append("the Arduino library {} is not found: install it ({})".format(
                    name, arduino.install_hint([name])))
            dirs = [d for library in libraries for d in library.includes()]
            values['library_dirs'] = ' '.join(dirs)
            values['library_sources'] = ' '.join(f for lib in libraries for f in lib.sources())
            for path in dirs:
                if any(char.isspace() for char in path):
                    self.warnings.append("the library path '{}' has a space: the Makefile "
                                         "cannot use it".format(path))
        for source, target in templates:
            with open(source, encoding='utf-8') as template:
                text = fill(template.read(), values)
            written.append(_write_text(os.path.join(outdir, target), text))
        return written
