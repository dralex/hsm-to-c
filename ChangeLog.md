# hsm-to-c project changelog

## Version 0.3.1 (unreleased)

Added:
- the actions Build the program and Run a scenario of the editor plugin may be prepared by the
  assistant of the editor (`hand_over`): the user starts them.

## Version 0.3.0

Added:
- the ports `touch-in`, `tone-out`, `servo-out` of the micro:bit and the console (`pad.DOWN`,
  `sound.play(440, 200)`, `sound.DONE`, `arm.angle(90)`); the driver field `limitGroup`, the `pin` of a
  signal: `PIN0_DOWN` of a pad that is a port is refused;
- the settings `group` and `power` of the micro:bit radio; the module `rng` (`rng.range()`), the
  random numbers of `sensors.random()`, rewritten by `tools/hal-objects.py`.

## Version 0.2.0

Added:
- `names` of a platform: the identifiers of its HAL the code may use (`CYB_*`), for the checks of
  CyberiadaPro;
- `CGML_COMPONENT aliases`: the program's own names of the events (`START/ ok.CLICK`) in the
  triggers and in the input;
- the ports of the board as parts: `digital-in` (`RISE`, `FALL`, `CHANGED`), `digital-out`,
  `analog-in`, `pwm-out`; the driver fields `capability`, `limit`, `settings`; the devices `button`,
  `led` and the `timer` one code for every platform over its pins (`platforms/common`);
- the platform `MicrobitV1`: the BBC micro:bit v1.3 and v1.5 bare metal (the
  startup, the linker script and the registers of the platform, no SDK),
  built by `gcc-arm-none-eabi` and newlib of Ubuntu 20.04 and later; the HAL
  of the timer (TIMER0), the serial port, the buttons A and B (the built-in
  instances `buttonA`, `buttonB`), the display (pictures, the font `glyphs.txt` of ASCII, Cyrillic and
  symbols, scrolling, animations), the pins (PWM, servo, tone, touched pads),
  the temperature and random numbers, the motion sensor of both boards
  (gestures and compass as the DAL) and the radio packets of MakeCode;
- the upload by a copy to the USB drive of a board (`drive`, `hsmc.drive`),
  the flashing waited for, `FAIL.TXT` reported;
- the micro:bit emulator build on `qemu-system-arm -M microbit`: the console
  protocol on the UART (`+N` runs the clock a millisecond a pass, as the loop
  of the board), the devices QEMU lacks driven by `@` lines, the
  display, the pins and the packets printed; `hsmc-build --run` (`runEnd`);
- `hsmc.microbit`: the font table of the program from `glyphs.txt`, the check
  of the picture and text literals of the display calls (`display`);
- the scenario and the session of a micro:bit diagram on its emulator (the
  session mode `make run SESSION=1`), of an Arduino Uno one on the console;
  the platform fields `session`, `runOn`, `runRequires`, `runInstall`;
- Arduino Uno on every Ubuntu from 20.04: the toolchain `make` (the generated
  Makefile, gcc-avr, avr-libc, avrdude, the packaged Arduino core 1.0.5 or
  1.8) beside `arduino-cli`, taken when arduino-cli is not installed;
  `hsmc-build --toolchain`, `HSMC_TOOLCHAIN`;
- the Arduino libraries found on disk (the places of the IDE and of
  arduino-cli, `HSMC_LIBRARIES`) with the libraries they include;
- the upload port from sysfs without arduino-cli, the only USB serial port of
  a clone board, the check of the port access (the group `dialout`);
- `hsmc-export`: the Arduino IDE sketch, the installed libraries copied into
  its `src/`; the plugin action Export for the Arduino IDE, the parameter
  Toolchain;
- `hsmc-new`: a folder with the diagram of a platform (an initial pseudostate,
  a state, an empty Global Initialization comment), `.gitignore` and a git
  repository; a command only, CyberiadaPro makes the projects of the editor;
- the component fields `optional` (in a program only when its diagram, its
  Init Scripts or a component that is not optional names its functions or
  events) and `inputEvents` (dispatches the events typed in by their names);
- Arduino Uno: the serial port (115200 baud, the events by name) and the pins
  (digital, analog with the 1.1 V reference, PWM), with the functions of the
  micro:bit, optional; the same modules on the Linux console, driven by the
  lines `@PIN`, `@ANALOG`, their outputs printed;
- the micro:bit: `hal_analog_reference()`, the supply or the 1.2 V band gap;
- the parameters of a component (`parameters`: the macro, the type or the
  values, the default), set by `CGML_COMPONENT <type>` of the diagram and
  written into the generated `cyb_config.h`; the knobs of the platform HAL
  declared: the tick, the serial speed (Arduino Uno), the scroll, the PWM period, the
  motion sampling, the compass span, the radio queue (micro:bit);
- the parts: `CGML_COMPONENT <id>` of a driver type is an instance (`ok` with
  `type/ button`, `pin/ 7`), its events `ok.CLICK` (the C signal
  `ok_CLICK_SIG`), its methods `ok.pressed()` (the generated `cyb_parts.h`,
  `cyb_parts.c`); the drivers `button` (down, up, clicks, long, `activeHigh`),
  `led`, `pin` (a named pin) and `lcd1602-i2c` (2 rows buffered, `print`,
  `fixed`, `flush`; Arduino Uno and the Linux console); the built-in instances `led13`
  (Arduino Uno), `buttonA`, `buttonB` (micro:bit) when the diagram uses them;
  the drivers of a project (`drivers` of its HAL); the platform fields
  `drivers`, `instances`, `board`, `types`;
- the open component `CGML_COMPONENT constants`: its lines `NAME/ value` are
  the macros of `cyb_config.h`;
