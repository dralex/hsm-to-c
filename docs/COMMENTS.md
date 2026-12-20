# The Comments of an HSM-to-C Diagram

Document version: 0.5 (2026-12-20), the aliases of the events; 0.4 (2026-12-19), the modules as objects; 0.3 (2026-12-13), the instances of the parts

The states and the transitions carry the action text; the comments carry the
rest of the C program. The keys are the convention comments of
`hsm-to-python` (see its `docs/COMMENTS.md`) with C content, in the same two
forms: a formal comment named by the key, or an informal comment whose first
line is the key. The key ignores case, underscores, extra spaces and a
trailing colon; the same key used twice appends its content.

```
 the diagram                                 the program
 ─────────────────────────────────           ─────────────────────────────────────
 CGML_META platform/ ArduinoUno ──────────▶  the platform: templates, HAL, build
           platformLanguage/ C
 Init Scripts: util.h util.c  ────────────▶  the files copied, util.h included by sm.c
 Global Initialization        ────────────▶  sm.c, file scope, after the includes
 the states, the transitions  ────────────▶  sm.c, the state handlers
 Loop                         ────────────▶  sm.c, sm_loop(): every pass of the loop
 CGML_COMPONENT buttons       ────────────▶  cyb_config.h: the parameters of the HAL module
 Arguments                    ──▶ ignored, with a warning
 any other comment            ──▶ not in the program
```

## Global Initialization

C code at the file scope of `sm.c`: the variables of the diagram, the helper
functions, the `#include` of the C library. The variables are visible to every
block of the diagram and to the `Loop` code:

```
#include <stdio.h>

int time_mode;
int red, green;
```

Every block of the diagram is C code in a function of `sm.c`, so a variable
declared in a block is local to that block.

## Init Scripts

The names of files beside the diagram, separated by spaces or lines. They are
copied into the program; the `.h` files are included by `sm.c` before the
`Global Initialization` code, the `.c` and `.cpp` files are built with it.

## Loop

C code run in every pass of the loop of the platform, after the loop actions
of the HAL. The platforms without a loop do not run it.

## Components

`CGML_COMPONENT <type>` with `type/ <type>` sets the parameters of the HAL
module `<type>`, one `name/ value` a paragraph; the module and its parameters
are listed in `SPECIFICATION.md` (Parameters, The Components of a Diagram):

```
CGML_COMPONENT serial
type/ serial

baud/ 9600
```

The diagram calls the module as an object (`serial.println("ready");`) and
names its events as they are (`TIME_TICK`). A part is an instance of a driver
(`CGML_COMPONENT ok`, `type/ button`, `pin/ 7`, see `SPECIFICATION.md`, The
Part Drivers): its events are `ok.CLICK`, its methods `ok.pressed()`, and
`CGML_COMPONENT constants` defines the constants of the program,
`CGML_COMPONENT aliases` its own names of the events (`START/ ok.CLICK`).

## The meta information

`platform/` in `CGML_META` selects the platform (`ArduinoUno`,
`LinuxConsole`); `--platform` of the commands overrides it, so one diagram is
built for the device and tested on the console. `platformLanguage/ C` marks the
diagram for the editor plugin.
