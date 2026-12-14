# BBC micro:bit v1 examples

Diagrams for the platform `MicrobitV1`, each with a scenario of the emulator
(`.in`) and its trace (`.txt`, checked by the `microbit` test).

| Diagram | Shows |
|---|---|
| `reaction.graphml` | a reaction game: A starts, the heart comes after a random time, A again; the time scrolled, B the best one; a press too early - a cross and a tone on P0 |
| `radio.graphml` | messages over the radio, group 1: A a heart, B a dice number, a shake a value; a received number or text shown |
| `level.graphml` | a dot rolling to the lower side, a shake scrolls a message, face down dims the display; A: the compass, `?` until the board is turned around, then an arrow to the north |

    hsmc-build reaction.graphml --upload                  # the board on its drive MICROBIT
    hsmc-build reaction.graphml --run --input reaction.in # the emulator
    make -C build/MicrobitV1/reaction run                 # the emulator, the events typed

On the emulator the devices QEMU lacks are lines of the input: `@buttonA 1`
presses the button A, `@ACCEL 0 0 -1024` lays the board flat, `@RADIO 1 <hex>` brings
a packet (see `docs/SPECIFICATION.md`, The Emulator Build). The radio example
talks to MakeCode programs of the same group too.
