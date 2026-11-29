# hsm-to-c project changelog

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
- the commands `hsmc-gencode`, `hsmc-build` (`--upload`, `--run`) and
  `hsmc-check` (the findings by element, the diagnostics file of the editor);
- the CyberiadaPro plugin: generate, check, build, upload.
