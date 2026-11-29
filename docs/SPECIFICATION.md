# The HSM-to-C Framework Interface Specification

Document version: 0.1 (2026-11-28)

The interfaces of the framework: the commands, the HAL description files, the
templates, the generated files, the platform HAL and the diagrams it accepts.
The reasons are in `ARCHITECTURE.md`; the comments of a diagram are in
`COMMENTS.md`.

## The Commands

    hsmc-gencode [options] DIAGRAM OUTDIR
    hsmc-build   [options] DIAGRAM [--out DIR] [--upload PORT | --run [--realtime]]
    hsmc-check   [options] DIAGRAM [--json FILE]

The options of all three:

* `--main NAME` - the state machine of the document, by name or identifier;
  the first one by default, the others are ignored with a notice;
* `--platform ID` - the platform, overriding `platform` of `CGML_META`;
* `--project DIR` - the directory holding `hal/<platform>.json`; by default the
  directory of the diagram or, when it has no `hal`, its parent.

`hsmc-gencode` writes the program into `OUTDIR`, created when missing; the
files it writes are replaced, other files are kept. The name of the program
(`${sketch}`) is the last component of `OUTDIR`, transliterated to ASCII, the
characters other than letters, digits, `_`, `.`, `-` replaced by `_`.

`hsmc-build` writes the program into `--out DIR`, by default
`build/<platform>/<diagram name>` in the current directory, and runs the build
command of the platform. `--upload PORT` runs the upload command (Arduino),
`--run` the program (Linux) with the standard input and output of the command;
`--realtime` is passed to the program.

`hsmc-check` writes the program into a temporary directory and compiles the
generated machine (`sm.c`) with the host C compiler (`cc -fsyntax-only`). The
findings are printed, and with `--json` written as the diagnostics file of the
editor: a list of `{"severity", "rule", "message", "element"}`, `element`
being the identifier of the diagram element when it is known.

The exit status is 0 on success, 1 when the diagram is refused or the build,
the upload or the check fails, 2 on a wrong command line.

`python3 -m hsmc gencode|build|check ...` runs the same commands without their
wrappers; `python3 -m hsmc plugin [DIR]` installs the CyberiadaPro plugin into
the user plugin folder of the editor (or into DIR), its commands bound to the
Python that runs it.

## The Editor Plugin

`editor-plugin/plugin.json` (plugin API 1), the actions for the diagrams with
a state machine and `platformLanguage/ C` (the editor fills it in when it is
missing):

| Action | Result | Command |
|---|---|---|
| `generate` | files | `hsmc gencode DIAGRAM <dir>/<document name>` |
| `check` | diagnostics | `hsmc check DIAGRAM --json <file>` |
| `build` | log | `hsmc build DIAGRAM --out <dir>/<document name>` |
| `upload` | log | `hsmc build ... --upload <port>`, for `platform/ ArduinoUno` |

The parameters: `main` and `platform` of the document (empty: the defaults of
the commands), `dir` (the program directory, `${document_dir}/build`) and
`port` (`/dev/ttyACM0`).

## The Platform

The platform is `--platform` or else `platform` of `CGML_META`; a diagram with
neither is refused. `platformLanguage`, when present, must be `C`. The
platform files are found in `HSMC_PLATFORMS_DIR`, in `platforms/` of the
source tree, or in the installed `share/hsm-to-c/platforms`.

`platforms/<ID>/platform.json`:

```json
{
  "id": "LinuxConsole",
  "language": "C",
  "description": "The Linux console: events from the standard input, a virtual clock",
  "files": ["cyb_trace.h"],
  "templates": {"main.c.in": "main.c", "Makefile.in": "Makefile"},
  "build": ["make", "-s", "--no-print-directory", "-C", "${dir}"],
  "upload": null,
  "run": ["${dir}/${sketch}"],
  "inputEvents": true,
  "components": {"timer": {}, "console": {}}
}
```

* `files` - the platform files copied into every program; `cyb_trace.h` is
  included by `sm.c`;
* `templates` - template file to output file name, the names may use
  `${sketch}`;
