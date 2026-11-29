# The HSM-to-C Framework Interface Specification

Document version: 0.2 (2026-11-29)

The interfaces of the framework: the commands, the HAL description files, the
templates, the generated files, the platform HAL and the diagrams it accepts.
The reasons are in `ARCHITECTURE.md`; the comments of a diagram are in
`COMMENTS.md`.

## The Commands

    hsmc-gencode [options] DIAGRAM OUTDIR
    hsmc-build   [options] DIAGRAM [--out DIR] [--diagnostics FILE] [--toolchain ID]
                 [--upload [--port PORT] | --run [--realtime] [--input FILE]]
    hsmc-export  [options] DIAGRAM FOLDER
    hsmc-check   [options] DIAGRAM [--json FILE]

The options of all four:

* `--main NAME` - the state machine of the document, by name or identifier;
  the first one by default, the others are ignored with a notice;
* `--platform ID` - the platform, overriding `platform` of `CGML_META`;
* `--project DIR` - the directory holding `hal/<platform>.json`; by default the
  directory of the diagram or, when it has no `hal`, its parent.

`hsmc-gencode` writes the program into `OUTDIR`, created when missing; the
files it writes are replaced, other files are kept. The name of the program
(`${sketch}`) is the last component of `OUTDIR` made a sketch name as
arduino-cli and the Arduino IDE require: transliterated to ASCII, the
characters other than letters, digits, `_`, `.`, `-` replaced by `_`, a `_`
put before a leading `.` or `-`, cut to 63 characters.

`hsmc-build` writes the program into `--out DIR`, by default
`build/<platform>/<diagram name>` in the current directory, and runs the build
command of the toolchain; its output is passed through.

* `--toolchain ID` - the toolchain of the platform (Arduino Uno: `arduino-cli`,
  `make`); by default `HSMC_TOOLCHAIN`, else the first toolchain found
  installed (see The Toolchains); its name is printed;
* `--diagnostics FILE` - writes the diagnostics file of the editor: the
  warnings of the generator and the compiler lines whose file is a `#line`
  label of the diagram, by element (as `hsmc-check`);
* `--upload` - runs the upload command of the toolchain on `--port PORT`;
  without it the port is detected (see The Upload Port); a port the user cannot
  write is an error naming the group `dialout`;
* `--run` - runs the program (Linux) with the standard output of the command,
  its input from `--input FILE` or else the standard input; `--realtime` is
  passed to the program.

`hsmc-export` writes the Arduino IDE sketch of a platform with the `arduino`
section into `FOLDER/<sketch>`, `<sketch>` being the diagram file name made a
sketch name (see The Arduino IDE Export).

`hsmc-check` writes the program into a temporary directory and compiles the
generated machine (`sm.c`) with the host C compiler (`cc -fsyntax-only`). The
findings are printed, and with `--json` written as the diagnostics file of the
editor: a list of `{"severity", "rule", "message", "element"}`, `element`
being the identifier of the diagram element when it is known.

The exit status is 0 on success, 1 when the diagram is refused or the build,
the upload, the export or the check fails, 2 on a wrong command line, 3 when no
toolchain of the platform is installed or its tool (`make`, `cc`,
`arduino-cli`, `avr-gcc`, `avrdude`) cannot be run; the message names what to
install.

| Variable | Meaning |
|---|---|
| `HSMC_TOOLCHAIN` | the toolchain when `--toolchain` is not given |
| `HSMC_LIBRARIES` | directories of Arduino libraries searched first, `:`-separated |
| `ARDUINO_DIR` | the packaged Arduino core, `/usr/share/arduino` by default |
| `HSMC_PLATFORMS_DIR`, `HSMC_DISPATCHER_DIR` | the platform files, the dispatcher sources |

