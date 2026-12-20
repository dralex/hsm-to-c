# HSM-to-C Framework

The tool of the Cyberiada project that turns a Hierarchical State Machine
diagram into a C program. The diagram is stored in the CyberiadaML GraphML
format; the tool writes the C code of the machine for the C dispatcher
`hsm-dispatcher-c`, adds the hardware abstraction layer (HAL) of the platform
and of the project, the entry point and the build files, then builds the
program and uploads or runs it, or exports an Arduino IDE sketch. The
platforms are Arduino Uno, built by `arduino-cli` or by `make` with the Ubuntu
packages (20.04 and later), the BBC micro:bit v1 (v1.3, v1.5), built bare metal
by the Ubuntu ARM compiler and run on QEMU for the tests, and the Linux
console, the test bench of the diagrams.

The code is distributed under the GNU General Public License (version 3). The
platform HAL sources and templates in `platforms`, copied into the generated
programs, are distributed under the GNU Lesser General Public License
(version 3).

## Documentation

The documentation is located in the `docs` directory and contains:

* The architecture - `ARCHITECTURE.md`
* The interface specification: the commands, the HAL files, the generated
  code, the platform HAL - `SPECIFICATION.md`
* The comments of a diagram - `COMMENTS.md`
* What the platforms need on Ubuntu, Windows and macOS: the compilers, the
  tools of the boards - `INSTALL.md`

## Usage

    hsmc-gencode diagram.graphml out/blink           # write the program
    hsmc-build diagram.graphml                       # generate and build
    hsmc-build diagram.graphml --upload              # Arduino Uno: upload, the port detected
    hsmc-build diagram.graphml --upload --port /dev/ttyACM0  # or on this port
    hsmc-build diagram.graphml --toolchain make      # Arduino Uno: the Ubuntu packages
    hsmc-export diagram.graphml ~/Arduino            # the sketch for the Arduino IDE
    hsmc-build --platform LinuxConsole diagram.graphml --run --input scenario.in
    hsmc-build microbit.graphml --upload             # micro:bit: copied to its drive MICROBIT
    hsmc-build microbit.graphml --run --input s.in   # micro:bit: on the emulator (QEMU)
    hsmc-check diagram.graphml                       # compile the action code
    hsmc-new --platform ArduinoUno ~/work blink      # a new project: ~/work/blink/blink.graphml
    python3 -m hsmc monitor diagram.graphml          # the lines of the running board (editor session)
    python3 -m hsmc plugin                           # install the CyberiadaPro plugin

The platform is `platform/` of `CGML_META` in the diagram or `--platform`.
A `CGML_COMPONENT` comment sets the parameters of a HAL module (`type/ serial`
with `baud/ 9600`, the generated `cyb_config.h`) or declares a part, an
instance of a platform driver: `CGML_COMPONENT ok` with `type/ button` and
`pin/ 7` raises `ok.CLICK` and offers `ok.pressed()` (the drivers `button`,
`led`, `pin`, `lcd1602-i2c`). A pin with nothing known behind it is a port of the board: `digital-in`,
`digital-out`, `analog-in`, `pwm-out` (`heater.write(512)`). `CGML_COMPONENT constants` holds the constants
of the program (`K_UV/ 4883L`), `CGML_COMPONENT aliases` its own names of the events: with
`START/ ok.CLICK` the triggers say `START`.
The project HAL is `hal/<platform>.json` beside the diagram or in its parent
directory (`--project` names another place). On the Linux console the program
reads the events from the standard input: an event name a line, `+N` to
advance the clock by N ms, `?` for the build line `# cyberiada <diagram>
<commit>` that the boards print at the start: the diagram in its project, the
git commit, `+` when built from changed files.

Arduino Uno takes `arduino-cli` when it is installed with the `arduino:avr`
core, else `make` with `gcc-avr`, `avr-libc`, `avrdude` and the packaged core;
the libraries are found in `~/Arduino/libraries` and the other places of the
IDE. The export copies the installed libraries into the sketch, so the IDE
(1.8, 2.x) builds it as it is: open `<sketch>.ino`, choose the board Arduino
Uno.