* `build`, `upload`, `run` - the commands, `null` when the platform has none;
  they may use `${dir}` (the program directory), `${sketch}` and `${port}`;
* `inputEvents` - `true` when the platform delivers any event of the diagram
  (a console): no warning about the events no component raises;
* `components` - the components of the platform HAL, as below.

## The HAL Description

The project describes its HAL in `hal/<platform>.json` of the project
directory; a project without the file uses the platform HAL only.

```json
{
  "platform": "ArduinoUno",
  "components": {
    "buttons": {
      "importFiles": ["buttons.h"],
      "buildFiles": ["include/buttons.h", "ArduinoUno/buttons.cpp"],
      "initializationFunction": "hal_buttons_init",
      "loopActions": ["hal_buttons_scan"],
      "signals": {"KEY_OK": {"description": "the OK button is pressed"}},
      "methods": {"hal_led_light": {"parameters": [{"name": "player", "type": "int"}]}},
      "libraries": ["LCD_I2C"]
    }
  }
}
```

The fields of a component, all optional:

* `importFiles` - the headers `sm.c` and the entry file include;
* `buildFiles` - the files copied into the program, relative to the JSON file;
  the copies are flat, two files of one name are an error;
* `initializationFunction` - called once, before `sm_init()`;
* `loopActions` - called in every pass of the loop, in this order;
* `signals` - the events the component dispatches, C identifiers, unique
  among all components; the value may carry a `description`;
* `methods` - the functions the diagram may call: the documentation and the
  editors, not checked by the generator;
* `libraries` - the Arduino libraries the sources need; `hsmc-build` checks
  them with `arduino-cli lib list` on a platform built by `arduino-cli`.

The lapki-compiler fields `constructorParameters`, `variables`, `singletone`,
`img`, `name`, `description` are accepted and ignored; other fields give a
warning. `platform` of a project file must name the platform it is used for.
The platform components come first, then the project components, each in the
order of its file.

## The Templates

A template is a text file of the platform in the syntax of Python
`string.Template`: `${name}` is replaced, `$$` gives `$`. A placeholder alone
on its line expands to lines indented as the placeholder.

| Placeholder | Value |
|---|---|
| `${sketch}` | the name of the program |
| `${hal_includes}` | `#include "<file>"` of every `importFiles` entry |
| `${hal_init}` | `<initializationFunction>();` of every component |
| `${hal_loop}` | `<action>();` of every `loopActions` entry |
| `${loop_code}` | `sm_loop();` |
| `${c_sources}`, `${cpp_sources}` | the `.c` and the `.cpp` files of the program, space separated |

## The Generated Files

| File | Content |
|---|---|
| `sm.h` | the interface of the machine, below |
| `sm.c` | the state handlers, the convention code of the diagram |
| `hsm.h`, `hsm.c` | the dispatcher |
| the platform `files`, the `buildFiles` | the HAL |
| the template outputs | the entry file, the build file |

`sm.h`, includable from C and C++:

* `enum SmSignal { <NAME>_SIG = CYB_USER_SIG, ..., SM_LAST_SIG }` - the
  component signals in the component order, then the events of the diagram
  no component raises, in the document order;
* `extern CybHsm the_sm` - the machine, for `SIGNAL_DISPATCH(&the_sm, sig)`;
* `extern int the_sm_finished` - set when the machine reaches a final state
  of the top level or a terminate pseudostate;
* `void sm_init(void)` - constructs the machine and takes its initial
  transition;
* `void sm_loop(void)` - the `Loop` comment of the diagram (empty without it);
* `const char *sm_signal_name(CybSignal sig)` - the event name, `NULL` for an
  unknown signal;
* `CybSignal sm_signal_by_name(const char *name)` - `CYB_EMPTY_SIG` for an
  unknown name;
* `int sm_signal_used(CybSignal sig)` - 1 when the machine has a transition
  of the signal.