`python3 -m hsmc gencode|build|export|check ...` runs the same commands without their
wrappers; `python3 -m hsmc plugin [DIR]` installs the CyberiadaPro plugin into
the user plugin folder of the editor (or into DIR), its commands bound to the
Python that runs it; `python3 -m hsmc session [options] DIAGRAM [--tick MS]`
serves the editor's session (below) on the standard input and output.

## The Editor Plugin

`editor-plugin/plugin.json` (plugin API 1, session protocol 1), the actions for
the diagrams with a state machine and `platformLanguage/ C` (the editor fills
it in when it is missing):

| Action | Result | Command (`python3 -m hsmc ...`) | Also |
|---|---|---|---|
| `check` | diagnostics | `check DIAGRAM --json <file>` | |
| `generate` | files | `gencode DIAGRAM <dir>/<document name>` | |
| `build` | log, diagnostics | `build DIAGRAM --out <dir>/<document name> --diagnostics <file>` | |
| `upload` | log, diagnostics | `build ... --upload [--port <port>]` | `platform/ ArduinoUno` |
| `export` | files | `export DIAGRAM <ide dir>` | `platform/ ArduinoUno` |
| `scenario` | log | `build DIAGRAM --platform LinuxConsole --out <run dir>/program --run --input <file>` | `make`, `cc` |
| `run` (session) | log | `session DIAGRAM --tick <tick>` | `make`, `cc` |

The parameters: `main` and `platform` (`ArduinoUno`, `LinuxConsole`; empty: the
defaults of the commands) of the document, `dir` (the program directory,
`${document_dir}/build`), `toolchain` (`arduino-cli`, `make`; empty: the first
installed) and `port` (empty: detected) of build and upload, `ide` (the folder
of the export, `${document_dir}/arduino`), `tick` (the step of the session
clock, 100 ms) and `scenario` (a `.in` file of the document).

`build`, `upload` and `export` take the toolchain from the command, so they
are not greyed out by a missing program: the log names the packages to
install.

`scenario` and `run` take any C diagram to the Linux console: the program is
built with the console platform and `hal/LinuxConsole.json` of the project,
whatever `platform/` the diagram names.

### The Session

`hsmc session` builds the console program into a temporary directory and runs
it with `--session`; it speaks to the editor in JSON-RPC (the session protocol
1 of CyberiadaPro) and to the program in lines:

| The editor | The session | The program |
|---|---|---|
| `initialize` | replies the model `{kind: driven, steps: [event, time], speeds: [1, 10, 0], events: <the signals of sm.h>}`, builds, starts | |
| `event {name}` | queues the event; the `state` with the queue follows unless another message comes within 0.1 s (a step sent with the event reports both) | |
| `control step event` | the next queued event, else `+tick` until a time event comes | `NAME`, `+tick` |
| `control step time` | one tick | `+tick` |
| `control run`, `pause` | the queued events and the ticks, paced by the speed; stops | |
| `control restart` | starts the program again, the queue empty, the clock at 0 | |
| `shutdown` | stops the program, replies `{}` | |

From the trace of the program it sends `state` (`active`: the entered and not
left states, outermost first; `fired`; `time`; `queue`), a `history` row per
handled event (`origin` `user` or `model` for a time event, `outcome` `fired`
or `dropped`), and the other lines as `log` (`ERROR` lines at the level
`error`). The end of the program (a final state, a terminate, the end of its
input) is `state finished`; a failed build is `state finished` with the
compiler findings in `diagnostics`; a refused diagram is the error -32603 on
`initialize`.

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
  they may use `${dir}` (the program directory), `${sketch}`, `${port}` and
  `${fqbn}`;
* `toolchains` - instead of `build` and `upload`: the alternative toolchains,
  below;
