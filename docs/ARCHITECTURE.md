# The HSM-to-C Framework Architecture

Document version: 0.18 (2026-12-25), the pad, the tone and the servo as ports (D43); 0.17 (2026-12-24), the settings of the radio, the module `rng` (D42); 0.16 (2026-12-20), the aliases of the events specified (D41); 0.15 (2026-12-20), the devices over the ports (D40); 0.14 (2026-12-20), the ports of the board specified (D39); 0.13 (2026-12-19), the modules as objects, the timer parts (D38); 0.12 (2026-12-19), the events of a diagram (D37); 0.11 (2026-12-18), the new project left to the command line, the plugin without it (D20,
D22); 0.10 (2026-12-17), the wiring of a part and the scenario of a session (D35, D36);
0.9 (2026-12-14), the corrections before the code (D31-D34); 0.8
(2026-12-13), the part instances (D28-D32)

The framework turns a Hierarchical State Machine (HSM) diagram, stored in the
CyberiadaML-GraphML format (CGML, PNST 1044-2025), into a C program for a
chosen platform: the C code of the machine, the copies of the dispatcher and
of the hardware abstraction layer (HAL), the entry point and the build files.
It builds the program and, for a controller, uploads it, or exports it as an
Arduino IDE sketch. The platforms are Arduino Uno, the BBC micro:bit v1 (v1.3,
v1.5) and the Linux console; the console platform is also the test bench of
the framework. Arduino Uno is built and uploaded on every Ubuntu from 20.04: by
`arduino-cli` or by `make` with the Ubuntu packages. The micro:bit is built
bare metal by the Ubuntu ARM compiler and uploaded by a copy to its USB drive.

The generator is a local Python tool. It does not run the machine itself: the
generated program runs on the C dispatcher `hsm-dispatcher-c`. It reads the
diagram with the reader of the Python dispatcher `hsm-dispatcher-py`
(`hsmd.reader`), shared with `hsm-to-python`.

```
      the project                    hsm-to-c                           the program (out dir)
 +-------------------+          +-------------------+            +------------------------+
 | diagram.graphml   | -- read >|  hsmd.reader      |            | sm.h  signal enum,     |
 | hal/<P>.json      |          |       |  Machine  |            |       the_sm, sm_init()|
 | hal/... sources   | -- HAL >-|       v           |            | sm.c  state handlers   |
 +-------------------+          |  hsmc.gencode     | -- write > | hsm.c/h  dispatcher    |
                                |       ^           |            | HAL, cyb_config.h      |
 platforms/<P>/                 |       |           |            | entry file, build file |
 +-------------------+          |  hsmc.manifest    |            +------------------------+
 | platform.json     | -- HAL >-|  hsmc.platform    |                        |
 | templates, HAL    |          +-------------------+                        |
 +-------------------+                    |                                  |
                                          +--- build: arduino-cli | make ----+
 hsm-dispatcher-c/hsm.{c,h} -- copy -------------------------------------->  |
                                                                  upload or run
```

## Decisions

