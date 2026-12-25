# The HSM-to-C Framework Interface Specification

Document version: 0.22 (2026-12-25), the ports `touch-in`, `tone-out`, `servo-out` of the micro:bit and the
console, `limitGroup`, the `pin` of a signal (D43); 0.21 (2026-12-24), the settings `group` and `power` of the micro:bit radio, the module `rng`
with the random numbers of `sensors` (D42); 0.20 (2026-12-20), `names` of a platform, the identifiers of its HAL the code may use, for the checks of CyberiadaPro; 0.19 (2026-12-20), the aliases of the events specified: `CGML_COMPONENT aliases` (D41);
0.18 (2026-12-20), the HAL in two levels, the devices over the ports: one code of
`button`, `led` and `timer` for every platform (`platforms/common`), a device and a port on one pin a
warning (D40); 0.17 (2026-12-20), the ports of the board specified: the drivers `digital-in`,
`digital-out`, `analog-in`, `pwm-out`, the fields `capability`, `limit` and `settings`, the USB serial of the
micro:bit in `builtins` (D39); 0.16 (2026-12-20), Windows and macOS: the install hints by system, the ports and the
drives found there, the console without a real time mode on Windows; 0.15 (2026-12-19), the modules as objects (`serial.print()`) over the C of
the HAL, the timer parts and the module `clock` instead of the module `timer` (see Changes
from 0.14); 0.14 (2026-12-19), an event no component raises refuses the diagram, the
events typed in are listed in `events/` of `CGML_COMPONENT serial` on every platform (`inputEvents`
of the serial module of the console, not of the platform); 0.13 (2026-12-18), the plugin without the action `new`, `hsmc-new` on the command line only;
0.12 (2026-12-17), the value of a driver parameter given by the wiring (`wiring`,
several `port`s), the scenario of a session and the sources of the recordings (`record`); 0.11 (2026-12-16), the platforms brought to the editor (`platforms` of the
plugin, `ignore`); 0.10 (2026-12-14), the corrections made with the code (see Changes from
0.9); 0.9 (2026-12-13), the part drivers and their instances, the board, the constants, the
build line and the monitor

The interfaces of the framework: the commands, the new project, the HAL
description files, the components of a diagram, the templates, the generated files, the platform HAL and the diagrams it accepts.
The reasons are in `ARCHITECTURE.md`; the comments of a diagram are in
`COMMENTS.md`; what a platform needs on Ubuntu, Windows and macOS is in `INSTALL.md`.

## The Commands

    hsmc-gencode [options] DIAGRAM OUTDIR
    hsmc-build   [options] DIAGRAM [--out DIR] [--diagnostics FILE] [--toolchain ID]
                 [--upload [--port PORT] | --run [--realtime] [--input FILE]]
    hsmc-export  [options] DIAGRAM FOLDER
    hsmc-check   [options] DIAGRAM [--json FILE]
    hsmc-new     [--platform ID] [--open FILE] FOLDER NAME

The options of the four commands on a diagram:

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
  write is an error naming the group `dialout`; for a platform with `drive`
  (the micro:bit) `PORT` is the directory of the mounted drive, found when not
  given (see The micro:bit Drive); a platform that runs its programs on this
  computer (the Linux console) has no upload: the program is built and named,
  `the program runs on this computer: <path>`, and the exit code is 0;
* `--run` - runs the program with the standard output of the command, its
  input from `--input FILE` or else the standard input; `--realtime` is passed
  to the Linux program. The program is built for the platform when it runs its
  programs (the Linux console; the micro:bit: its emulator build in QEMU), else
  for its `runOn` platform (Arduino Uno: the console, with
  `hal/LinuxConsole.json` of the project); a diagram without a platform runs on
  the console. The run tools of the toolchain (`qemu-system-arm`) are checked
  first.

`hsmc-export` writes the Arduino IDE sketch of a platform with the `arduino`
section into `FOLDER/<sketch>`, `<sketch>` being the diagram file name made a
sketch name (see The Arduino IDE Export).

`hsmc-check` writes the program into a temporary directory and compiles the
generated machine (`sm.c`) with the host C compiler (`cc -fsyntax-only`). The
findings are printed, and with `--json` written as the diagnostics file of the
editor: a list of `{"severity", "rule", "message", "element"}`, `element`
being the identifier of the diagram element when it is known.

`hsmc-new` makes the project `FOLDER/NAME` for the platform `--platform`
(`ArduinoUno` by default; see The New Project) and prints the path of its
diagram; `--open FILE` also writes the path to FILE in UTF-8, for a program that runs it.

The exit status is 0 on success, 1 when the diagram is refused or the build,
the upload, the export or the check fails, or the project cannot be made, 2 on a wrong command line, 3 when no
toolchain of the platform is installed or its tool (`make`, `cc`,
`arduino-cli`, `avr-gcc`, `avrdude`, `arm-none-eabi-gcc`, `qemu-system-arm`)
cannot be run; the message names what to install.

| Variable | Meaning |
|---|---|
| `HSMC_TOOLCHAIN` | the toolchain when `--toolchain` is not given |
| `HSMC_LIBRARIES` | directories of Arduino libraries searched first, `:`-separated |
| `ARDUINO_DIR` | the packaged Arduino core, `/usr/share/arduino` by default |
| `HSMC_PLATFORMS_DIR`, `HSMC_DISPATCHER_DIR` | the platform files, the dispatcher sources |

`python3 -m hsmc gencode|build|export|check|new ...` runs the same commands without
their wrappers; `python3 -m hsmc plugin [DIR]` installs the CyberiadaPro plugin into
the user plugin folder of the editor (or into DIR), its commands bound to the
Python that runs it (on macOS also to the `PATH` of the shell, an app having the system one only); `python3 -m hsmc session [options] DIAGRAM [--tick MS]`
serves the editor's session (below) on the standard input and output.

## The Editor Plugin

`editor-plugin/plugin.json` (plugin API 1, session protocol 1 or 2), the actions for
the diagrams with a state machine and `platformLanguage/ C` (the editor fills
it in when it is missing):

| Action | Result | Command (`python3 -m hsmc ...`) | Also |
|---|---|---|---|
| `check` | diagnostics | `check DIAGRAM --json <file>` | `platform/` set |
| `generate` | files | `gencode DIAGRAM <dir>/<document name>` | `platform/` set |
| `build` | log, diagnostics | `build DIAGRAM --out <dir>/<document name> --diagnostics <file>` | `platform/` set |
| `upload` | log, diagnostics | `build ... --upload [--port <port>]` | `platform/` set |
| `export` | files | `export DIAGRAM <ide dir>` | `platform/ ArduinoUno` |
| `scenario` | log | `build DIAGRAM --out <run dir>/program --run --input <file>` | `make` |
| `run` (session) | log | `session DIAGRAM --tick <tick>` | `make` |
| `monitor` (session) | log | `monitor DIAGRAM [--port <port>]` | `platform/` set, pyserial |

The platform is `platform/` of the diagram, set in the properties view of the
editor; the actions that need it are greyed out without it, naming the key.
The parameters: `main` of the document (a list of its state machines, the
current one first; a line edit, empty for the first, before the plugin API
0.18), `dir` (the program directory, `${document_dir}/build`), `toolchain`
(`arduino-cli`, `make`; empty: the first installed) and `port` (the serial
port, the micro:bit drive; empty: detected) of build and upload, both of the
document, `ide` (the folder of the export,
`${document_dir}/arduino`), `tick` (the step of the session clock, 100 ms) and
`scenario` (a `.in` file of the document).

The plugin makes no projects: New Project... of CyberiadaPro does, with the
platforms the plugin brings (`platforms`, below).

The actions are the same on every platform and their labels and tooltips name
none (D24); the window title of the editor names the platform. `build`,
`upload` and `export` take the toolchain from the command, so they are not
greyed out by a missing program: the log names the packages to install.
`upload` of the Linux console builds the program and names it (see
`--upload`).

`scenario` and `run` take any C diagram where its platform runs its programs
(see `--run`): a micro:bit diagram on its emulator, an Arduino Uno one or one
without `platform/` on the console. The tools they lack are named in the log.

`platforms` of the descriptor brings the descriptions of the platforms (`platforms/<ID>/platform.json`
of the plugin folder, copied there by the installation) to the projects of the editor: its checks,
its implicit architectures and its platform lists read the modules, the drivers, the built-in
instances, the board and `ignore`. The editor finds the project HAL as `--project` does by default.

Two session actions are the sources of the recordings of the editor (`record` of the descriptor):
`monitor` the `device`, `run` the `simulator`, given a scenario as its stream.

### The Session

`hsmc session` builds the program of the run (see `--run`) into a temporary
directory and starts it by the `session` command of the toolchain: the console
program with `--session`, the micro:bit emulator by `make run SESSION=1`; a
stop or a restart sends the `runEnd` of the platform (EOT) and closes the
input. It speaks to the editor in JSON-RPC (the session protocol 1 of
CyberiadaPro) and to the program in lines:

| The editor | The session | The program |
|---|---|---|
| `initialize` | replies the model `{kind: driven, steps: [event, time], speeds: [1, 10, 0], events: <the signals of sm.h>, stream: true}`, builds, starts | `?` to an editor of the protocol 2: the build line is the first `line` |
| `input {path}`, `input {text}` | reads a scenario (the `.in` of `scenario`), replies its lines as `items`, starts the program again; a file that cannot be read is the error -32602 | |
| `event {name}` | queues the event; the `state` with the queue follows unless another message comes within 0.1 s (a step sent with the event reports both) | |
| `control step event` | the next queued event, else the next line of the scenario, else `+tick` until a time event comes | `NAME`, the line, `+tick` |
| `control step time` | one tick | `+tick` |
| `control run`, `pause` | the queued events and the ticks, paced by the speed; stops | |
| `control run` with a scenario | its lines in their order, a `+N` line sent whole when the speed lets its time come (the same output at any speed), up to the last one; then the `state` `paused` with `position` at the end | the lines |
| `control restart` | starts the program again, the queue empty, the clock at 0, the scenario from its first line | |
| `shutdown` | stops the program, replies `{}` | |