* `arduino` - an Arduino board: `board` (its name in the IDE), `fqbn` (the
  arduino-cli board) and `usb` (the `vid:pid` of the board's USB interface);
  it enables the Arduino libraries, the upload port detection and the export;
* `inputEvents` - `true` when the platform delivers any event of the diagram
  (a console): no warning about the events no component raises;
* `components` - the components of the platform HAL, as below.

### The Toolchains

```json
"toolchains": [
  {"id": "arduino-cli",
   "requires": ["arduino-cli"],
   "probe": {"argv": ["arduino-cli", "core", "list"], "output": "arduino:avr"},
   "install": "the arduino-cli of arduino.cc, then: arduino-cli core install arduino:avr",
   "templates": {"sketch.yaml.in": "sketch.yaml"},
   "build": ["arduino-cli", "compile", "--fqbn", "${fqbn}", "--export-binaries", "${dir}"],
   "upload": ["arduino-cli", "upload", "--fqbn", "${fqbn}", "--port", "${port}", "${dir}"]},
  {"id": "make",
   "requires": ["make", "avr-gcc", "avrdude"],
   "env": {"ARDUINO_DIR": "/usr/share/arduino"},
   "probe": {"anyFile": ["${ARDUINO_DIR}/hardware/arduino/avr/cores/arduino/Arduino.h",
                         "${ARDUINO_DIR}/hardware/arduino/cores/arduino/Arduino.h"]},
   "install": "sudo apt install make gcc-avr avr-libc avrdude arduino-core-avr (20.04: arduino-core)",
   "templates": {"Makefile.in": "Makefile"},
   "build": ["make", "-s", "--no-print-directory", "-C", "${dir}"],
   "upload": ["make", "-s", "--no-print-directory", "-C", "${dir}", "upload", "PORT=${port}"]}
]
```

* `requires` - the programs found on `PATH`;
* `env` - the variables the commands and the probe may use, `${NAME}`: the
  environment value, else this default;
* `probe` - `argv` whose output contains `output`, `anyFile` one of which
  exists;
* `install` - the hint printed when the toolchain is missing;
* `templates` - written into every program besides the platform templates, so
  the program builds with any toolchain; left out of the export.

The toolchain holds when its programs are found and its probe passes; the
first holding one is taken. None holding is the exit status 3 with each
`install` and the reason it fails.

### The Arduino Uno Makefile

`make` builds `build/<sketch>.hex` with avr-gcc for the ATmega328P at 16 MHz:

* the core of `ARDUINO_DIR`: `hardware/arduino/avr` (`arduino-core-avr` 1.8,
  `-DARDUINO=10819`) or `hardware/arduino` (`arduino-core` 1.0.5,
  `-DARDUINO=105`), compiled into an archive;
* the sketch `.ino` compiled as C++ with `Arduino.h`; the program files with
  `-Wall -Wextra`, the core and the libraries with `-w`;
* `${library_dirs}` and `${library_sources}` of the template: the libraries
  found by the resolver;
* the flash and the RAM used are printed; above the Uno limits (32256, 2048
  bytes) the build fails.

`make upload PORT=<port>` runs `avrdude -p atmega328p -c arduino -b 115200
-P <port> -D -U flash:w:build/<sketch>.hex:i`; `make clean` removes `build/`.

### The Upload Port

Without `--port` the port is the one found:

1. the toolchain `arduino-cli`: `arduino-cli board list --format json`; the
   toolchain `make`: the `tty` devices of `/sys/class/tty` with a USB parent;
2. the ports of the board: its `fqbn` (arduino-cli), its `usb` ids (sysfs);
3. none: the only USB serial port, the converter of a clone board.

None or several are an error listing the ports with their names.

### The Arduino Libraries

A platform with `arduino` resolves the libraries of the program: the
`libraries` of its components, then every `#include` of the program files and
of the found libraries that no program file and no library already found
gives.

| Order | Directories | Kind |
|---|---|---|
| 1 | `HSMC_LIBRARIES` | installed |
| 2 | `<directories.user>/libraries` of arduino-cli (`config get`, `config dump`) | installed |
| 3 | `~/Arduino/libraries`, `~/sketchbook/libraries` | installed |
| 4 | `${ARDUINO_DIR}/hardware/arduino/avr/libraries`, `${ARDUINO_DIR}/libraries` | bundled |
| 5 | `<directories.data>/packages/arduino/hardware/avr/<version>/libraries` (not for `make`) | bundled |

A library is a directory of these: the 1.5 format (`src/`, compiled with its
subdirectories) or the 1.0 format (the directory and its `utility/`). A header
is given by the first library of its name, else by the first library holding
it at the top of its sources. A header no library holds (`avr/io.h`,
`Arduino.h`, `stdio.h`) is left to the compiler; a `libraries` entry not found
is an error of the `make` build and of the export.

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
* `libraries` - the Arduino libraries the sources need, by their names;
  `hsmc-build` checks them with `arduino-cli lib list` for the toolchain
  `arduino-cli` and finds them on disk for `make` and the export.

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
| `${fqbn}` | the `fqbn` of `arduino` |
| `${library_dirs}`, `${library_sources}` | the include directories and the source files of the Arduino libraries, space separated |

## The Arduino IDE Export

`hsmc-export` writes the files of `hsmc-gencode` without the toolchain
templates into `FOLDER/<sketch>`, then:

* every installed library (not bundled) of the program, as resolved above,
  into `src/<library>/`: its sources (the 1.5 `src/` or the 1.0 files with
  `utility/`) and its `LICENSE*`, `COPYING*`, `README*`, `library.properties`;
* every `#include <H>` of the sketch files naming a header at the top of a
  copied library, and every such `#include "H"` of a file not beside the
  header, becomes `#include "<the relative path>"` (`<H>` never looks beside
  the file);
* `README.txt`: the diagram, the board to choose, the copied libraries.

The files written are replaced, other files are kept; a library not found is
an error.

## The Generated Files

| File | Content |
|---|---|
| `sm.h` | the interface of the machine, below |
| `sm.c` | the state handlers, the convention code of the diagram |
| `hsm.h`, `hsm.c` | the dispatcher |
| the platform `files`, the `buildFiles` | the HAL |
| the template outputs | the entry file, the build files of the toolchains |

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
  a non-blocking input; `--session`: the trace for `hsmc session` (below);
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

An unknown name prints `unknown event: NAME` and is skipped. With `--session`
the lines are not echoed and `READY <ms>` (the clock) is printed before every
read, so the reader knows the step is over.

### Trace Header

`cyb_trace.h` of the platform defines the hooks the handlers call:
`CYB_TRACE_ENTER(id, name)` and `CYB_TRACE_EXIT(id, name)` with the identifier
and the name of the state, `CYB_TRACE_FIRE(id)` when a transition is taken (the
transition, the state of an internal one, a choice passed). Arduino Uno defines
them empty. The Linux console defines `CYB_TRACE_EVENT(name)` for its timer too
and prints:

| Line | `--session` | When |
|---|---|---|
| `ENTER <state>` | `ENTER <id>` | a state is entered |
| `EXIT <state>` | `EXIT <id>` | a state is left |
| | `FIRE <id>` | a transition is taken |
| `EVENT <name>` | `EVENT <name>` | a time event the machine uses is dispatched |
| `ERROR <text>` | `ERROR <text>` | the dispatcher reported a broken contract: `too deep`, `no true branch` |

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
* an unreachable state or choice (not generated);
* a transition without a guard before other transitions of its state and event
  or of its choice (the guards are tried in the document order, `[else]` last):
  it is always taken - the warning counts the transitions never taken and notes
  an edge without a label, often drawn under another one; each transition never
  taken is warned too, naming the transition taken instead;
* `CGML_COMPONENT`, `Arguments`: ignored by this generator.

A warning about a diagram element names it by the state names
(`choice in 'Setup' [time_mode == 1] -> '1 minute'`) and gives its identifier
as `element` of the diagnostics, so the editor selects it on a click.