| No | Topic | Decision |
|---|---|---|
| D1 | the HAL in the text of the diagram | bare event names for the modules; the parts are instances with their events and methods (D28), the modules objects of their methods (D38) |
| D2 | the HAL description | JSON files of the project and of the platform, the fields of the lapki-compiler `Component` |
| D3 | the events | the HAL dispatches them itself from the loop context; the generator polls nothing |
| D4 | the time events | the clock module of the platform HAL and its timer parts (D38) |
| D5 | the signals | the generated `sm.h`: the enum of all signals and the instance `the_sm` |
| D6 | the names of the time events | `TIME_TICK`, `TIME_TICK_1S`, `TIME_TICK_1M`, `TIME_TICK_1H` (as `hsm-to-python`); `<id>.ELAPSED` of a timer part (D38) |
| D7 | the language | the machine in C; the HAL headers are a C interface, the bodies may be C++ |
| D8 | the build | Linux: a Makefile; Arduino Uno: an arduino-cli sketch and a Makefile of the Ubuntu packages, both generated |
| D9 | the entry point | generated from a template of the platform; no application layer |
| D10 | several machines in a document | one machine a program, `--main NAME` |
| D11 | the Arduino toolchain | chosen at the build: `arduino-cli` with the `arduino:avr` core when installed, else `make` with `gcc-avr`, `avr-libc`, `avrdude` and the packaged core |
| D12 | the upload port | `arduino-cli board list`, else the USB serial ports of sysfs |
| D13 | the Arduino IDE export | a sketch folder, the installed libraries copied into its `src/` |
| D14 | the micro:bit build | bare metal: `gcc-arm-none-eabi` and newlib of Ubuntu, the startup, the linker script and the registers of the platform; no SDK, no Arduino core |
| D15 | the micro:bit time base | TIMER0, 1 ms from the 16 MHz crystal: the RTC runs from an RC oscillator (2 %) and the emulator has no RTC |
| D16 | the micro:bit upload | the `.hex` copied to the USB drive `MICROBIT` of the interface chip |
| D17 | the micro:bit display | pictures as C strings (`#` on, `.` off) and characters as images (`"♥"`): one font for the symbols, the scrolling and the animations |
| D18 | the micro:bit modules | idle unless the diagram uses their events (`sm_signal_used`) or calls them |
| D19 | the micro:bit test bench | the emulator build runs the console scenarios through the UART in `qemu-system-arm -M microbit` |
| D20 | the platform of a diagram | `platform/` of `CGML_META` alone; the plugin actions on a diagram have no platform parameter (the command line keeps `--platform`), `hsmc-new` writes the one given to it |
| D21 | the scenario and the session | on the platform when it runs its programs (the console, the micro:bit emulator), else on its `runOn` platform (Arduino Uno: the console with the console HAL of the project) |
| D22 | the new project | a folder `<name>` with `<name>.graphml` and `.gitignore`, a git repository when git is found; the diagram written by the CyberiadaML module hsmd reads with; a command only: CyberiadaPro makes the projects of the editor itself (New Project...), with the platforms the plugin brings |
| D23 | the Arduino Uno modules | the serial port and the pins with the functions of the micro:bit (the buttons became instances, D31); `optional` components: in a program only when its diagram uses them (2 KB of RAM); the console has the same modules, driven by the `@` lines of the micro:bit emulator |
| D24 | the plugin on every platform | the same actions, the texts naming no platform; `port` and `toolchain` kept per diagram (a diagram has one platform); `main` a list of the machines, the current one first (plugin API 0.18); upload on the console builds the program and names it |
| D25 | the parameters of a component | compile-time: `parameters` of the HAL description (the macro, the type or the choices, the default), set by `CGML_COMPONENT <type>` of the diagram (PNST 1044, 10.3), the id is the type (singleton modules, as `hsm_robot_ros_generator`); the generated `cyb_config.h` defines every parameter of the program before the `#ifndef` defaults of the HAL; the initialization functions take no arguments; the modules stay singletons, the parts are instances (D28) |
| D26 | the target of the parameters | `platform/` of the diagram: built on its `runOn` platform (the console) it keeps the parameters the console has and leaves out the others; another `--platform` is a new target |
| D27 | a project component of a platform name | both stay, each by its rules (a platform module may need another: the console needs its buttons); a `CGML_COMPONENT` of the name sets the project one (the buttons of a device, not the board buttons on the same pins); a new platform module breaks no project |
| D28 | the parts are instances | a part of the target system (a button, a LED, a named pin) is `CGML_COMPONENT <id>` with `type/ <driver>`: one element of the architecture of CyberiadaPro is one instance, `ok.CLICK` reads the same on every platform; the board's services (the clock, serial, radio, display) stay modules; replaces the singleton `buttons` with `pinOk` and `KEY_OK` of a project, which named the box in the platform's terms |
| D29 | the methods of an instance | `ok.pressed()` as PNST 1044 writes it: a `static const` object of generated functions per instance, plain C99; gcc `-O2` calls the function directly and keeps no object (checked on x86, `in15.analog_read()` becomes `hal_pin_analog_read(15)`); no rewriting of the action texts, no second call style |
| D30 | the events of an instance | `<id>.<EVENT>` with the event in capitals is the signal `<id>_<EVENT>_SIG`; the drivers raise them by the signals of their configuration tables, so the RAM is the state a driver keeps per part |
| D31 | the built-in devices | instances named by the platform (micro:bit `buttonA`, `buttonB`, Uno `led13`), so `buttonA.CLICK` builds for the micro:bit and for an Uno with a part `buttonA`; one is in a program that uses or declares it, so `led13` leaves the pin 13 free otherwise; the singleton buttons and `BUTTON_*` are removed, not deprecated: the examples, the course and hsm-box are rewritten (the user, Dec 13) |
| D32 | the build of a program | `CYB_BUILD` (the diagram and its commit, `+` when modified) printed by the serial module at the start and on `?` (the console on `?` only, so the outputs of the scenarios stay the same): a recording of CyberiadaPro is bound to the model it was taken with; `hsmc monitor` relays the port as an `observed` session |
| D33 | the display of a part | `lcd1602-i2c` takes the display API of the course (`print(row, col, text)`, `fixed(...)`, the rows shown once a pass): tested by the course, a screen drawn by several calls shows at once; hsm-box draws its screens with it in the `Global Initialization` of its diagram (the user, Dec 14) |
| D34 | the data of an instance | the generator writes the configuration (`config`), the run-time data (`state`) and the ids of every driver with instances into `cyb_parts.c`: the drivers keep no fixed limits; the `@<id>` lines of a console reach the driver by `cyb_parts_input()` |
| D35 | the active level of a part | the driver says which wiring gives which value (`wiring`), the editor finds it in the architecture and writes it into the diagram: the generator still reads the diagram only, a new driver needs no change of the editor |
| D36 | the recording of a simulator | the scenario is the stream of the `run` session: one protocol for the board and the simulator, the lines of the program as `line`; the one-shot `scenario` mixes them with the log of the build |
| D37 | the events of a diagram | a trigger is an event a module, a driver or a project component raises, or one typed in that `events/` of the module reading the input lists (`CGML_COMPONENT serial` on every platform, the console's being its standard input); any other refuses the diagram, naming the nearest event: a misspelt `TIMER_TICK_1S` no longer waits for the serial port in silence |
| D38 | the objects of the modules | a module is an object as a part is: `serial.print_int(x)`, `clock.now()`, `display.scroll(text, 0)`; a method maps to the C of the HAL by its `call`, the form of the drivers; the `hal_` functions are the layer the drivers and the components are written on, shown by neither the editors nor the tables of the HAL, still callable (the user, Dec 19). The one-shot timer becomes the part type `timer` with no element (`software`), as many as declared: `blink.every(500)`, `blink.ELAPSED`, as the `Timer` of Lapki; the ticks and the time stay a module, `clock`, its events keep their names; `hal_timer_*` and `TIMER_ELAPSED` are gone, the diagrams rewritten (the user, Dec 19) |
| D39 | the ports of the board | four part types of one use (`digital-in`, `digital-out`, `analog-in`, `pwm-out`) beside `pin`, with no element (`software`) and a parameter `pin` of a `capability`: the wrong pin is refused by the generator and found by the editor instead of a -1 at run time, the input has events; the period of the PWM stays with the platform, one for all the outputs (the user, Dec 20) |
| D40 | the two levels of the parts | the devices (`button`, `led`) name what is connected, the ports what a pin does; a program may use both, also on one pin, with a warning. The ports are the HAL of a platform (`cyb_pins`), the devices one code over them in `platforms/common`: a level can be replaced without the one above (an Uno by a micro:bit, a transistor by a bridge). The resistors and the supplies are of neither: no program calls them, they give values (`wiring`) (the user, Dec 20) |
| D41 | the aliases of the events | `CGML_COMPONENT aliases`, `START/ ok.CLICK`, written by the author: the triggers speak of the task, the part behind a name changes in one line (`ok` of an Uno, `buttonA` of a micro:bit); in the diagram, as the constants, since the generator reads the diagram only. Resolved while the triggers are read: one signal, one name in the trace. No `TIMER_ELAPSED` made by itself for the only timer: a second one, added on the board of the architecture, would break a diagram nobody edited (the user, Dec 20) |
| D42 | what a board can hold | a value two boards must share is a setting of the module, its call the change at run time: `group/` and `power/` of the micro:bit radio. A module the board shows is one hardware: the random numbers leave `sensors` (the temperature) for `rng`, which has no block; not `random`, a function of `stdlib.h` (the user, Dec 24) |
| D43 | the pad, the tone, the servo | ports as those of D39 (`touch-in`, `tone-out`, `servo-out`), so an architecture shows which pin is touched, sounds or turns; of the micro:bit and the console, the Uno later (its Servo library takes the PWM of the pins 9 and 10). The bare events of the pins module (`PIN0_DOWN`, `TONE_DONE`) stay for a program without the parts (the user, Dec 25); one whose pin is a port is refused by the rule of D37: it would never come. A tone carries the event of its end, so the two never mix |

## The model

`hsmd.reader.load()` returns the machines of the document with the submachine
states inlined and the structure checked (the pseudostates, the transitions
from them). The action text is kept verbatim: for this generator it is C. The
generator adds its own checks of what the C machine does not support (see
the specification) and reads what the reader does not keep from the document
itself: the meta information (`platform`, `platformLanguage`) and the
elements of the component comments, for the findings.

## The HAL

The HAL is the C code the diagram calls and the code that raises the events.
It comes in two parts described by the same JSON format: the platform HAL,
shipped with the framework (the clock; the serial port and the pins of the
boards; the console of the Linux platform; the drivers of the part types), and
the project HAL (a service or a part type of a particular device).

```
 hal/<P>.json                     platforms/<P>/platform.json
 +-------------------------+      +-----------------------------+
 | components:             |      | id, language, templates,    |
 |   buttons: importFiles, |      | build, upload, run commands |
 |     buildFiles, init,   |      | components:                 |
 |     loopActions,        |      |   clock: ... TIME_TICK_1S,  |
 |     signals: KEY_OK ... |      |          methods: now       |
 +-------------------------+      +-----------------------------+
              |                                  |
              +------------ hsmc.manifest -------+
                                 |
             includes, files, init calls, loop calls, signal names
```

The diagram calls objects; the C below them is the HAL the drivers and the components are
written on:

```
 the diagram     serial.print_int(x)   clock.now()     blink.every(500)          ok.pressed()
                         |                  |                  |                        |
 cyb_parts.h     the object of a module (a "call"   the object of an instance (a "call"
                 of its methods)                    of the driver, ${index})
                         v                  v                  v                        v
 the C of HAL    hal_print_int(x)      hal_time()      cyb_timer_every(0, 500)   cyb_button_pressed(0)
```

The parts are of two levels, the devices over the ports (D40; SPECIFICATION, The Part Drivers):

```
 platforms/common/    cyb_button.c   cyb_led.c   cyb_digital_in.c   cyb_digital_out.c   cyb_timer.c
                            |            |              |                   |               |
 platforms/<P>/       cyb_pins.c: hal_pin_read, hal_pin_write, hal_pin_analog_write ...   cyb_clock.c
```

A component lists the headers the machine includes, the files copied into the
program, the initialization function, the functions called in every pass of
the loop, the events it raises and the methods of its object (D38). An `optional` component
is left out of a program whose diagram names neither its object, its C functions nor its
events; a component with
`inputEvents` dispatches the events typed in by their names, those no component raises
listed in `events/` of its declaration (D37). The platform components come first, then the
project components, each file in its own order; a `CGML_COMPONENT` of a name
both have sets the project component (D27).

## The components of a diagram

A component of the HAL description declares its `parameters`; the diagram
sets them by a `CGML_COMPONENT` comment, as a Lapki diagram sets the
arguments of a constructor. C has no constructor: a parameter is a macro,
read by the argument-free initialization function and the module code.

```
 Lapki (C++)                                   hsm-to-c (C)
 platform: Button.constructorParameters.pin    platform.json: drivers.button.parameters.pin
                                                 {type: int, port: 1}
 diagram:  CGML_COMPONENT button1              diagram:  CGML_COMPONENT ok
           type/ Button   pin/ 2                         type/ button   pin/ 2
 code:     Button button1 = Button(2);         cyb_parts.c:  {.pin = 2, .CLICK = ok_CLICK_SIG, ...}
           button1.init() in setup()           entry file:   cyb_button_init();
 calls:    button1.clicked, LED1.on()          the diagram:  ok.CLICK, ok.pressed(), led13.on()
 timer:    Timer timer1; timer1.start(1000)    CGML_COMPONENT blink  type/ timer
           timer1.timeout (polled each loop)   blink.every(1000), blink.ELAPSED (by the clock)

 a module (a service: serial, clock) keeps the macros: CGML_COMPONENT serial  baud/ 9600
                                                       -> #define CYB_SERIAL_BAUD 9600UL
```

The macros of a module cost no RAM (2 KB on Arduino Uno), serve `#if` and
array sizes, and keep the `#ifndef` defaults the HAL headers already have; an
instance costs the configuration a driver reads and the state it keeps (D29,
D30):

```
 platforms/<P>/platform.json, hal/<P>.json      the diagram, platform/ T
   components.<type>.parameters.<name>           CGML_COMPONENT <type>
     macro, type | [choices], default              type/ <type>
                 |                                 <name>/ <C text>
                 |                                       |  hsmd.reader: machine.components
                 +------------- hsmc.gencode ------------+
                                    |  checked against the components of T: the type,
                                    |  the id, the names, the choices, the required
                                    v
                          <out>/cyb_config.h   every parameter of the program's components:
                                               the value of the diagram or the default
         included by sm.c, by the platform headers with parameters, by the project sources
```

A declared component is in the program even when it is `optional` and
unused; the others keep the inference by use, so a diagram without components
builds as before. The parameters belong to the target, `platform/` of the
diagram (D26): an Arduino Uno diagram run on the console keeps the parameters
of the console's modules; its instances keep theirs, the console has the
drivers of the Uno.

## The events

The C dispatcher is synchronous: `CybMsm_dispatch()` runs one event to
completion and returns. The HAL that detects an event dispatches it at once:

```
 entry file              HAL module                 dispatcher               sm.c
 +-------------+         +----------------+         +---------------+        +---------------+
 | loop pass   | - call >| scan the pins, |         |               |        |               |
 |             |         | the clock      | - sig > | CybMsm_       | - evt >| state handler |
 |             |         |                |         | dispatch      |        |               |
 +-------------+         +----------------+         +---------------+        +---------------+
                                 ^                                                   |
                                 +------------- serial.print(), hal_*() -------------+
```

The generator emits no event checks; the components only name their events,
so that the signal enum and the check of the diagram know them. An event is
dispatched from the loop context only: never from an interrupt and never from
an action of the machine. The loop gives the run to completion, as the event
loop of M. Samek does (PSiCC2, 6.3.3): a dispatch returns before the next loop
action runs. An interrupt sets a flag that the module's loop function turns
into an event.

The signals are numbered by the generator in `sm.h`: the signals of the
components first, then the events typed in, listed in `events/` (D37). The HAL includes `sm.h` and calls
`SIGNAL_DISPATCH(&the_sm, KEY_OK_SIG)`. A component signal unused by the
diagram is still numbered and reaches the top state, which ignores it.

## The generated code

One C function per state, in the style of the dispatcher (M. Samek):

```
 diagram                                sm.c
 Setup                                  static CybState state_Setup(void *const me, const CybEvt *const e)
   entry/ led13.off();                  {   switch (e->sig) {
   KEY_LEFT [time_mode > 60]/               case CYB_ENTRY_SIG: led13.off(); return CYB_HANDLED();
     time_mode -= 60;                       case KEY_LEFT_SIG:  if (time_mode > 60) {
 Setup --KEY_OK/--> Game                                            time_mode -= 60; return CYB_HANDLED(); }
                                                                break;
                                            case KEY_OK_SIG:    return Q_TRAN(&state_Game);
                                            }
                                            return Q_SUPER(&CybHsm_top);
                                        }
```

* a transition runs its behaviour in the handler and returns `Q_TRAN()`, the
  dispatcher then exits and enters the states: the order `actionFirst`;
* an event not taken by a state (no transition, false guards) goes to the
  enclosing state through `Q_SUPER()`: the default propagation `block`;
* the initial pseudostate of a composite state is the `CYB_INIT_SIG` case of
  the state; a choice is a handler of its own that answers `CYB_INIT_SIG`
  with its branches. The dispatcher sends `CYB_INIT_SIG` to every state it
  enters last, so a choice is resolved after the exits of the first segment
  (behaviour, exit, choice, behaviour, entry - as `hsmd`);
* `#line` directives name the element of every block, so the compiler reports
  a mistake of the action text by the element of the diagram.

## The entry point

The platform owns the entry point. Its template is filled with the calls the
components declare and becomes the entry file of the program; the template
decides whether a loop exists:

```
 ArduinoUno main.ino.in        LinuxConsole main.c.in               a platform without a loop
 void setup(void)              int main(int argc, char **argv)      int main(void)
 {                             {                                    {
     ${hal_init}                   cyb_console_args(argc, argv);        ${hal_init}
     sm_init();                    ${hal_init}                          sm_init();
 }                                 sm_init();                           start_scheduler();
 void loop(void)                   while (!the_sm_finished          }
 {                                        && cyb_console_running()) {
     ${hal_loop}                       ${hal_loop}
     ${loop_code}                      ${loop_code}
 }                                 }
                                   return 0;
                               }
```

## The platforms

| Platform | Entry | Build | Upload / run | Time |
|---|---|---|---|---|
| `ArduinoUno` | `<sketch>.ino` | `arduino-cli compile --fqbn arduino:avr:uno` or `make` (avr-gcc) | `arduino-cli upload` or `avrdude` | `millis()` |
| `MicrobitV1` | `main.c` | `make` (arm-none-eabi-gcc) | the `.hex` copied to the drive `MICROBIT`; the emulator build in QEMU | TIMER0, 1 ms |
| `LinuxConsole` | `main.c` | `make` (gcc) | the program, stdin to the terminal | a virtual clock, or the wall clock with `--realtime` |

The Linux console platform is the test HAL: its console module reads the
events from the standard input (an event name, `+N` to advance the virtual
clock by N ms, `@` lines for the pins and the button instances), and its
trace header prints the states entered and left. It has the serial and pins
modules and the drivers of Arduino Uno, so an Uno diagram using them runs its
scenarios unchanged. The
project gives its own stubs of the device HAL for this platform; they print
their calls. A scenario file fed to the program gives a reproducible trace.

## The Arduino toolchains

The Uno program carries the build files of both toolchains, so it is built
either way and opens in the Arduino IDE as it is. `hsmc-build` takes the first
toolchain of the platform found installed:

```
                    hsmc-build [--upload] [--toolchain ID | HSMC_TOOLCHAIN]
                                        |
                     the first toolchain whose probe holds
              +-------------------------+--------------------------+
              v                                                    v
 arduino-cli + core arduino:avr                 make + Ubuntu 20.04+ packages
 +------------------------------------+         +----------------------------------------+
 | sketch.yaml                        |         | Makefile: avr-gcc, avr-libc,           |
 | compile --fqbn arduino:avr:uno     |         |   the core of /usr/share/arduino       |
 | the libraries of arduino-cli       |         |   (arduino-core 1.0.5 | -core-avr 1.8) |
 | upload --port                      |         |   the libraries found on disk          |
 | port: arduino-cli board list       |         | make upload: avrdude -c arduino        |
 +------------------------------------+         | port: /sys/class/tty, the USB ids      |
              |                                 +----------------------------------------+
              +------- the port must be writable (the group dialout) -----+
```

No toolchain installed is an error naming the packages of each.

## The Arduino libraries

The HAL names the libraries it needs; the sources name more through their
`#include` lines. One resolver finds them on disk for the Makefile and for the
export; `arduino-cli` keeps its own.

```
 hal/<P>.json "libraries"  +  #include <X.h> of the program files
                        |
                        v  hsmc.arduino
 installed: HSMC_LIBRARIES, the arduino-cli user directory, ~/Arduino/libraries,
            ~/sketchbook/libraries
 bundled:   the core libraries ($ARDUINO_DIR, the arduino-cli core): Wire, SPI ...
                        |
          +-------------+---------------------------+
          v                                         v
 make: -I and the sources in the Makefile   export: the installed ones copied
                                            into src/<library>/ of the sketch
```

## The Arduino IDE export

```
 hsmc-export DIAGRAM FOLDER          FOLDER/<sketch>/
                                       <sketch>.ino, sm.c, sm.h, hsm.c, hsm.h, the HAL
                                       src/LCD_I2C/  LCD_I2C.h, LCD_I2C.cpp, LICENSE
                                       README.txt    the board, the copied libraries

 #include <LCD_I2C.h>   -->   #include "src/LCD_I2C/LCD_I2C.h"
```

The IDE (1.8, 2.x) compiles the `src/` folder of a sketch but looks for a
`<header>` in the installed libraries only. The relative include finds the
copy, so the sketch builds without the library and, with it installed, the
library is not compiled twice. The bundled libraries are not copied: every IDE
has them.

## The micro:bit

The micro:bit v1 is an nRF51822 (Cortex-M0, 16 MHz, 256 KB flash, 16 KB RAM)
with a 5x5 LED matrix, two buttons, a motion sensor (v1.3: MMA8653 and
MAG3110, v1.5: LSM303AGR), a radio and the interface chip, which gives the USB
drive and the serial port. The program owns the whole chip: no SDK, no
softdevice; the platform brings the startup, the linker script, the system
calls of newlib and the registers it uses.

```
  main.c                         HAL modules (loop actions)            interrupts (flags, pins)
 +---------------------+        +-----------------------------+       +------------------------+
 | board, HAL init     |        | clock   ms -> TIME_TICK...  | <---- | TIMER0  1 ms tick      |
 | sm_init()           |        | serial  lines -> events     | <---- | UART0   RX ring        |
 | for (;;) {          | -call> | button buttonA, buttonB     |       |                        |
 |   loop actions      |        | display scroll, animate     | ----> | TIMER2  rows 1-3       |
 |   sm_loop()         |        | pins    touch P0-P2, tone   | ----> | TIMER1  PWM, tone      |
 |   wait (WFI)        |        | motion  TWI0, gestures      |       |                        |
 | }                   |        | radio   frames -> event     | <---- | RADIO   frame received |
 +---------------------+        +-----------------------------+       +------------------------+
                                       |  SIGNAL_DISPATCH                 ^
                                       v                                  | display.show() ...
                                 dispatcher, sm.c  -----------------------+
```

The interrupts only count, buffer and drive pins; the events come from the loop
(D3). The tick wakes the loop every millisecond. A module whose events the
diagram does not use and which it never calls stays idle: the motion sensor is
not polled, the radio is off, the touch pins are free.

The display keeps one image of 25 bits. Every way to show something ends in it:

```
 display.show(".#.#." "#####" ...)     -- picture --+
 display.symbol("♥")                    -- font -----+--> image (25 bits) --> TIMER2: 3 rows x 9 columns,
 display.image(v), .pixel(x, y, on) -----------------+         ^              the 5x5 map, the brightness
 display.scroll("I ♥ U", ms)      -- loop: a column a step ----+
 display.animate("↑→↓←", ms)      -- loop: a glyph a frame ----+--> DISPLAY_DONE at the end
```

The font holds ASCII, Cyrillic, mathematical signs, arrows and symbols. Its
glyphs are drawn in `glyphs.txt` of the platform; `hsmc.microbit` turns the
file into `cyb_font.c` and checks the string literals of the diagram against
it.

The program is uploaded by copying its `.hex` to the drive; the interface chip
flashes it and mounts the drive again, with `FAIL.TXT` on an error:

```
 hsmc-build --upload       hsmc.drive                                 the board
 +---------------+         +--------------------------------+          +-------------------+
 | build .hex    | ------> | the mounts holding DETAILS.TXT | -- cp -> | MICROBIT drive    |
 |               |         | else udisksctl mount           |          | interface chip    |
 |               | <------ | waits for the drive, FAIL.TXT  | <------- | flashes, remounts |
 +---------------+         +--------------------------------+          +-------------------+
```

The emulator build replaces the clock by the virtual clock and the serial port
by the protocol of the Linux console, so every diagram scenario of the tests
runs on a Cortex-M0 model of the board and must print the trace of the console:

```
 scenario .in --stdin--> qemu-system-arm -M microbit --UART--> serial module: NAME, +N, EOT,
                                                                 @buttonA 1 (the devices QEMU lacks)
 trace .txt  <--stdout--          (the emulator build)  <-UART-- ENTER, EXIT, EVENT, prints,
                                                                 DISPLAY rows; EOT: exit 0
```

QEMU has no RTC, I2C, ADC or radio and no buttons or LEDs to watch: the
emulator build takes the buttons (and later the pads, the motion samples, the
radio frames) from its input and prints the display, so the timing of the
modules runs on the virtual clock and the scenarios are reproducible. `+N` runs
N passes of a millisecond, as the loop of the board: every loop action (the
button scan, the display, the motion samples) sees each millisecond in turn. Every
wait on a peripheral has a time limit, so the absent devices read as missing.

## The dispatcher

The dispatcher sources are copied into every program. The generator finds
them in `HSMC_DISPATCHER_DIR`, in the installed `share/hsm-dispatcher-c`, or in
the sibling source tree `../hsm-dispatcher-c`. The generator depends on these
properties of the dispatcher: the `CYB_INIT_SIG` drill-down after a
transition, the local transitions between a composite state and its substates
(PNST 1044, 6.3.2) and the hook of the broken contracts (the depth, a choice
without a true branch).

## The tools

| Command | Does |
|---|---|
| `hsmc-gencode` | writes the program into a directory |
| `hsmc-build` | generates and builds, the compiler errors by element; `--toolchain`, `--upload [--port PORT]` (Arduino: the port detected; micro:bit: the drive found; the console: the program named), `--run` (Linux; micro:bit: the emulator) |
| `hsmc-export` | writes the Arduino IDE sketch with the libraries copied |
| `hsmc-check` | generates and compiles the machine with the host compiler, reports by diagram element (text or JSON) |
| `hsmc-new` | makes a project: the folder, the diagram of the platform, the git repository |

## The editor plugin

The CyberiadaPro plugin runs these commands for the diagrams with
`platformLanguage/ C` in `CGML_META`: check, generate, build, upload and the
Arduino IDE export as one-shot actions, a scenario run and a session for any C
diagram. The platform is `platform/` of the diagram (D20): the actions that
generate for it need it. The editor gives a one-shot action no input, so the
interactive run is a session: `hsmc session` stands between the editor and the
program.

The actions are the same on every platform (D24); the platform of the diagram
decides what they do, and the window title of the editor shows it:

```
 blink.graphml (ArduinoUno) - CyberiadaPro
 [check] [generate] [build] [upload] [run]                the same buttons
                                |
 platform/       upload                                 the port, the toolchain
 ArduinoUno      arduino-cli or make (avrdude), the port   kept per diagram
 MicrobitV1      a copy of the .hex to the drive MICROBIT
 LinuxConsole    none: the program runs on this computer, its path printed
```

A scenario and a session run where the platform runs its programs (D21):

```
 platform/ of the diagram     the program of the run           started as
 LinuxConsole, none           the console program              <program> --session
 MicrobitV1                   the emulator build (QEMU)        make run SESSION=1
 ArduinoUno (runOn)           the console program, the         <program> --session
                              hal/LinuxConsole.json of the project
```

```
 CyberiadaPro            hsmc/session.py                       the program, session mode
 +-----------+ JSON-RPC  +---------------------------+  lines  +------------------------+
 | event line| --------> | event: queued             |         |                        |
 | Step, Run | --------> | step, run: an event, a    | ------> | NAME: dispatch         |
 |           |           |   tick of the clock       | ------> | +N: the virtual clock  |
 | Restart   | --------> | restart: the program anew |         |                        |
 | canvas    | <-------- | state: active, fired,     | <------ | ENTER, EXIT <id>       |
 | history   | <-------- |   time; history           | <------ | FIRE <id>, EVENT <name>|
 | output    | <-------- | log                       | <------ | the prints, ERROR      |
 +-----------+           +---------------------------+ <------ | READY <ms>: step over  |
                          builds the program once                +------------------------+
```

A project is made by `hsmc-new` on the command line or by CyberiadaPro itself, the
plugin has no action for it (D22); both take the platform from its description:

```
 the command line                hsmc-new                              the disk
 hsmc-new --platform P           +-------------------------------+
          FOLDER blink --------> | the name, the platform, the   |
                                 |   folder checked              |
 platforms/P/platform.json       | the diagram (CyberiadaML)     | --> blink/blink.graphml
   ignore ---------------------> | .gitignore                    | --> blink/.gitignore
     |                           | git init, when git is found   | --> blink/.git/
     | brought by the plugin     +-------------------------------+
     v
 CyberiadaPro, New Project...  CYBERIADA.md, the architecture, the program, the data, git
```

The trace hooks of the generated code carry the element identifiers, so the
marks need no name lookup; the human trace of the console stays as it was.
The micro:bit emulator build speaks the same lines in its session mode and
adds the display and the pins as log lines; its devices driven by `@` lines
stay a matter of the scenario files.

## The code layout

```
hsmc/             cli.py, gencode.py, manifest.py, platform.py, arduino.py, drive.py,
                  microbit.py, check.py, findings.py, plugin.py, session.py, project.py
platforms/        ArduinoUno/, MicrobitV1/, LinuxConsole/: platform.json, templates, HAL sources
editor-plugin/    plugin.json, i18n, icons
test/             graphs/<name>.graphml + .in (scenario) + .txt (trace); microbit/ the same
                  for the micro:bit modules; unit tests
examples/         microbit/: the example diagrams of the micro:bit, their scenarios and traces
docs/             ARCHITECTURE.md, SPECIFICATION.md, COMMENTS.md
```

The tool is distributed under the GNU GPL 3; the platform HAL sources and
templates, copied into the user programs, under the GNU LGPL 3, as the
dispatcher.

## Testing

`ctest` runs the unit tests of the modules, then every diagram of
`test/graphs` on the Linux console platform: generated, compiled with
`-Wall -Werror`, fed its scenario, the output compared with the expected
trace; the diagrams expected to be refused must be refused. The same diagrams
are compiled for Arduino Uno by each toolchain installed, the hsm-box sketch
is exported and compiled without its library installed, and the plugin is
tested in CyberiadaPro when it is available. With the ARM compiler the
diagrams are built for the micro:bit, and with QEMU their scenarios run on the
emulator build against the console traces (but `pins`: the console pins 0-31
are not the board's); the diagrams of `test/microbit`
drive the micro:bit modules through the emulator input against their own
traces. The diagrams with components set the parameters every platform has
(the console trace holds on the emulator too), the parameters of Arduino Uno
on its console (left out there, compiled for the board) and the wrong ones
(refused).