`sm.c` starts with a comment naming the diagram, the machine, the platform and
the version of the generator; it carries no copyright of its own. Its handler
functions are `static`: `state_<Name>`, `choice_<Container>`,
`initial_<Container>`, the names transliterated to ASCII, `_2`, `_3` added on
a collision. Every block of the diagram is preceded by
`#line 1 "<diagram>#<element id>.<block>"` (`entry`, `exit`, `guard`,
`action`) and followed by the `#line` of `sm.c`.

## The Platform HAL

### Timer Module

Both platforms, `cyb_timer.h`.

* `cyb_timer_init()` - the initialization function;
* `cyb_timer_update()` - the loop action: dispatches the due events;
* `hal_timer_start(unsigned long ms)` - starts the one-shot timer, restarts a
  running one;
* `hal_timer_stop()` - stops the timer, `TIMER_ELAPSED` is not raised;
* `hal_timer_left()` - the milliseconds left, 0 when the timer is stopped;
* `hal_time()` - the milliseconds since the start of the program.

Events, in this order when several fall due together:

* `TIME_TICK` - every `CYB_TICK_MS` (100) ms;
* `TIME_TICK_1S`, `TIME_TICK_1M`, `TIME_TICK_1H` - every second, minute, hour;
* `TIMER_ELAPSED` - once, when the started timer runs out.

The Linux module adds `cyb_timer_advance(unsigned long ms)`, which moves the
virtual clock and dispatches every event falling due on the way, in the time
order, and `cyb_timer_realtime(int on)`, which switches to the wall clock. It
traces the time events the machine uses before dispatching them and
dispatches nothing after the machine has finished.

### Console Module

The Linux console platform, `cyb_console.h`.

* `cyb_console_args(int argc, char **argv)` - `--realtime`: the wall clock and
  a non-blocking input;
* `cyb_console_init()` - the initialization function;
* `cyb_console_update()` - the loop action: reads one line of the standard
  input (blocks on the virtual clock);
* `cyb_console_running()` - 0 after the end of the input.

The input lines:

| Line | Meaning |
|---|---|
| `NAME` | dispatch the event, echoed as `> NAME` |
| `+N` | advance the virtual clock by N ms, echoed as `> +N` |
| `# ...`, empty | ignored |

An unknown name prints `unknown event: NAME` and is skipped.

### Trace Header

`cyb_trace.h` of the platform defines `CYB_TRACE_ENTER(name)` and
`CYB_TRACE_EXIT(name)`, called by the handlers with the state name. Arduino Uno
defines them empty. The Linux console defines `CYB_TRACE_EVENT(name)` for its
timer too and prints:

| Line | When |
|---|---|
| `ENTER <state>` | a state is entered |
| `EXIT <state>` | a state is left |
| `EVENT <name>` | a time event the machine uses is dispatched |
| `ERROR <text>` | the dispatcher reported an error: `too deep`, `nested dispatch`, `no true branch` |

## The Diagrams

The action text is C: a behaviour is a sequence of statements, a guard an
expression; the names are the HAL functions, the variables of the
`Global Initialization` comment and the C library.

Supported:

* simple and composite states with `entry/`, `exit/` and internal transitions;
* the initial pseudostate of the machine and of a composite state, with a
  behaviour;
* external transitions, self transitions (the state is left and entered),
  local transitions between a composite state and its substates;
* guards, `else`, several transitions of one event (the document order);
* choice pseudostates;
* final states (on the top level: `the_sm_finished`), terminate pseudostates;
* submachine states (inlined by the reader).

Refused, with the element named:

* history pseudostates, entry and exit points;
* `defer`, `propagate` on a transition, `eventPropagation/ propagate`,
  `transitionOrder/ exitFirst`;
* transitions without an event from a state (completion transitions);
* the events `ANY` and `UNKNOWN`, an event that is not a C identifier;
* a composite state entered without an initial pseudostate;
* a nesting deeper than `CYB_MAX_DEPTH` (8) of the dispatcher.

Warnings:

* an event of the diagram no component raises;
* two transitions of one state and event without guards (the first is taken);
* `CGML_COMPONENT`, `Arguments`: ignored by this generator.