From the trace of the program it sends `state` (`active`: the entered and not
left states, outermost first; `fired`; `time`; `queue`), a `history` row per
handled event (`origin` `user`, `input` for a line of the scenario or `model` for a time event, `outcome`
`fired` or `dropped`, none for a `+N` or `@` line that fires nothing), and the other lines of the program as `line` to an editor of
the session protocol 2 (the recordings of CyberiadaPro), as `log` to an
earlier one (`ERROR` lines as `log` at the level `error`). The end of the
program (a final state, a terminate, the end of its input) is `state
finished`; a failed build is `state finished` with the compiler findings in
`diagnostics`; a refused diagram is the error -32603 on `initialize`.

### The Monitor

`hsmc monitor DIAGRAM` relays the serial port of a board running the program of
the diagram, an `observed` session: the port is `port` of the diagram or the
one board of the platform found by its USB ids (as the upload by make finds
it; where there is no sysfs, on Windows and macOS, from the list of pyserial), else the one USB serial converter; the speed is `baud` of its `serial`
(`CGML_COMPONENT serial`) or the default, 115200.

| The editor | The monitor | The board |
|---|---|---|
| `initialize` | replies `{kind: observed, events: <the signals of sm.h>}`, opens the port, sends `?` | prints the build line |
| `event {name}` | writes the name as a line | dispatches the event |
| `shutdown` | closes the port, replies `{}` | |

The first `state` is `running` with the port and its speed in `text`. Every line
of the board is a `line` (session protocol 2) or a `log`; a lost port, or one
that cannot be opened, is `state finished` with the reason in a `log`. The
Arduino Uno resets when the port opens and prints the build line by itself; `?`
asks the micro:bit, which does not. `initialize` is refused (the error -32603)
for a platform without a board (the console), a program without the serial
port and without pyserial (`python3-serial`), naming the package: the editor
has no condition for a Python module, so the action is not greyed out.

## The New Project

`hsmc-new [--platform PLATFORM] FOLDER NAME` makes:

```
FOLDER/NAME/
  NAME.graphml     the diagram
  .gitignore       `ignore` of the platform: build/, arduino/ (the Uno, the export)
  .git/            when git is found
```

* `NAME` is a folder name: not empty, not `.` or `..`, none of `/ \ : * ? " < > |`
  and no control characters; the program name is made of it as of any diagram
  file name (see `${sketch}`).
* `FOLDER` is created when missing; `FOLDER/NAME` may exist only as an empty
  folder. A name refused or taken fails with one line, nothing written.
* `PLATFORM` is one of the platforms found (see The Platform).
* `git init` runs when `git` is found; without it, or when it fails, a notice
  is printed and the project stays without a repository. Nothing is committed.

The diagram, CyberiadaML-GraphML 1.0 with its geometry, written by the
CyberiadaML module hsmd reads with:

| Element | Content |
|---|---|
| the state machine | named `NAME` |
| `CGML_META` | `standardVersion/ 1.0`, `platform/ PLATFORM`, `platformLanguage/ C` |
| the formal comment `Global Initialization` | empty: a space, as CyberiadaML reads no comment without a text (see `COMMENTS.md`) |
| the initial pseudostate | its transition, without an action, to the state |
| the state `State` | empty |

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
  "components": {"clock": {}, "console": {}, "serial": {"inputEvents": true}}
}
```

* `files` - the platform files copied into every program; `cyb_trace.h` is
  included by `sm.c`;
* `templates` - template file to output file name, the names may use
  `${sketch}`;
* `build`, `upload`, `run`, `session` - the commands, `null` when the platform
  has none; `session` starts the program in its session mode (see The
  Session);
  they may use `${dir}` (the program directory), `${sketch}`, `${port}` and
  `${fqbn}`;
* `toolchains` - instead of `build` and `upload`: the alternative toolchains,
  below;
* `arduino` - an Arduino board: `board` (its name in the IDE), `fqbn` (the
  arduino-cli board) and `usb` (the `vid:pid` of the board's USB interface);
  it enables the Arduino libraries, the upload port detection and the export;
* `drive` - a board uploaded by a copy to its USB drive: `label` (the volume
  label), `marker` (a file of the drive), `file` (the program file, may use
  `${sketch}`), `usb` (the `vid:pid` of the interface chip); see The micro:bit
  Drive;
* `display` - a LED matrix whose texts the generator checks: `glyphs` (the
  font file of the platform), `pictures` and `texts` (the functions whose
  string literal arguments are pictures and texts); see The Diagrams;
* `runEnd` - the text added after the `--input` file of `--run` and sent at the
  stop of a session (the EOT of an emulator); `--realtime` is refused for such
  a platform;
* `runOn` - the platform whose program runs the diagrams of a platform without
  a `run` command (Arduino Uno: `LinuxConsole`);
* `components` - the components of the platform HAL, as below;
* `drivers` - the part drivers of the platform (see The Part Drivers);
* `instances` - the built-in instances of the board: the id, `type` (the
  driver) and the values of its parameters (`buttonA`: `button` on P5);
* `board` - the board element of the element library of CyberiadaPro:
  `element` (its id), `builtins` (its internal hardware to the modules and the built-in instances,
  `{"usbSerial": "serial", "led13": "led13"}`; the hardware CyberiadaPro lets add to the
  board), `pins` (a number of the HAL that differs from
  the element's);
* `types` - the bits of the C types for the checks of CyberiadaPro
  (`{"int": 16, "long": 32, "pointer": 16}`);
* `ignore` - the folders the tools write beside a diagram, the lines of `.gitignore` of
  a new project, of `hsmc-new` and of CyberiadaPro; `["build/"]` by default.
* `names` - the identifiers of the HAL headers the code of a diagram may use beside the
  methods, the instances and the constants: the macros, the variables, the types; a name, or a
  prefix ending with `*` (`"CYB_*"`) or a suffix starting with it (`"*_SIG"`). CyberiadaPro tells a
  name of the code that nothing declares (PROG-6) and takes these as declared; the generator does
  not read them.

### The Toolchains

```json
"toolchains": [
  {"id": "arduino-cli",
   "requires": ["arduino-cli"],
   "probe": {"argv": ["arduino-cli", "core", "list"], "output": "arduino:avr"},
   "install": {"linux": "the arduino-cli of arduino.cc, then: arduino-cli core install arduino:avr",
               "windows": "the arduino-cli of arduino.cc (the .msi), then: ..."},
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
* `install` - the hint printed when the toolchain is missing: a text, or a text by
  system (`linux`, `windows`, `macos`), none for a system the toolchain is not made for;
* `runRequires`, `runInstall` - the programs `--run` and the session need
  beyond the build (`qemu-system-arm`) and the hint printed when one is
  missing, as `install`;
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

### The micro:bit Makefile

`make` builds `build/<sketch>.hex` (and `.elf`, `.map`) with
`arm-none-eabi-gcc -mcpu=cortex-m0 -mthumb -Os`, newlib-nano, the platform
startup and `nrf51.ld`; the C files with `-std=c11 -Wall -Wextra`, the C++ files
with `-fno-exceptions -fno-rtti`; unused sections are dropped. The flash and
the RAM used are printed; a program whose data leaves no room for the stack
(`CYB_STACK_SIZE`, 2 KB) fails to link.

| Target | Does |
|---|---|
| `make` | the board program |
| `make TRACE=1` | the board program with the trace on the serial port |
| `make emulator` | `build-emu/<sketch>.hex`: the emulator build |
| `make run` | the emulator build in `qemu-system-arm -M microbit`, the terminal as its serial port |
| `make run SESSION=1` | the emulator build in its session mode (`build-session/`) for `hsmc session` |
| `make upload DRIVE=<dir>` | copies `build/<sketch>.hex` to the drive, syncs |
| `make clean` | removes `build/` and `build-emu/` |

`CROSS` (`arm-none-eabi-`) and `QEMU` (`qemu-system-arm`) name the tools.

### The micro:bit Drive

```json
"drive": {"label": "MICROBIT", "marker": "DETAILS.TXT", "file": "${sketch}.hex",
          "usb": ["0d28:0204"]}
```

Without `--port` the drive is found:

1. the mounted file systems (`/proc/self/mounts`) whose directory holds the
   `marker` and is named after the `label` or is the mount of
   `/dev/disk/by-label/<label>`;
2. none: `/dev/disk/by-label/<label>` is mounted by `udisksctl mount -b`
   (no root in a desktop session);
3. none or several: an error naming the drives found, or telling to connect
   the board.

Without `/proc/self/mounts` the drive is the one that holds the `marker`: on macOS of the
volumes `/Volumes/<label>`, on Windows of the drives `D:` to `Z:`.

The upload command copies the file; then `hsmc-build` waits up to 20 s for
the drive to come back without the file (the board took it), at the same
place or another mount of the label: a `FAIL.TXT` on it is an error with its
text, a drive not back is a warning.

## The HAL Description

The project describes its HAL in `hal/<platform>.json` of the project
directory; a project without the file uses the platform HAL only.

```json
{
  "platform": "ArduinoUno",
  "components": {
    "alarm": {
      "importFiles": ["alarm.h"],
      "buildFiles": ["include/alarm.h", "ArduinoUno/alarm.cpp"],
      "initializationFunction": "alarm_init",
      "loopActions": ["alarm_scan"],
      "signals": {"ALARM": {"description": "the time of the alarm has come"}},
      "methods": {"seconds": {"returns": "long", "call": "alarm_seconds()"}},
      "parameters": {"alarmHour": {"macro": "ALARM_HOUR", "type": "int", "default": 7,
                                   "description": "the hour of the alarm"}},
      "libraries": ["RTClib"]
    }
  },
  "drivers": {"speaker": {"...": "see The Part Drivers"}}
}
```

The fields of a component, all optional:

* `importFiles` - the headers `sm.c` and the entry file include;
* `buildFiles` - the files copied into the program, relative to the JSON file;
  the copies are flat, two files of one name are an error;
* `initializationFunction` - called once, before `sm_init()`;
* `loopActions` - called in every pass of the loop, in this order;
* `signals` - the events the component dispatches, C identifiers, unique
  among all components; the value may carry a `description` and a `pin`, the number of the pin the
  event is of: a trigger refuses the diagram when the pin is a port of the board;
* `methods` - the methods of the object of the component, by their names: `returns`,
  `parameters` and `call` as of a driver (see The Part Drivers), without placeholders; the
  diagram calls `<component>.<method>(...)`, `alarm.seconds()` is `alarm_seconds()`. A method
  without `call` is a C function the diagram calls by its name, for the editors only;
* `libraries` - the Arduino libraries the sources need, by their names;
  `hsmc-build` checks them with `arduino-cli lib list` for the toolchain
  `arduino-cli` and finds them on disk for `make` and the export;
* `inputEvents` - `true` when the component reads lines and dispatches the
  events of the program by their names (a serial port; the console's is its standard
  input and output); the events
  typed in that no component raises are listed in `events/` of its declaration
  (see The Components of a Diagram);
* `optional` - `true` when the component is in the program only if the program
  uses it: the diagram names its object, one of its signals or a C function of its
  methods (the events, the actions, the guards, the `Global Initialization` and `Loop`
  comments: `serial.print()`, `hal_print()`), or the files of the `Init Scripts` comment or of
  the components that are not optional name a C function of its methods. A component left
  out adds no
  file, call, header or signal; its library is not needed;
* `parameters` - the compile-time parameters of the component, set by the
  diagram (see The Components of a Diagram), by their names:
  * `macro` - the C name `cyb_config.h` defines, unique among all components;
  * `type` - the C type of the value, or the list of its values (the `type`
    of a lapki-compiler parameter); an integer literal of an `unsigned`,
    `long`, `unsigned long` parameter gets the suffix `U`, `L`, `UL`;
  * `default` - the value when the diagram sets none: a number, or C text;
  * `optional` - `true`: without a value and a default no macro is written
    (the source keeps its own `#ifndef` default); a parameter with neither
    and not optional must be set by the diagram;
  * `name`, `description` - for the documentation and the editors.

A project HAL may have `drivers` too (see The Part Drivers): a part type the
platform lacks, as the speaker of hsm-box.

The C functions the calls name (`hal_print_int()`, `cyb_button_pressed()`) are the C of the
HAL: the drivers, the components and the files of `Init Scripts` are written on it. A diagram
may call them too; the editors and the tables of The Platform HAL show the objects.

The lapki-compiler fields `constructorParameters`, `variables`, `singletone`,
`img`, `name`, `description` are accepted and ignored; other fields give a
warning. `platform` of a project file must name the platform it is used for.
The platform components come first, then the project components, each in the
order of its file. A project component may have the name of a platform
component: both are in the program by their rules, a `CGML_COMPONENT` of the
name sets the project one, their methods make one object (a method of both is the
project one's).

## The Components of a Diagram

A formal comment `CGML_COMPONENT <id>` of the machine (PNST 1044, 10.3) declares a module, an
instance of a part, the constants or the aliases of the events:

```
CGML_COMPONENT serial         a module of the HAL: the id is its type, its parameters set
type/ serial                  cyb_config.h  #define CYB_SERIAL_BAUD 9600UL     /* baud */
baud/ 9600

CGML_COMPONENT ok             an instance of the driver button: its id, its parameters
type/ button                  cyb_parts.c   {.pin = 7, ..., .CLICK = ok_CLICK_SIG, ...}
name/ Кнопка запуска игры     the events ok.CLICK, ok.LONG ...; the methods ok.pressed()
pin/ 7

CGML_COMPONENT blink          a timer part (a driver without an element): blink.every(500),
type/ timer                   blink.stop(); the event blink.ELAPSED

CGML_COMPONENT constants      the constants of the program, any C identifiers
type/ constants               cyb_config.h  #define K_UV_DEFAULT 4883L
K_UV_DEFAULT/ 4883L

CGML_COMPONENT aliases        the program's own names of the events: a trigger START is ok.CLICK
type/ aliases
START/ ok.CLICK
MEASURE/ timer.ELAPSED

CGML_COMPONENT serial         the events typed in: sm.h  START_SIG, STOP_SIG
type/ serial
events/ START STOP
```

* a module (a component of the HAL descriptions): its id is its type, one declaration a
  machine, its parameters as in The HAL Description;
* an instance: `type/` names a driver of the target (see The Part Drivers); the id is a C
  identifier, unique among the declarations; `name/` is its title, written in the comments of
  the generated files; the other records set the parameters of the driver. A built-in
  instance of the platform (`instances`) is in a program that uses it (its id in the code or
  its event a trigger) or declares it: its declaration sets its other parameters, not those
  the platform gives;
* `constants`: every other record `<NAME>/ <value>` defines `NAME`, a C identifier, as the
  value; the sync of CyberiadaPro writes them from the data description;
* `aliases`: every other record `<ALIAS>/ <event>` names an event of the program, one a component
  raises or one of `events/`, not another alias (see Aliases);
* `events/` of a module with `inputEvents` lists the events typed in, the names separated by
  spaces or commas: each a C identifier no component and no driver raises; a listed event no
  transition waits for is a warning. Any other event of a trigger is refused (see The
  Diagrams);
* a value is C text of one line: an integer literal gets the suffix of the type, a single
  literal, name or string is written as it is, any other text in parentheses
  (`(F_CPU / 1000)`); a value of a list type must be one of the list;
* a declared module is in the program, even an `optional` one its diagram does not use; a
  module not declared is in the program as before, with its defaults;
* `priority`, `shared` (the parameters of other applications of hsmd) are ignored with a
  warning.

The components are those of the target: `platform/` of the diagram, when the
program is built for it or for its `runOn` platform, else the platform of the
build (`--platform` naming another). Built for the `runOn` platform, the
program has the parameters its modules declare, with the values of the
diagram (a module of the same name and of the same HAL, the platform or the
project); the others are left out. The instances keep their parameters: the
console has the drivers of the Arduino Uno. The events of `events/` are read there by the
module with `inputEvents` of that platform (the serial port of the console).

Refused, the component comment named as the element:

| Message | When |
|---|---|
| `'<type>' is neither a component nor a driver of <target>` | no module and no driver of the type on the target |
| `the component '<id>' has the type '<type>': the identifier is the type` | a module declared under another id (`CGML_COMPONENT btn` with `type/ serial`) |
| `'<id>' is not a C identifier` | the id of an instance or the name of a constant |
| `'<id>' is the name of a module of <target>` | an instance named as a module (`CGML_COMPONENT clock` with `type/ timer`) |
| `'<id>' is declared twice` | two declarations of one id |
| `'<id>' reads no events: events/ of <modules>` | `events/` of a module without `inputEvents` |
| `'<id>': the event '<name>' is not a C identifier` | a listed event |
| `'<id>': the event '<name>' is raised by <component>` | a listed event of a component or a driver |
| `'<id>': the event '<name>' is listed twice` | in one list or two |
| `'aliases': '<alias>' is not a C identifier` | `go.NOW/ ok.CLICK` |
| `'aliases': '<alias>' is an event of <component>` | an event of a module of the target, in the program or not (`TIME_TICK_1S`) |
| `'aliases': '<alias>' is listed in events/ of '<id>'` | an event typed in |
| `'aliases': the event name '<alias>' is reserved` | `ANY`, `UNKNOWN`, `SM_LAST` |
| `'aliases': <alias> takes one event` | an empty value, several names or lines |
| `'aliases': <alias> is the alias of an alias, '<event>'` | an alias names an event only |
| `'<id>' has no parameter '<name>' on <target>` | an unknown name |
| `'<id>': <name> is '<value>', not one of <values>` | a value off the list |
| `'<id>': <name> takes one line` | an empty value or several lines |
| `'<id>' needs the parameter '<name>'` | no value, no default, not optional |
| `'<id>': <name> is given by the platform` | a declaration of a built-in instance sets a parameter of `instances` |
| `'<a>' and '<b>' have the same <name> <value>` | two instances of one value of a parameter the driver does not mark `shared` (a pin) |

### Aliases

`CGML_COMPONENT aliases` gives the events names of the task: the triggers of one program say the
same on every board, the part behind a name changes in one line.

```
 trigger START ──► aliases: START/ ok.CLICK ──► ok.CLICK ──► ok_CLICK_SIG
                   (an Uno)                                   the signals, the handlers, the
                   START/ buttonA.CLICK                       trace: as without the alias
                   (a micro:bit)
```

* The event takes the place of the alias while the triggers are read, so a trigger `START` and a
  trigger `ok.CLICK` of one state are two transitions of one event, tried in the document order
  (see The Diagrams). `sm.h` has no signal of an alias, and the trace prints the event
  (`EVENT timer.ELAPSED`).
* Several aliases may name one event. A part or a module only an unused alias names is not brought
  into the program.
* An alias is a name of triggers and of the input: `sm_signal_by_name()` finds it, a session
  offers the aliases after the events. The names are a table of `sm.c`, in the RAM of an Arduino Uno
  as those of the events, so a program with the serial port keeps a few bytes per alias; without a
  module reading the input the linker drops it.
* `TIMER_ELAPSED` (see Changes from 0.14) is free to be an alias. No alias is made by itself, for
  the only timer neither: a second timer would break the triggers.

## The Part Drivers

A driver is the code of a part type on a platform; the instances of a diagram are the parts. The parts
are of two levels, and a program may use both:

```
 the diagram     fan.on()   ok.CLICK                 heater.write(512)   in15.read()   door.FALL
                      |                                   |
 DEVICES         button, led, lcd1602-i2c            PORTS: digital-in, digital-out, analog-in, pwm-out,
                 what is connected: an element            pin: a pin of the board itself
                 of the architecture                      |
                      |                                   |
 platforms/common     +---------------> hal_pin_write, hal_pin_read, hal_pin_pull,
 (one code)                             hal_pin_analog_read, hal_pin_analog_write
 platforms/<P>                          cyb_pins.c: the pins, the ADC, the PWM of the platform
```

* The code of a level is written over the one below it, so a new platform brings `cyb_pins.c` and has the
  devices and the ports. The one code for all of them is in `platforms/common`, named by `buildFiles` as
  `../common/cyb_led.c`; a device over a library of the platform (`lcd1602-i2c`) stays in its folder.
* The services of the board (`clock`, `serial`, `display`, `radio`) and the `timer` parts belong to neither
  level.
* A simulated platform defines `CYB_SIMULATED` in its `cyb_pins.h`: a device reads its level from the
  `@<id>` lines. The console defines `CYB_CONSOLE` too: a device tells its own line (`LED ledRed 1`), a
  port the one of its pin (`PIN 4 1`).

Its type is the id of the element in the element library of CyberiadaPro (`button`, `led`,
`pin`, `lcd1602-i2c`). The platform has its drivers in `drivers`, a project HAL may add its
own.

```json
"drivers": {
  "button": {
    "importFiles": ["cyb_button.h"],
    "buildFiles": ["../common/cyb_button.h", "../common/cyb_button.c"],
    "config": "CybButtonConfig",
    "state": "CybButtonState",
    "initializationFunction": "cyb_button_init",
    "loopActions": ["cyb_button_scan"],
    "input": "cyb_button_input",
    "parameters": {"pin": {"type": "int", "port": "1"},
                   "longMs": {"type": "unsigned long", "default": 1500},
                   "stableMs": {"type": "unsigned long", "default": 20},
                   "activeHigh": {"type": [0, 1], "default": 0,
                                  "wiring": [{"ground": "2", "value": 0},
                                             {"power": "2", "value": 1}]}},
    "events": {"DOWN": {}, "UP": {}, "CLICK": {}, "LONG": {}},
    "methods": {"pressed": {"returns": "int", "call": "cyb_button_pressed(${index})"}}
  }
}
```

* `importFiles`, `buildFiles`, `initializationFunction`, `loopActions`, `libraries` - as of a
  module, for the driver as a whole: called once, for all its instances; a driver without an
  instance in the program adds nothing;
* `config` - the C structure of an instance, declared by the driver's header, its fields
  named as the parameters and the events; the generator fills one for every instance; a
  driver without it (`pin`) has no table;
* `state` - the C structure of the run-time data of an instance (the debounce of a button,
  the rows of a display); the generator writes the array `cyb_<type>_state[]`, zeroed;
* `input` - a console or an emulator: the function `(unsigned index, long value)` the line
  `@<id> <value>` calls for an instance (a button pressed or released);
* `parameters` - as of a module, per instance, without `macro`; `port` - the port of the
  element whose board pin gives the value (the sync of CyberiadaPro), or the list of the ports the
  pin may be on, the first connected one taken (`["anode", "cathode"]`); `wiring` - the value the
  wiring gives, below; `shared` - several
  instances may have one value (the pins of an I2C bus);
* `events` - the events of an instance, in capitals, raised as `<id>.<EVENT>`;
* `software` - `true` for a part that is no element of the architecture (`timer`, the ports of the
  board): CyberiadaPro shows its instances on the board and syncs them both ways;
* `capability` of a parameter - the parameter is a pin of the board itself, one with the
  capability (`digital`, `analog`, `pwm`, `touch`): the driver is a port of the board (see The Ports of the
  Board); hsmc reads the number of the pin as of any parameter;
* `limit` - the most instances a program may have (the 3 PWM channels of the micro:bit), one more is
  refused: `'<type>' has at most <n> instances on <target>: <ids>`;
* `limitGroup` - a name: the instances of all the drivers of the group count together, against the `limit`
  of each (the PWM outputs and the servos): `'<type>', '<type>' have at most <n> instances together on
  <target>: <ids>`;
* `settings` - the parameters of the modules that hold for every instance (`["pins.pwmPeriodUs"]`),
  shown by CyberiadaPro with an instance;
* `methods` - the functions of an instance: `returns` (`void` by default), `parameters` (as
  of a module's methods, their names the arguments), `call` - the C call, `${index}` the index
  of the instance in its table, `${<parameter>}` the value of its parameter.

`wiring` is a list of rows, each with a `value` of the parameter and its conditions: `pin`,
`power` or `ground` with the port of the element that is on a board pin, on a supply or on the
ground, directly or behind a resistor. The first row whose every condition holds gives the value;
when none does, the parameter keeps the line of the diagram or its default:

```json
"led": {"parameters": {"pin": {"type": "int", "port": ["anode", "cathode"]},
                       "activeLow": {"type": [0, 1], "default": 0,
                                     "wiring": [{"pin": "anode", "value": 0},
                                                {"pin": "cathode", "value": 1}]}}}
```

The generator reads the diagram only: `port` and `wiring` are for CyberiadaPro, which writes the
values into the diagram. hsmc checks their form: a port is a name, a row has a `value` of the type of
the parameter and at least one condition, else the description is refused.

The code generated for the instances `ok` (`button`) and `in15` (`pin`):

```c
/* cyb_parts.c */
const CybButtonConfig cyb_button_config[] = {
    {.pin = 7, .longMs = 1500UL, .stableMs = 20UL, .activeHigh = 0,  /* ok: Кнопка запуска игры */
     .DOWN = ok_DOWN_SIG, .UP = ok_UP_SIG, .CLICK = ok_CLICK_SIG, .LONG = ok_LONG_SIG}};
CybButtonState cyb_button_state[1];
const char *const cyb_button_ids[] = {"ok"};
const unsigned cyb_button_count = 1;

/* cyb_parts.h, included by sm.c */
static inline int ok_pressed(void) { return cyb_button_pressed(0); }
static const struct { int (*pressed)(void); } ok = {ok_pressed};
static inline int in15_analog_read(void) { return hal_pin_analog_read(15); }
static const struct { int (*read)(void); /* ... */ int (*analog_read)(void); } in15 = {/* ... */};
static inline unsigned long clock_now(void) { return hal_time(); }
static const struct { unsigned long (*now)(void); } clock = {clock_now};
```

* the driver reads `cyb_<type>_config[]`, `cyb_<type>_state[]` and `cyb_<type>_count` (`-` of
  the type as `_`), `cyb_<type>_ids[]` for its outputs (`LED ledRed 1`), and raises the events
  by the signals of the fields; `cyb_parts.c` has `cyb_parts_input(name, value)` for the `@`
  lines of a console, 0 for a name of no instance with `input`;
* the calls of the instances count as uses of the modules they name: a program with a `pin`
  instance has the module `pins`;
* a module of the program with a method of `call` has its object too, named as the module
  (`clock` above); an instance is not named as a module of the target;
* an action calls a method as written: `ok.pressed()`, `in15.analog_read()`; the object of an
  instance holds the generated functions, the compiler calls them directly and keeps no
  object (gcc `-O2`); every instance of the program has its object, so a component of the
  project calls the parts too (the `errors` module of hsm-box lights `ledRed`).

The drivers of the platforms:

| Driver | Parameters | Events | Methods | Platforms |
|---|---|---|---|---|
| `button` | `pin` (port `1`), `longMs` (1500), `stableMs` (20), `activeHigh` (0; 1 with the port `2` on a supply) | `DOWN`, `UP`, `CLICK` (released, not long), `LONG` (once while held `longMs`, no click follows) | `pressed()` | all |
| `led` | `pin` (port `anode` or `cathode`), `activeLow` (0; 1 with the cathode on the pin) | | `on()`, `off()`, `toggle()`, `set(value)` | all |
| `pin` | `pin` (port `1`) | | `read()`, `write(value)`, `pull(mode)`, `analog_read()`, `analog_write(value)` | all |
| `lcd1602-i2c` | `address` (`0x27`, `0x3F`) | | `clear()`, `print(row, col, text)`, `fixed(row, col, width, value, decimals)`, `flush()`, `backlight(on)` | ArduinoUno, LinuxConsole |
| `timer` (`software`) | | `ELAPSED` | `start(ms)`, `every(ms)`, `stop()`, `left()` (see Timer Parts) | all |
| `digital-in` (`software`) | `pin` (`digital`), `pull` (`CYB_PULL_NONE`), `stableMs` (20) | `RISE`, `FALL`, `CHANGED` | `read()` | all |
| `digital-out` (`software`) | `pin` (`digital`) | | `high()`, `low()`, `toggle()`, `write(value)` | all |
| `analog-in` (`software`) | `pin` (`analog`) | | `read()`: 0..1023 of the reference | all |
| `pwm-out` (`software`) | `pin` (`pwm`) | | `write(value)`: the duty, 0..1023 | all |
| `touch-in` (`software`) | `pin` (`touch`), `stableMs` (20) | `DOWN`, `UP` | `touched()` | MicrobitV1, LinuxConsole |
| `tone-out` (`software`) | `pin` (`digital`) | `DONE` | `play(hz, ms)`, `stop()` | MicrobitV1, LinuxConsole |
| `servo-out` (`software`) | `pin` (`pwm`) | | `angle(degrees)`, 0..180 | MicrobitV1, LinuxConsole |

### The Ports of the Board

A port is a pin of the board used by the program with no device behind it known to the platform: the
input of a divider, the gate of a motor. It is a part of one use, as `DigitalIn`, `DigitalOut`,
`AnalogIn` and `PWM` of a Lapki platform:

```
CGML_COMPONENT in15           CGML_COMPONENT motor          CGML_COMPONENT door
type/ analog-in               type/ pwm-out                 type/ digital-in
pin/ 15                       pin/ 9                        pin/ 4     pull/ CYB_PULL_UP
in15.read()                   motor.write(512)  50 %        door.FALL, door.read()
```

* The list of `pin` has the pins of the capability alone, so a wrong one refuses the diagram
  (`'motor': pin is '7', not one of ...`) where `pin` gave -1 at run time.
* Two ports on one pin refuse the diagram, as two devices do. A device and a port on one pin are a
  warning: `'lamp' and 'glow' use one pin 9`. The last call decides what the pin does (`lamp.on()`,
  `glow.write(300)`).
* `digital-in` raises `RISE` or `FALL`, then `CHANGED`, when a new level has held `stableMs` (0: at the next
  pass of the loop); the level at the start raises nothing. `read()` is the level of the pin now. The
  Uno has no `CYB_PULL_DOWN`: its list is `CYB_PULL_NONE`, `CYB_PULL_UP`.
* `digital-out` is an output from its first call; `write(value)` takes 0 or 1; `toggle()` starts from 0.
* The period of `pwm-out` is the platform's:

| Platform | Pins | Period |
|---|---|---|
| ArduinoUno | 3, 5, 6, 9, 10, 11 | fixed by the Arduino core: about 490 Hz, 980 Hz on 5 and 6 |
| MicrobitV1 | every pin of the edge connector but the supplies, `limit` 3 | `pins.pwmPeriodUs`, one for all the outputs and the servos, 20000 us |
| LinuxConsole | any | none: a line `PWM <pin> <value>` |

* A console and the emulator read the levels of `digital-in` from the `@` lines (`@door 1`, or
  `@PIN 4 1`), the values of `analog-in` from `@ANALOG 15 300`.
* The driver `pin` stays: every method on one pin, with no use told. The pins module keeps the use by
  number.

#### The Pad, the Tone and the Servo

Three more ports, of the micro:bit and the console:

```
 bit · BBC micro:bit v1                       the program
 P0 · pad     touch-in   (P0-P2)              pad.DOWN, pad.UP, pad.touched()
 P1 · sound   tone-out   (any digital pin)    sound.play(440, 200), sound.stop(), sound.DONE
 P2 · arm     servo-out  (any PWM pin)        arm.angle(90)
                  |
                  v   the C of the HAL: hal_pin_touched(), cyb_pins_tone(), hal_pin_servo()
```

* `touch-in` raises `DOWN` when the pad has been touched together with GND for `stableMs`, `UP` when released;
  `touched()` is that state. The capability `touch` is of P0, P1 and P2.
* `tone-out` plays a square wave, one at a time (`limit` 1): `DONE` after `ms`, none for `ms` 0 (until
  stopped), after `stop()` or a tone started before the end. `play(0, ms)` stops. The PWM and the servos
  of the micro:bit pause while it sounds.
* `servo-out` holds a pulse of 0.5-2.5 ms for 0-180 degrees. It takes a PWM channel: `pwm-out` and
  `servo-out` of the micro:bit have one `limitGroup`, 3 parts together.
* The events of the pins module stay for a program that names no part: `TONE_DONE` ends a tone of
  `pins.tone()`, `sound.DONE` one of the part. `PIN0_DOWN` of a pad that is a port refuses the diagram,
  naming the events of the port: it would never come.
* The input: `@pad 1`, `@pad 0` or `@TOUCH <pin> 1`; the output: the lines `TONE`, `SERVO` of The Emulator
  Build, on the console too. The console ends a tone at the pass after its time, as it reads the levels.

A button is wired to the ground with the internal pull-up, or with `activeHigh/ 1` to the
supply with an external pull-down (hsm-box); a level counts when it has held `stableMs`, so a
button held at the start is down after that time; on a release `UP` comes first, then
`CLICK`. The pins module keeps the use by number (`pins.analog_read(0)`).

The display `lcd1602-i2c` (the LCD_I2C library on the Uno) keeps the text of its 2 rows of 16
characters: `print` writes from the column, the rest of the text cut; `fixed` writes
`value / 10^decimals` right-aligned in a field of `width` (`fixed(0, 2, 6, 1563, 3)` gives
` 1.563`), a number that does not fit as `#`; `clear` blanks the rows. The changed rows are
shown once a pass of the loop, so a screen drawn by several calls shows at once; `flush`
shows them now, before an action that blocks (a melody).

The built-in instances (`instances` of the platform), in a program that uses them: Arduino
Uno `led13` (`led`, pin 13); micro:bit `buttonA` (`button`, P5) and `buttonB` (`button`, P11).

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
| `cyb_config.h` | the parameters of the components of the program, the constants, the build |
| `cyb_parts.h`, `cyb_parts.c` | the instances: the configurations of the drivers; the objects of the instances and of the modules |
| the platform `files`, the `buildFiles` | the HAL |
| the template outputs | the entry file, the build files of the toolchains |

`cyb_config.h`, includable from C and C++: a `#define` of every parameter
of the components in the program, in their order, with the name of the
parameter in a comment; written even when there is none. `sm.c` includes it
first, the platform headers with parameters include it before their
`#ifndef` defaults, a project source includes it to read its parameters.

`sm.h`, includable from C and C++:

* `enum SmSignal { <NAME>_SIG = CYB_USER_SIG, ..., SM_LAST_SIG }` - the
  component signals in the component order, then the events of the instances
  (`ok.CLICK` as `ok_CLICK_SIG`) in the order of the declarations and of the
  driver's events, then the events of `events/`, in the order of the declarations;
* `extern CybHsm the_sm` - the machine, for `SIGNAL_DISPATCH(&the_sm, sig)`;
* `extern int the_sm_finished` - set when the machine reaches a final state
  of the top level or a terminate pseudostate;
* `void sm_init(void)` - constructs the machine and takes its initial
  transition;
* `void sm_loop(void)` - the `Loop` comment of the diagram (empty without it);
* `const char *sm_signal_name(CybSignal sig)` - the event name (`ok.CLICK`),
  `NULL` for an unknown signal;
* `CybSignal sm_signal_by_name(const char *name)` - of the name of an event or of an alias,
  `CYB_EMPTY_SIG` for an unknown one;
* `int sm_signal_used(CybSignal sig)` - 1 when the machine has a transition
  of the signal.

`sm.c` starts with a comment naming the diagram, the machine, the platform and
the version of the generator; it carries no copyright of its own. Its handler
functions are `static`: `state_<Name>`, `choice_<Container>`,
`initial_<Container>`, the names transliterated to ASCII, `_2`, `_3` added on
a collision. Every block of the diagram is preceded by
`#line 1 "<diagram>#<element id>.<block>"` (`entry`, `exit`, `guard`,
`action`) and followed by the `#line` of `sm.c`.

`CYB_BUILD` of `cyb_config.h` is the build: `"<diagram> <commit>"`, the path
of the diagram from its project (the folder of the nearest `CYBERIADA.md` in
the work tree, else the top of the work tree) and the commit `git rev-parse
HEAD`, followed by `+` when a tracked file of the project differs from it or
the diagram is not tracked; `"<file name> unknown"` outside git. The serial
module prints `# cyberiada <CYB_BUILD>` after its initialization and on the
input line `?`, so a recording knows the program it reads. The console and the
micro:bit emulator print it on `?` only: the output of a scenario stays the
same from commit to commit. The Arduino Uno prints it from the flash.

## The Platform HAL

### Parameters

The parameters of the platform components (see The Components of a Diagram),
the same name for the same meaning on every platform:

| Platform | Component | Parameter | Macro | Type | Default | Meaning |
|---|---|---|---|---|---|---|
| all | `clock` | `tickMs` | `CYB_TICK_MS` | unsigned long | 100 | the period of `TIME_TICK`, ms |
| `ArduinoUno` | `serial` | `baud` | `CYB_SERIAL_BAUD` | unsigned long | 115200 | the speed of the port, baud |
| `MicrobitV1` | `display` | `scrollMs` | `CYB_SCROLL_MS` | unsigned long | 120 | the default step of a scroll, ms |
| `MicrobitV1` | `display` | `scrollSize` | `CYB_SCROLL_SIZE` | unsigned | 64 | the bytes of a scrolled text with its end |
| `MicrobitV1` | `pins` | `pwmPeriodUs` | `CYB_PWM_PERIOD_US` | unsigned long | 20000 | the period of the PWM and the servos, us |
| `MicrobitV1` | `motion` | `periodMs` | `CYB_MOTION_PERIOD_MS` | unsigned long | 20 | the period of the samples, ms |
| `MicrobitV1` | `motion` | `compassSpanNt` | `CYB_COMPASS_SPAN_NT` | long | 30000 | the span of every axis of the magnetometer before the heading, nT |
| `MicrobitV1` | `radio` | `group` | `CYB_RADIO_GROUP` | int | 0 | the group at the start, 0..255 |
| `MicrobitV1` | `radio` | `power` | `CYB_RADIO_POWER` | 0..7 | 6 | the power at the start, -30 to +4 dBm |
| `MicrobitV1` | `radio` | `queue` | `CYB_RADIO_QUEUE` | unsigned | 4 | the packets waiting for the loop |

### Clock Module

All platforms, `cyb_clock.h`.

* `cyb_clock_init()` - the initialization function;
* `cyb_clock_update()` - the loop action: dispatches the due events;
* `clock.now()` - the milliseconds since the start of the program.

Events, in this order when several fall due together:

* `TIME_TICK` - every `CYB_TICK_MS` (100) ms;
* `TIME_TICK_1S`, `TIME_TICK_1M`, `TIME_TICK_1H` - every second, minute, hour;
* `<id>.ELAPSED` of the timer parts, in the order of their declarations.

A pass of the loop dispatches an event once, a late one in the next pass: the periods keep
their phase. The micro:bit counts the milliseconds of TIMER0; `unsigned long` wraps after
49 days, the periods survive the wrap. Its emulator build has the virtual clock
of the Linux console.

The Linux module adds `cyb_clock_advance(unsigned long ms)`, which moves the
virtual clock and dispatches every event falling due on the way, in the time
order, and `cyb_clock_realtime(int on)`, which switches to the wall clock. It
traces the time events the machine uses before dispatching them and
dispatches nothing after the machine has finished.

### Timer Parts

The driver `timer` of every platform, `cyb_timer.h`: a part with no element (`software`), as
many as the program declares, as the `Timer` of a Lapki platform.

```
CGML_COMPONENT blink          blink.every(500)    blink.ELAPSED every 500 ms
type/ timer                   blink.start(3000)   blink.ELAPSED once, 3 s later
```

| Method | Does |
|---|---|
| `start(unsigned long ms)` | `ELAPSED` once, `ms` later; restarts a running timer |
| `every(unsigned long ms)` | `ELAPSED` every `ms`, the first `ms` later; 0 is `start(0)` |
| `stop()` | no `ELAPSED` until started again |
| `left()` | the milliseconds to the next `ELAPSED`, 0 when stopped |

The driver gives the clock its timers at its initialization (`cyb_clock_attach()`): the
clock dispatches their events with its own, in the time order on the virtual clock.

### Console Module

The Linux console platform, `cyb_console.h`.

* `cyb_console_args(int argc, char **argv)` - `--realtime`: the wall clock and
  a non-blocking input, refused on Windows (the exit status 2); `--session`: the trace for `hsmc session` (below);
* `cyb_console_init()` - the initialization function;
* `cyb_console_update()` - the loop action: reads one line of the standard
  input (blocks on the virtual clock);
* `cyb_console_running()` - 0 after the end of the input.

The input lines:

| Line | Meaning |
|---|---|
| `NAME` | dispatch the event, its name or an alias, echoed as `> NAME` |
| `+N` | advance the virtual clock by N ms, echoed as `> +N` |
| `@<id> 1`, `@<id> 0` | press, release the button instance `<id>` (`@buttonA 1`): the `input` of its driver |
| `@PIN <pin> <level>` | the level `pins.read()` gives (0 at the start) |
| `@ANALOG <pin> <value>` | the value `pins.analog_read()` gives (0 at the start) |
| `?` | prints the build line `# cyberiada <CYB_BUILD>` |
| `# ...`, empty | ignored |

The serial module of the console has `inputEvents`: a diagram lists the events typed in
that no component raises in `events/` of `CGML_COMPONENT serial`, as on the boards (see The
Components of a Diagram). An unknown name prints
`unknown event: NAME` and is skipped, an unknown or malformed `@` line `unknown input: <line>`. With `--session` the lines are not
echoed and `READY <ms>` (the clock) is printed before every read, so the reader
knows the step is over.

The console has the serial and pins modules and the drivers of Arduino Uno
(see The Arduino Uno HAL), so the scenarios of an Uno diagram run on it. The serial
output is the standard output; the pins are 0-31 for both boards, any of them
analog, without the pin map of a board; the buttons take the levels of the `@`
lines on the virtual clock, so a level counts after `+20`. The outputs:

| Line | When |
|---|---|
| `PIN <pin> <level>` | `pins.write()` |
| `PWM <pin> <value>` | `pins.analog_write()` |
| `REF DEFAULT`, `REF INTERNAL` | `pins.analog_reference()` |
| `LED <id> <level>` | a `led` instance changes |
| `LCD <row> \|<16 characters>\|` | a row of the `lcd1602-i2c` instance changes; `LCD <id> <row> ...` when the program has several |

### Trace Header

`cyb_trace.h` of the platform defines the hooks the handlers call:
`CYB_TRACE_ENTER(id, name)` and `CYB_TRACE_EXIT(id, name)` with the identifier
and the name of the state, `CYB_TRACE_FIRE(id)` when a transition is taken (the
transition, the state of an internal one, a choice passed). Arduino Uno defines
them empty, the micro:bit too unless it is built with `TRACE=1` or for the
emulator: then it prints the lines of the console on its serial port. The
Linux console defines `CYB_TRACE_EVENT(name)` for its clock too and prints:

| Line | `--session` | When |
|---|---|---|
| `ENTER <state>` | `ENTER <id>` | a state is entered |
| `EXIT <state>` | `EXIT <id>` | a state is left |
| | `FIRE <id>` | a transition is taken |
| `EVENT <name>` | `EVENT <name>` | a time event the machine uses is dispatched (`TIME_TICK_1S`, `blink.ELAPSED`) |
| `ERROR <text>` | `ERROR <text>` | the dispatcher reported a broken contract: `too deep`, `no true branch` |

## The Arduino Uno HAL

The serial port and the pins of the board, with the methods of the micro:bit
modules, the drivers `button`, `led`, `pin`, `lcd1602-i2c` and the built-in
instance `led13`: a diagram using only the modules and the drivers of both
builds for both boards. The two modules are `optional`: a program has the RAM
and the flash of those its diagram uses (the serial port alone takes about 500
bytes of the 2 KB of RAM).

### Serial Module

`cyb_serial.h`. The USB serial port of the board (`Serial` of the Arduino core,
D0 and D1) at 115200 baud (`baud`), 8N1.

| Method | Does |
|---|---|
| `serial.print(const char *s)` | prints the text |
| `serial.print_int(long v)` | prints the number in decimal |
| `serial.println(const char *s)` | prints the text and a line end |

The input lines are those of the micro:bit: `NAME` dispatches the event
(`ok.CLICK` and an alias too), `?` prints the build line, `#` and empty lines are ignored,
63 characters (the rest cut), an unknown name prints `unknown event: NAME`.
The component has `inputEvents`: a diagram lists the events typed in that no
component raises in `events/` of `CGML_COMPONENT serial`, which brings the serial
port into the program. The output waits while the transmit
buffer of the core (64 bytes) is full.

### Pins Module

`cyb_pins.h`. The pins are the numbers of the Arduino core: D0-D13 are 0-13,
A0-A5 are 14-19; the analog functions take A0-A5 as 0-5 too.

| Method | Does |
|---|---|
| `pins.write(int pin, int value)` | an output, 0 or 1 |
| `pins.read(int pin)` | an input, 0 or 1 |
| `pins.pull(int pin, int pull)` | `CYB_PULL_UP` or `CYB_PULL_NONE` for the input; `CYB_PULL_DOWN` is none: the chip has no pull-down |
| `pins.analog_read(int pin)` | 0..1023 of the reference on A0-A5; -1 on the others |
| `pins.analog_write(int pin, int value)` | PWM 0..1023 on 3, 5, 6, 9, 10, 11; -1 on the others |
| `pins.analog_reference(int ref)` | the reference of the analog inputs: `CYB_REF_DEFAULT` (the supply, 5 V), `CYB_REF_INTERNAL` (1.1 V) |

A pin outside 0-19 is ignored and read as 0. The reference is switched by the
next `pins.analog_read()`; the readings of the following milliseconds are
off while the capacitor of AREF charges.

## The micro:bit HAL

The platform `MicrobitV1`: the BBC micro:bit v1.3 and v1.5 (nRF51822). Its
headers are C; the program owns the chip (no softdevice).

### The Board

`cyb_board.h`, `cyb_board.c`, `cyb_startup.c`, `cyb_syscalls.c`, `cyb_nrf51.h`,
`nrf51.ld` - copied into every program.

* the memory: the flash from 0 (256 KB), the RAM from `0x20000000` (16 KB), the
  stack of 2 KB at its top, the heap of `malloc` between the data and the
  stack;
* the reset: the data copied, the BSS cleared, the 16 MHz crystal started, the
  constructors run, then `main()`;
* `printf`, `puts` and the other output of the C library go to the serial port,
  unbuffered; the input functions read nothing;
* `cyb_nrf51.h` - the registers of the peripherals the HAL uses, in the names
  of the Nordic MDK (`NRF_TIMER0->CC[0]`), with the interrupt numbers; it is not
  the MDK and does not mix with it;
* a hard fault prints `ERROR hard fault` and shows ☹ until the reset; the
  broken contracts of the dispatcher print `ERROR <text>`, as the console.

The peripherals:

| Peripheral | Module | Use |
|---|---|---|
| CLOCK | board | the 16 MHz crystal |
| TIMER0 | clock | the 1 ms tick |
| TIMER1, GPIOTE 0-2, PPI 0-5 | pins | PWM on up to 3 pins, the tone |
| TIMER2 | display | the rows of the matrix |
| UART0 | serial | the USB serial port of the interface chip |
| TWI0 | motion | the motion sensor |
| ADC, TEMP, RNG | pins, sensors, rng | analog input, temperature, random |
| RADIO | radio | the packets |
| RTC0, RTC1, TWI1, SPI, the free PPI channels | - | left to the project HAL |

`main.c` initializes the board and the components, calls `sm_init()` and
repeats the loop actions and `sm_loop()`, waiting for an interrupt between the
passes (the tick comes every millisecond). The loop goes on after the machine
has finished: the display keeps its image. Every wait on a peripheral has a
time limit.

### Serial Module

`cyb_serial.h`. UART0 at 115200 baud, 8N1, TX P0.24, RX P0.25: the USB serial
port of the interface chip (`/dev/ttyACM0`).

| Method | Does |
|---|---|
| `serial.print(const char *s)` | prints the text |
| `serial.print_int(long v)` | prints the number in decimal |
| `serial.println(const char *s)` | prints the text and a line end |

The input is read in lines (CR, LF or CR LF; 63 characters, the rest cut):

| Line | Meaning |
|---|---|
| `NAME` | dispatch the event of `sm.h`; those no component raises are listed in `events/` of `CGML_COMPONENT serial` |
| `?` | prints the build line `# cyberiada <CYB_BUILD>`, printed at the start too |
| `# ...`, empty | ignored |

An unknown name prints `unknown event: NAME`. The receiver fills a ring of 128
bytes from its interrupt; near the end of the ring it stops taking the bytes
until the loop reads, so a sender that waits (the emulator) loses nothing.

### Buttons

The buttons A and B are the built-in instances `buttonA` (P5, the GPIO 17) and
`buttonB` (P11, the GPIO 26) of the `button` driver, pressed low; the driver
takes a button on any other edge pin too. The buttons are independent: a click
of one is not cancelled by the other, and no event names both (`buttonB.pressed()`
in a guard tells it).

### Display Module

`cyb_display.h`. The rows on P0.13-P0.15, the columns on P0.04-P0.12; TIMER2
lights a row every 3 ms (a frame of 9 ms). `x` is the column (0-4 from the left), `y` the row
(0-4 from the top).

| Method | Does |
|---|---|
| `display.show(const char *picture)` | shows the picture |
| `display.symbol(const char *ch)` | shows the glyph of the first character (UTF-8); `""` clears |
| `display.scroll(const char *text, unsigned long step_ms)` | scrolls the text to the left, a column a step (0: `CYB_SCROLL_MS`, 120); `DISPLAY_DONE` when the last column has left |
| `display.animate(const char *symbols, unsigned long frame_ms)` | shows the glyphs one after another, a frame each; `DISPLAY_DONE` after the last, which stays |
| `display.number(long n)` | one character shown, longer numbers scrolled |
| `display.image(CybImage image)` | shows the image |
| `display.pixel(int x, int y, int on)`, `display.get_pixel(int x, int y)` | sets, reads a pixel; outside the matrix ignored, 0 |
| `display.clear()` | all pixels off |
| `display.stop()` | ends the scrolling or the animation, the image stays, no `DISPLAY_DONE` |
| `display.brightness(int level)` | 0 (dark) to 9 (the default), the whole matrix |
| `display.off()`, `display.on()` | frees the column pins for the edge (P3, P4, P6, P7, P9, P10), takes them back |
| `CybImage display.image_of(const char *picture)` | the image of the picture |
| `CybImage display.image_symbol(const char *ch)` | the image of the glyph |
| `CybImage display.image_shift(CybImage image, int dx, int dy)` | the image moved right by `dx`, down by `dy`, the freed pixels off |

A picture is a C string of the pixels row by row: `#` on, `.` off; spaces,
`:` and line ends are skipped; adjacent literals join, so a picture may be
drawn in five lines:

```c
display.show(".#.#."
                 "#####"
                 "#####"
                 ".###."
                 "..#..");
```

Missing pixels are off, extra ones ignored, other characters off. `CybImage`
is `uint32_t`: bit `24 - (5 * y + x)` is the pixel `(x, y)`.

A text or a symbol string is UTF-8; a character not in the font shows as `?`,
a broken byte sequence as `?` once. The text of a scroll is copied (64
bytes). Showing anything (`show`, `symbol`, `image`, `pixel`, `clear`,
`number`, a new scroll or animation) ends a running scroll or animation
without `DISPLAY_DONE`. In the scroll a glyph takes its own width and one empty
column; a space is three columns wide.

### The Font

`glyphs.txt` of the platform draws every glyph:

```
# hearts
♥ heart
.#.#.
#####
#####
.###.
..#..
✔ = ✓
```

A glyph is a line starting with its character or `U+XXXX` (the space, `#`; a
name may follow), then five lines of five `#` or `.`, left aligned: the width is
the last lit column, an empty glyph three columns. `X = Y` makes `X` show the
glyph of `Y`. Outside a glyph a `#` line is a comment. `python3 -m
hsmc.microbit font glyphs.txt cyb_font.c` writes the sorted table of the
program (`cyb_font.c` is committed); the lowercase Cyrillic letters are given
the glyphs of the capitals.

| Set | Characters |
|---|---|
| ASCII | `!` to `~`, the space |
| Cyrillic | А-Я, Ё (а-я, ё: the capitals) |
| mathematics | − × ÷ ± ≠ ≈ ≤ ≥ √ ∞ π ° ² ∑ ∆ |
| arrows | ↑ ↗ → ↘ ↓ ↙ ← ↖ ↔ ↕ ⇐ ⇒ ↻ ↺ |
| hearts, stars, cards | ♥ ♡ (small heart) ★ ☆ ✦ ♦ ♣ ♠ |
| faces, yes, no | ☺ ☹ ✓ ✗ (✔ ✘) |
| shapes | ■ □ ▪ ▫ ◆ ◇ ● ○ ◎ ▲ ▼ ◀ ▶ ◴ ◵ ◶ ◷ |
| music, weather, things | ♪ ♫ ☀ ☁ ☂ ❄ ⚡ ⌂ ☠ |

All the characters are of the Unicode BMP, so every editor font shows them.

### Pins Module

`cyb_pins.h`. The pins are the numbers of the edge connector:

| Pin | P0 | P1 | P2 | P3 | P4 | P5 | P6 | P7 | P8 | P9 | P10 | P11 | P12 | P13 | P14 | P15 | P16 | P19 | P20 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| GPIO | 3 | 2 | 1 | 4 | 5 | 17 | 12 | 11 | 18 | 10 | 6 | 26 | 20 | 23 | 22 | 21 | 16 | 0 | 30 |
| also | AIN4 | AIN3 | AIN2 | AIN5, col 1 | AIN6, col 2 | button A | col 9 | col 8 | | col 7 | AIN7, col 3 | button B | | | | | | SCL | SDA |

| Method | Does |
|---|---|
| `pins.write(int pin, int value)` | an output, 0 or 1 |
| `pins.read(int pin)` | an input, 0 or 1 |
| `pins.pull(int pin, int pull)` | `CYB_PULL_NONE`, `CYB_PULL_UP`, `CYB_PULL_DOWN` for the input |
| `pins.analog_read(int pin)` | 0..1023 of the reference on P0-P4, P10; -1 on the others |
| `pins.analog_reference(int ref)` | the reference of the analog inputs: `CYB_REF_DEFAULT` (the supply), `CYB_REF_INTERNAL` (1.2 V) |
| `pins.analog_write(int pin, int value)` | PWM 0..1023 of a 20 ms period; 3 pins at most, -1 for a fourth |
| `pins.servo(int pin, int degrees)` | a servo pulse of 0.5-2.5 ms for 0-180 degrees; -1 as above |
| `pins.tone(int pin, unsigned long hz, unsigned long ms)` | a square wave; `TONE_DONE` after `ms` (0: until stopped) |
| `pins.tone_stop()` | ends the tone, no `TONE_DONE` |

The tone and the PWM share TIMER1: the PWM outputs pause while a tone plays.
A pin of the display columns works after `display.off()`.

The reference applies from the next `pins.analog_read()`, at once (no
capacitor to charge): `CYB_REF_DEFAULT` compares a third of the input with a
third of the supply, 0..VDD; `CYB_REF_INTERNAL` compares the input, unscaled,
with the 1.2 V band gap, 0..1.2 V. The names are those of Arduino Uno.

| Event | When |
|---|---|
| `PIN0_DOWN`, `PIN1_DOWN`, `PIN2_DOWN` | the pad is touched together with GND (pulled low through the hand) |
| `PIN0_UP`, `PIN1_UP`, `PIN2_UP` | released |

The pads are scanned as the buttons, only when the diagram uses their events
and the pin was not given another use.

### Sensors Module

`cyb_sensors.h`.

* `int sensors.temperature(void)` - the chip temperature, degrees Celsius.

### Random Numbers Module

`cyb_rng.h`. A module of its own: no hardware of the board an architecture shows.

* `long rng.range(long min, long max)` - a uniform number of `min..max`
  (the bounds in any order), seeded by the random generator of the chip.

### Motion Module

`cyb_motion.h`. The sensor is found at the start on TWI0 (SCL P0.00, SDA
P0.30, 100 kHz) by its identity register:

| Board | Chip | Address | Register = value |
|---|---|---|---|
| v1.3 | MMA8653FC accelerometer | `0x1D` | `0x0D` = `0x5A` |
| v1.3 | MAG3110 magnetometer | `0x0E` | `0x07` = `0xC4` |
| v1.5 | LSM303AGR accelerometer | `0x19` | `0x0F` = `0x33` |
| v1.5 | LSM303AGR magnetometer | `0x1E` | `0x4F` = `0x40` |

The accelerometer is read every 20 ms (`CYB_MOTION_PERIOD_MS`), at ±2 g, when
the diagram uses a gesture event or after the first call below, the
magnetometer after the first compass call; the samples a late loop missed are
taken at once (32 at most). The axes, the signs and the scale (1 g about 1024
mg) are those of MakeCode and the DAL on both boards.

| Function | Gives |
|---|---|
| `motion.accel_x()`, `motion.accel_y()`, `motion.accel_z()` | the acceleration, mg |
| `motion.accel_strength()` | its magnitude, mg |
| `motion.pitch()`, `motion.roll()` | degrees, -180..180 |
| `motion.compass_heading()` | 0..359 degrees from the magnetic north, tilt compensated; -1 until calibrated |
| `motion.compass_calibrated()`, `motion.compass_reset()` | 1 when every axis has spanned enough while the board was turned around; forget the calibration |
| `motion.chip()` | `"MMA8653+MAG3110"`, `"LSM303AGR"` or `"none"`; `"emulator"` in the emulator |

Without a sensor the values are 0, the heading -1 and no gesture comes.

| Event | The posture or move (as MakeCode) |
|---|---|
| `GESTURE_SHAKE` | 4 changes of sign beyond 400 mg on an axis, then not again for 30 samples |
| `GESTURE_FREEFALL` | the magnitude below 400 mg |
| `GESTURE_TILT_LEFT`, `GESTURE_TILT_RIGHT` | x below -800, above 800 mg |
| `GESTURE_LOGO_DOWN`, `GESTURE_LOGO_UP` | y below -800, above 800 mg |
| `GESTURE_FACE_UP`, `GESTURE_FACE_DOWN` | z below -800, above 800 mg |

A posture is raised when it has held for 5 samples (100 ms) and differs from
the last one held, the neutral posture counted; the checks go in the order of
the table. The heading uses the pitch and the roll of the accelerometer and
the magnetometer centred and scaled by the extremes seen (`CYB_COMPASS_SPAN_NT`,
30000 nT, on every axis).

### Radio Module

`cyb_radio.h`. The packets of the micro:bit radio of MakeCode and the DAL: the
Nordic 1 Mbit mode, 2407 MHz, the address `0x75626974` with the group as its
prefix, CRC 16 (`0x11021`, from `0xFFFF`), whitening. The frame is the length,
the version 1, the group, the protocol 1 and up to 29 bytes:

| Byte | 0 | 1-4 | 5-8 | 9- |
|---|---|---|---|---|
| | type | time, ms (int32 LE) | serial (int32 LE, 0) | data |

| Type | Data | Sent by |
|---|---|---|
| 0 number | int32 LE | `radio.send_number(long v)` |
| 1 value | int32 LE, the name length, the name (8 bytes) | `radio.send_value(const char *name, long v)` |
| 2 string | the length, up to 19 bytes | `radio.send_string(const char *s)` |
| 4 double, 5 double value | float64 LE (, the name) | received only, the number cut to an integer |

The other types are ignored.

| Method | Does |
|---|---|
| `radio.group(int g)` | another group, 0..255 (`group/` at the start) |
| `radio.power(int level)` | 0..7: -30, -20, -16, -12, -8, -4, 0, +4 dBm (`power/` at the start) |
| `radio.off()` | stops the receiver; any call above starts it again |
| `radio.type()` | `CYB_RADIO_NUMBER`, `CYB_RADIO_VALUE`, `CYB_RADIO_STRING` of the packet received |
| `radio.number()`, `radio.string()`, `radio.name()` | its number, its string (`""` for a number or a value), the name of a value |
| `radio.rssi()`, `radio.sender()`, `radio.time()` | its signal, dBm; the serial and the time of the sender |

The group and the power of the board are the settings of `CGML_COMPONENT radio` (`group/ 7`), so an
architecture holds them; the calls change them while the program runs. A `group/` out of 0..255
stops the build.

The receiver starts at the start when the diagram uses `RADIO_RECEIVED`, else
with the first call. A packet of the group is queued (4 at most, newer ones are
dropped) and raises `RADIO_RECEIVED` from the loop, one a pass; the values
above are those of the packet of the last `RADIO_RECEIVED`. A send takes about
a millisecond in the action.

### The Emulator Build

`make emulator` defines `CYB_EMULATOR`: the virtual clock of the Linux clock,
the trace on, the serial input of the Linux console, and the devices QEMU
lacks driven by the input and shown in the output:

| Line | Meaning |
|---|---|
| `NAME` | dispatch the event, its name or an alias, echoed as `> NAME` |
| `+N` | advance the clock by N ms, a millisecond a pass of the loop as on the board (the next line after them), echoed as `> +N` |
| `@<id> 1`, `@<id> 0` | press, release the button instance `<id>` (`@buttonA 1`) |
| `@PIN <pin> <level>` | the level `pins.read()` gives (0 at the start) |
| `@TOUCH <pad> 1`, `@TOUCH <pad> 0` | touch, release the pad P0-P2 |
| `@ANALOG <pin> <value>` | the value `pins.analog_read()` gives (0 at the start) |
| `@TEMP <celsius>` | the temperature (20 at the start) |
| `@SEED <n>` | the seed of `rng.range()` (1 at the start) |
| `@ACCEL <x> <y> <z>` | the acceleration of the next samples, mg (0 at the start) |
| `@MAG <x> <y> <z>` | the magnetic field of the next samples, nT, north east down |
| `@RADIO <group> <hex>` | a packet received (the bytes after the header of the DAL), the signal -50 dBm |
| `?` | prints the build line, not printed at the start |
| `# ...`, empty | ignored |
| EOT (`0x04`) | the end of the input |

The `@` lines are echoed as the others; an unknown one prints `unknown input:
<line>`. The output shows what QEMU cannot:

| Line | When |
|---|---|
| `DISPLAY <row>/<row>/<row>/<row>/<row>` | the image changes; `#` on, `.` off |
| `PIN <pin> <level>` | `pins.write()` |
| `PWM <pin> <value>`, `SERVO <pin> <degrees>` | a PWM channel is set |
| `REF DEFAULT`, `REF INTERNAL` | `pins.analog_reference()` |
| `TONE <pin> <hz> <ms>`, `TONE <pin> off` | a tone starts, ends |
| `RADIO <group> <hex>` | a packet is sent (the bytes after the header of the DAL) |

The loop ends when the machine finishes or the input ends; the program then
leaves QEMU through semihosting with the status 0. With `SESSION=1`
(`CYB_SESSION`) the build speaks the session lines of the console: the lines
read are not echoed, `ENTER`, `EXIT` and `FIRE` give the element identifiers,
and `READY <ms>` is printed once the program waits for the next line. `hsmc-build --run` runs
`make run` with the input of `--input`; the tests feed EOT after the
scenario.

### The Board Check

The parts the emulator cannot show are checked on the boards (v1.3 and v1.5):

1. upload: the drive found, the program runs, no `FAIL.TXT`;
2. serial: the prints and the event lines on `/dev/ttyACM0`;
3. display: a picture, `♥`, `"Привет ♥"` scrolled, an arrow animation,
   brightness 0-9, no flicker or ghost pixels;
4. buttons: down and up at once, clicks, long at 1.5 s, both pressed together;
5. clock: `TIME_TICK_1S` against a stopwatch over 10 minutes (within 0.1 %);
6. pins: an LED on P0, a potentiometer on P1, PWM, a servo, a tone, the
   touched pads;
7. sensors, rng: the temperature, random numbers;
8. motion: the chip named, every gesture, pitch and roll signs, the heading
   against a compass after the calibration;
9. radio: two boards, and one board with a MakeCode one: numbers, strings and
   values both ways, other groups not heard.

## The Diagrams

The action text is C: a behaviour is a sequence of statements, a guard an
expression; the names are the methods of the modules and of the instances
(`serial.print()`, `ok.pressed()`), the C of the HAL, the constants, the variables of the `Global Initialization`
comment and the C library.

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
* the events `ANY` and `UNKNOWN`, an event that is neither a C identifier nor
  `<id>.<EVENT>` of an instance of the program;
* an event no component raises and no `events/` lists:
  `<transition>: no component raises the event[: <nearest>?][; one typed in is listed in
  events/ of <module>]`, the nearest being an event of the program of a close spelling
  (`TIMER_TICK_1S`: `TIME_TICK_1S?`), the module one with `inputEvents` of the target;
* an event of the pins module whose pin is a port: `<transition>: PIN0_DOWN is not raised: the pin 0 is of
  'pad'[: pad.DOWN, pad.UP]`;
* a trigger with an alias whose event is refused: `<transition>: the alias <alias> of <event>: <message>`;
* a name of 0.14 that is gone, with what replaces it: `<element>: <name> is gone: <use>` for
  `TIMER_ELAPSED` of a trigger, `hal_timer_start`, `hal_timer_stop`, `hal_timer_left` of the code
  (`a timer part: CGML_COMPONENT timer, type/ timer; timer.ELAPSED`), `tickMs/` of a
  `CGML_COMPONENT timer` (`of clock`), `sensors.random` of 0.15 (`rng.range(min, max)`);
* a composite state entered without an initial pseudostate;
* a nesting deeper than `CYB_MAX_DEPTH` (8) of the dispatcher;
* a wrong component (see The Components of a Diagram).

Warnings:

* an event of `events/` no transition waits for, an alias no transition uses;
* an unreachable state or choice (not generated);
* a transition without a guard before other transitions of its state and event
  or of its choice (the guards are tried in the document order, `[else]` last):
  it is always taken - the warning counts the transitions never taken and notes
  an edge without a label, often drawn under another one; each transition never
  taken is warned too, naming the transition taken instead;
* `Arguments`: ignored by this generator; `priority`, `shared` of a component;
* a platform with `display`: a string literal argument of its `pictures`
  functions that is not 25 pixels of `#` and `.`, or of its `texts` functions
  holding a character the font lacks.

A warning about a diagram element names it by the state names
(`choice in 'Setup' [time_mode == 1] -> '1 minute'`) and gives its identifier
as `element` of the diagnostics, so the editor selects it on a click.

## Changes from 0.20

| 0.20 | 0.21 |
|---|---|
| `sensors.random(min, max)` | `rng.range(min, max)`; `tools/hal-objects.py` rewrites a diagram |
| `radio.group(7)` of the first `entry/` | `CGML_COMPONENT radio`, `group/ 7`; the call works as before |

## Changes from 0.14

The modules are objects as the parts are; the `hal_` functions stay the C of their methods
(`call`), a diagram may still call them. The diagrams of the framework, the course and
hsm-box are rewritten:

| 0.14 | 0.15 |
|---|---|
| the module `timer`, `tickMs/` | the module `clock` |
| `hal_time()` | `clock.now()` |
| `hal_timer_start(ms)`, `hal_timer_stop()`, `hal_timer_left()`, `TIMER_ELAPSED` | a timer part `CGML_COMPONENT timer`, `type/ timer`: `timer.start(ms)`, `timer.stop()`, `timer.left()`, `timer.ELAPSED`; several timers |
| `hal_print()`, `hal_print_int()`, `hal_println()` | `serial.print()`, `serial.print_int()`, `serial.println()` |
| `hal_pin_<f>()`, `hal_analog_reference()` | `pins.<f>()`, `pins.analog_reference()` |
| `hal_display_<f>()`; `hal_image()`, `hal_image_symbol()`, `hal_image_shift()` | `display.<f>()`; `display.image_of()`, `display.image_symbol()`, `display.image_shift()` |
| `hal_temperature()`, `hal_random()` | `sensors.temperature()`, `rng.range()` |
| `hal_accel_<f>()`, `hal_pitch()`, `hal_roll()`, `hal_compass_<f>()`, `hal_motion_chip()` | `motion.accel_<f>()`, `motion.pitch()`, `motion.roll()`, `motion.compass_<f>()`, `motion.chip()` |
| `hal_radio_<f>()` | `radio.<f>()` |
| `methods` of a component: the functions by their names | the methods of its object with `call`; one without `call` a function as before |
| `pictures`, `texts` of `display`: functions | methods: `display.show` |

## Changes from 0.9

Found while writing the code and rewriting the programs of the course and hsm-box:

| 0.9 | 0.10 |
|---|---|
| `lcd1602-i2c`: `cursor(column, row)`, `print(text)`, `print_int(value)` | `print(row, col, text)`, `fixed(row, col, width, value, decimals)`: the display of the course, buffered |
| a button pulled up | `activeHigh/ 1`: the buttons of hsm-box, pulled down |
| a built-in instance in every program | in a program that uses or declares it: `led13` leaves the pin 13 free otherwise |
| the driver field `config` | `config` optional, `state` (the run-time data), `input` (the `@` lines); `cyb_<type>_ids[]`, `cyb_parts_input()` |
| the project driver `dfplayer-mini` of hsm-box | `speaker`: the box plays its melodies on a speaker |
| the build line at the start on every platform | on `?` only on the console and the micro:bit emulator |
| `<diagram file>` in `CYB_BUILD` | the path of the diagram in its project (`CYBERIADA.md`) or work tree |
| the monitor greyed out without pyserial | `initialize` refused, naming the package: the editor has no condition for a Python module |
| no object for an instance the diagram does not call | an object for every instance: a project component calls the parts |
| | `flush()` of `lcd1602-i2c`: the rows shown before a blocking action |
| `+N` of the micro:bit emulator: the clock moved by N ms at once | a millisecond a pass: the loop actions see each millisecond (a release is not taken in the next state, the display and the motion run on time) |

## Changes from 0.8

The instances replace the singleton buttons; the diagrams are rewritten, no old name is kept:

| 0.8 | 0.9 |
|---|---|
| `BUTTON_A`, `BUTTON_A_LONG`, `BUTTON_A_DOWN`, `BUTTON_A_UP` (B alike) | `buttonA.CLICK`, `buttonA.LONG`, `buttonA.DOWN`, `buttonA.UP`; on the Uno with `CGML_COMPONENT buttonA` `type/ button` `pin/ 2` |
| `BUTTON_AB` | none: `buttonB.pressed()` in a guard |
| `hal_button_pressed(CYB_BUTTON_A)` | `buttonA.pressed()` |
| `CGML_COMPONENT buttons` `pinA/ 4` | `CGML_COMPONENT buttonA` `type/ button` `pin/ 4` |
| the scenario line `@A 1` | `@buttonA 1` |
| a project module per device (hsm-box `buttons` with `pinOk` and `KEY_OK`) | an instance per part (`ok.CLICK`), a project driver for a new part type |

Rewritten with the code: the examples of hsm-to-c, the programs and the scenarios of
hsm-physics-course, hsm-box.