The micro:bit platform (`platform/ MicrobitV1`) brings the HAL of the board:
the clock, the USB serial port, the buttons `buttonA` and `buttonB`, the 5x5 display with its font of
symbols (`display.symbol("♥")`, pictures as `"#"`/`"."` strings), the
pins, the temperature, the motion sensor of both boards and the radio of
MakeCode. Its upload copies the `.hex` to the drive of the board; its
emulator build runs the program on `qemu-system-arm -M microbit`, the devices
QEMU lacks driven by `@` lines of the input (the specification lists them).
`examples/microbit` holds a reaction game, a radio messenger and a spirit
level with a compass.

The CyberiadaPro plugin offers the same actions for the diagrams with
`platformLanguage/ C` on every platform: check, generate, build, upload (the
Linux console: the program built and named) and export (Arduino Uno) - the
findings and the compiler errors are marked on the elements - and runs any C
diagram where its platform runs its programs (a micro:bit diagram on its
emulator, an Arduino Uno one or one without a platform on the Linux console):
a scenario file, or a session step by step with the active states and the
fired transitions marked on the canvas. Monitor the controller... shows the
lines the board prints and sends it the events (pyserial). The platform is `platform/` of the
diagram, set in the properties view of the editor and shown in its window
title; the state machine is chosen from a list (CyberiadaPro with the plugin
API 0.18). The projects of the editor are made by its own New Project..., with
the platforms the plugin brings; `hsmc-new` makes one on the command line.
`python3 -m hsmc plugin [DIR]` copies it into the user plugin folder of the
editor (or into DIR), bound to the Python that runs the command; restart the
editor afterwards.

## Tests

    cmake -B build && cd build && ctest

The tests generate every diagram of `test/graphs` for the Linux console,
build it, feed it its scenario and compare the output with the expected trace;
they build the same diagrams for Arduino Uno with each toolchain installed
(`arduino`: `arduino-cli` with the `arduino:avr` core, `ARDUINO_CLI` names
another binary, and `make` with the Ubuntu packages) and export a sketch with
its libraries (`export`); hsm-box beside this repository is built and exported
too when its LCD_I2C is installed. The `arduino` test is skipped only when no
toolchain is installed; `ctest -V -R arduino` tells what each one misses. The
`microbit` test builds the same diagrams and those of `test/microbit` for the
micro:bit; with QEMU it runs their scenarios on the emulator against the
traces (but the console pins of `pins`), then uploads to a drive played by a thread. It is skipped without
the ARM compiler.

## Requirements

The tools of the platforms, for Ubuntu, Windows and macOS, are in `docs/INSTALL.md`.

* Python 3.8 or later
* `hsm-dispatcher-py` 0.2.2 or later (`hsmd.reader`, `hsmd.conventions`,
  `hsmd.session`), installed or in the sibling directory `../hsm-dispatcher-py`,
  with the `CyberiadaML` module or `cyberiadaml-py`
* `hsm-dispatcher-c` - the dispatcher sources, installed or in the sibling
  directory `../hsm-dispatcher-c`
* `gcc`, `make` - the Linux console platform and `hsmc-check`
* the Arduino Uno platform, either of:
  * `arduino-cli` with the `arduino:avr` core (in the Ubuntu packages since
    26.04, else from arduino.cc);
  * the Ubuntu packages `make gcc-avr avr-libc avrdude arduino-core-avr`
    (20.04: `arduino-core` instead of `arduino-core-avr`)
* the user in the group `dialout` for the upload and the monitor
* pyserial (`python3-serial`) for the monitor
* the micro:bit platform: the Ubuntu packages `make gcc-arm-none-eabi
  libnewlib-arm-none-eabi` (20.04 and later); `qemu-system-arm` for its
  emulator, `udisks2` (`udisksctl`) to mount its drive when the desktop does
  not
