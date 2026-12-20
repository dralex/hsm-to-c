# What the Platforms Need

hsm-to-c writes the C program of a diagram by itself. The compiler that builds it and
the tools of the board are installed separately: find the platform of your diagram
(`platform/` of `CGML_META`) in the table, then the section of your system.

```
 diagram --> hsm-to-c --> C program --> compiler, make --> the board or the emulator
             (no tools                  (installed as      (its serial port, its USB
              needed)                    told below)        drive; QEMU)
```

| Platform | Build | Upload | Run in the editor, scenario |
|---|---|---|---|
| `LinuxConsole` | a C compiler, `make` | not needed | the same |
| `ArduinoUno` | `arduino-cli` with the core `arduino:avr` (Ubuntu: or the packages below) | the same | the tools of `LinuxConsole` |
| `MicrobitV1` | `make`, the ARM compiler with newlib | `make` | also `qemu-system-arm` |

* Generate and Export for the Arduino IDE need none of these tools.
* Check needs the C compiler (`cc`) on every platform.
* Monitor needs pyserial.
* A missing tool is named with what to install, in the log of the action.

`LinuxConsole` is the console of any system, Windows and macOS as well.

## Ubuntu

20.04 and later, every tool from the Ubuntu packages:

| For | Install |
|---|---|
| `LinuxConsole`, Check | `sudo apt install gcc make` |
| `ArduinoUno`, 22.04 and later | `sudo apt install make gcc-avr avr-libc avrdude arduino-core-avr` |
| `ArduinoUno`, 20.04 | `sudo apt install make gcc-avr avr-libc avrdude arduino-core` |
| `MicrobitV1` | `sudo apt install make gcc-arm-none-eabi libnewlib-arm-none-eabi udisks2` |
| `MicrobitV1` on the emulator | `sudo apt install qemu-system-arm` |
| Monitor | `sudo apt install python3-serial` |

The upload to Arduino Uno and Monitor open the serial port: add yourself to its group,
then log in again.

    sudo usermod -aG dialout $USER

`arduino-cli` is taken instead of the packages when it is installed: on Ubuntu 26.04
`sudo apt install arduino-cli`, before that the program of arduino.cc. It needs the core:

    arduino-cli core install arduino:avr

## Windows

Windows 10 or later, 64-bit. "Added to Path" below means: Start, type `environment
variables`, *Edit environment variables for your account*, `Path`, *Edit*, *New*, the folder.
Restart CyberiadaPro afterwards.

1. **`LinuxConsole`, Check, and the runs of every platform: w64devkit** - a C compiler, `make`
   and the shell the builds use.
   * Download `w64devkit-x64-<version>.7z.exe` from
     <https://github.com/skeeto/w64devkit/releases>, run it and unpack, for example, into `C:\`.
   * `C:\w64devkit\bin` added to Path.
2. **`ArduinoUno`: arduino-cli.**
   * Download the Windows `.msi` from
     <https://docs.arduino.cc/arduino-cli/installation/> and run it.
   * In a new command prompt:

         arduino-cli core install arduino:avr

   * When `arduino-cli` is not found there, its folder added to Path.
3. **`MicrobitV1`: w64devkit (1) and the Arm GNU Toolchain.**
   * Download `arm-gnu-toolchain-<version>-mingw-w64-x86_64-arm-none-eabi.msi` from
     <https://developer.arm.com/downloads/-/arm-gnu-toolchain-downloads> and run it.
     Take `arm-none-eabi`, not another target.
   * Its `bin` folder added to Path.
4. **`MicrobitV1` on the emulator: QEMU.**
   * Download the installer from <https://qemu.weilnetz.de/w64/> (the Windows builds the
     QEMU site links to) and run it.
   * `C:\Program Files\qemu` added to Path.
5. **Monitor: pyserial** - the CyberiadaPro installer brings it.

## macOS

1. **`LinuxConsole`, Check, and the runs of every platform: the Command Line Tools.**

       xcode-select --install

2. **`ArduinoUno`: arduino-cli** - the script of Arduino puts the program into
   `~/.local/bin` (Apple Silicon: `brew install arduino-cli` too).

       mkdir -p ~/.local/bin
       curl -fsSL https://raw.githubusercontent.com/arduino/arduino-cli/master/install.sh | BINDIR=~/.local/bin sh
       ~/.local/bin/arduino-cli core install arduino:avr

3. **`MicrobitV1`: the Arm GNU Toolchain**, `arm-none-eabi`, the `.pkg` from
   <https://developer.arm.com/downloads/-/arm-gnu-toolchain-downloads>.
   * Apple Silicon: the last version, `darwin-arm64`.
   * Intel: 14.2.rel1, `darwin-x86_64`, the last one made for it.
4. **`MicrobitV1` on the emulator: QEMU** - `brew install qemu`. Homebrew has no ready
   package for Intel Macs, it compiles QEMU there.
5. **Monitor: pyserial** - `python3 -m pip install --user pyserial`.

An app opened from the Finder does not know the folders of your shell. Add them to `PATH`, then
install the plugin again: it keeps the `PATH` it was installed with.

    echo 'export PATH="$HOME/.local/bin:/Applications/ArmGNUToolchain/<version>/arm-none-eabi/bin:$PATH"' >> ~/.zprofile
    source ~/.zprofile
    python3 -m hsmc plugin

Restart CyberiadaPro.

## Check

In a new terminal (Windows: a new command prompt), the commands of your platform answer:

| Platform | Commands |
|---|---|
| `LinuxConsole` | `cc --version`, `make --version` |
| `ArduinoUno` | `arduino-cli core list` shows `arduino:avr` |
| `ArduinoUno`, the Ubuntu packages | `avr-gcc --version`, `avrdude -?` |
| `MicrobitV1` | `arm-none-eabi-gcc -print-file-name=nano.specs` prints a path, not the bare name |
| the emulator | `qemu-system-arm --version` |

Then in CyberiadaPro: Build, with the diagram open.

## The Board

Leave Port of Upload and Monitor empty: a board connected alone is found. With
several boards, or when it is not found, give it:

| | Ubuntu | Windows | macOS |
|---|---|---|---|
| Arduino Uno, Monitor | `/dev/ttyACM0` | `COM3` | `/dev/cu.usbmodem101` |
| micro:bit, Upload | `/media/<user>/MICROBIT` | `E:/` | `/Volumes/MICROBIT` |

* A clone of Arduino Uno is `/dev/ttyUSB0` on Ubuntu; its serial chip (CH340) may need the driver
  of its maker on Windows.
* Close the other programs that hold the port: the Arduino IDE, a second Monitor.

## What Differs by System

* The packages of Ubuntu (`make`, `avr-gcc`) build Arduino Uno on Ubuntu only; Windows and
  macOS take `arduino-cli`.
* The console has no `--realtime` on Windows.
* The platforms are tested on Ubuntu. The builds of Windows and macOS use the same
  commands and have not been tested there yet.