- the lines `@<id> 1`, `@<id> 0` of the console and the emulator press and
  release a button instance; the console prints `LED <id> <level>` and the
  changed rows of a display, `LCD <row> |<text>|`;
- the build line: `CYB_BUILD` of `cyb_config.h` (the diagram in its project,
  the git commit, `+` when changed), printed as `# cyberiada <CYB_BUILD>` by the
  serial port at the start and on the input line `?`, by the console and the
  emulator on `?` only;
- `python3 -m hsmc monitor` and the plugin action Monitor the controller...:
  the lines of a board through its serial port (pyserial) and the events sent
  to it, an observed session of CyberiadaPro;
- the session and the monitor send the lines of the program as `line` to an
  editor of the session protocol 2 (the recordings of CyberiadaPro);
- the plugin brings the descriptions of the platforms to the projects of
  CyberiadaPro (`platforms`); the platform field `ignore`, the `.gitignore` of a
  new project;
- the active level of the parts by their wiring (`wiring` of a driver parameter),
  the pin of an LED on its anode or its cathode (a list of `port`): CyberiadaPro
  writes them into the diagram;
- a scenario is the stream of the session `run` (`input`): its lines stepped, or run
  to the last one; the actions `run` and `monitor` are the sources of the
  recordings of CyberiadaPro (`record`);
- Windows and macOS: the install hint of a toolchain by system (`install`,
  `runInstall`), the ports of the monitor from the list of pyserial, the micro:bit
  drive of `/Volumes` and of the drive letters, the `.exe` of a console program,
  the console without `--realtime` on Windows; `python3 -m hsmc plugin` keeps the
  `PATH` of the shell for an app of macOS;
- `docs/INSTALL.md`: what the platforms need on Ubuntu, Windows and macOS;
- the wheel takes the C dispatcher sources from the wheel of `hsm-dispatcher-c`.

Changed:
- the toolchain of the Linux console is checked before a build and named with
  what to install, as of the other platforms; newlib of the micro:bit is found
  by its compiler, `NEWLIB_DIR` is gone;
- the modules are objects as the parts are: `serial.print_int(x)`, `clock.now()`,
  `display.scroll(text, 0)`; a module method has the `call` of its C, the `hal_` functions
  stay the C of the HAL and are still callable (D38);
- the one-shot timer is the part type `timer` (no element, `software`), as many as
  declared: `CGML_COMPONENT blink`, `type/ timer`, `blink.every(500)`, `blink.ELAPSED`; the
  module `timer` is `clock`; `hal_timer_*`, `TIMER_ELAPSED` refuse a diagram, naming what
  replaces them; `tools/hal-objects.py` rewrites a diagram of 0.14;
- the plugin has the same actions on every platform, their texts naming none;
  the port and the toolchain are kept per diagram (the values stored for all
  diagrams are not read); the state machine is chosen from the machines of the
  diagram, the current one first (CyberiadaPro with the plugin API 0.18);
- `hsmc-build --upload` of the Linux console builds the program and names it
  instead of failing;
- a `CGML_COMPONENT` comment sets the parameters of a module instead of being
  ignored: its identifier is the type, an unknown type, parameter or value
  refuses the diagram;
- a `CGML_COMPONENT` of a name both the platform and the project HAL have
  sets the project component, the platform one keeps its defaults;
- the plugin takes the platform from `platform/` of the diagram only: the
  parameter Platform is gone, check, generate, build and upload need
  `platform/`; `hsmc-build --run` and `hsmc session` build for the platform
  that runs the diagram;
- the platform format: `toolchains`, `arduino`, the placeholders `${fqbn}`,
  `${library_dirs}`, `${library_sources}`;
- an event no component raises refuses the diagram instead of a warning, naming
  the nearest event (`TIMER_TICK_1S`: `TIME_TICK_1S?`); the events typed in are
  listed in `events/` of `CGML_COMPONENT serial` on every platform, the platform
  field `inputEvents` is gone (the serial module of the console has it);
- the Debian package describes the micro:bit platform and suggests its tools:
  `gcc-arm-none-eabi`, `libnewlib-arm-none-eabi`, `qemu-system-arm`, `udisks2`;
  it recommends `python3-serial` for the monitor;
- a sketch name starts with a letter, a digit or `_`, 63 characters at most;
- the warnings of the generator name the diagram element (selected in the
  editor) by the state names; a transition without a guard before others is
  warned itself, an edge without a label noted.

## Version 0.1.0

Added:
- the generator: the C machine of a CyberiadaML diagram for the C dispatcher
  `hsm-dispatcher-c` (a handler function a state, the choices resolved by the
  dispatcher), `#line` directives naming the diagram elements;
- the HAL descriptions of the platform and of the project (`hal/<platform>.json`,
  the fields of the lapki-compiler components); the HAL dispatches its events;
- the entry point and the build files from the templates of the platform;
- the platforms Arduino Uno (an arduino-cli sketch, the `millis()` timer) and
  the Linux console (the events from the standard input, a virtual clock, the
  trace);
- the commands `hsmc-gencode`, `hsmc-build` (`--upload` with the port
  detected by `arduino-cli board list`, `--run --input`, `--diagnostics`: the
  compiler errors by element) and `hsmc-check` (the findings by element, the
  diagnostics file of the editor);
- `python3 -m hsmc session`: the session of CyberiadaPro on the Linux console,
  the active states and the fired transitions marked (the trace hooks carry the
  element identifiers, the console's `--session` mode);
- the CyberiadaPro plugin: check, generate, build, upload, a scenario run and a
  step by step run on the console for any C diagram.
