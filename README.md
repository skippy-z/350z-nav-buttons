# 350Z nav buttons to USB

Turns the factory navigation switch panel from a Nissan 350Z into a USB keyboard, so the original buttons and joystick work on anything that accepts a keyboard.

It needs an RP2040-Zero, four resistors and a small 3D-printed case. The board wakes the switch up, decodes its messages (SAE J1850 PWM) and sends ordinary key presses. The computer needs no driver.

![Finished adapter: connector, wires and closed case](docs/images/built-finished.jpg)

## What it should look like

With the lid off, showing the resistors and the RP2040-Zero soldered at GND, 1 and 2:

![Inside the finished adapter](docs/images/built-inside.jpg)

> [!TIP]
> When I made this one, I used female breadboard jumper wires. They happen to line up perfectly with the pins inside the nav unit, so they push straight on.

> [!IMPORTANT]
> The jumper wire colours in these photos **don't match** the colours in the diagrams. Go by the pin numbers, not the colours in the photos.

## What you need

- The nav switch panel, with the 7-wire connector shown [here](docs/images/breadboard-wiring.svg)
- Waveshare RP2040-Zero or a clone, **without** header pins soldered on
- 2 × 4.7 kΩ and 2 × 8.2 kΩ resistors, ¼ W
- A switched 12 V feed with a 1 A fuse
- 7 female breadboard jumper wires, to push onto the pins inside the nav unit
- USB-C **data** cable, thin wire, soldering iron and multimeter
- 3D-printed [case, lid and solder board](case)

> [!WARNING]
> The red and green wires carry about 5 V, and the RP2040 only tolerates 3.3 V. Never connect them to the board without the resistors, and never let 12 V touch red, green or the board.

## Wiring

![Wiring diagram](docs/images/wiring.svg)

Check your connector against the wire colours and positions before you connect anything. Other years or markets may differ.

## Make it

1. [Load the firmware](#load-the-firmware).
2. Follow the [build guide](docs/build-guide.md): printing, soldering, multimeter checks and fitting.
3. [Test the buttons](#test-the-buttons).

### Load the firmware

You need [Python 3](https://www.python.org/downloads/) on a PC, and this repository downloaded (**Code → Download ZIP**, or `git clone`).

1. Download MicroPython from [this page](https://micropython.org/download/RPI_PICO/). It is labelled "Raspberry Pi Pico", but it is the right file for the RP2040-Zero, which has the same chip. v1.29.0 is known to work.
2. Hold **BOOT** while plugging the board in, then copy the `.uf2` file to the drive that appears.
3. In a terminal opened in this repository's folder:

   ```
   python -m pip install mpremote
   python -m mpremote mip install usb-device-keyboard
   python -m mpremote cp firmware/navswitch.py firmware/nav_keys.py firmware/main.py :
   python -m mpremote reset
   ```

The board now starts by itself whenever it has power.

### Test the buttons

```
python -m pip install -r tools/requirements.txt
python tools/panel.py
```

Each button turns green while you hold it. The bottom line shows the key the PC received. Close Thonny and mpremote first, because only one program can use the board at a time.

## Keys

These are the defaults. **You can make any button send any key**, or a shortcut such as Ctrl+C: see [changing the keys](docs/changing-keys.md).

| Button | Key | Button | Key |
|---|---|---|---|
| Joystick | Arrow keys (diagonals send two) | Zoom in | F16 |
| Joystick press | Enter | Zoom out | F17 |
| BACK | Backspace | INFO | F18 |
| MAP | F13 | SETTING | F19 |
| DEST | F14 | VOICE | F20 |
| ROUTE | F15 | Day/night | F21 |
| | | CANCEL | F22 |

## If it doesn't work

| Problem | Try |
|---|---|
| Panel says "Board not found" | Use a USB cable that carries data |
| "Switch signal: nothing heard yet" | Check 12 V and ground at the switch, then red on 1 and green on 2 |
| Switch is heard, but buttons do nothing | Check green, its resistors, and the common ground. The switch ignores its buttons until the board answers it |
| Buttons work in the panel, but not in your app | Set the app to use the keys above, or [change the keys](docs/changing-keys.md) |

## What's in here

| Folder | Contents |
|---|---|
| [firmware](firmware) | The three files that go on the board |
| [case](case) | STL files, and the Python scripts that generate them |
| [docs](docs) | [Build guide](docs/build-guide.md), [changing the keys](docs/changing-keys.md) and [protocol notes](docs/protocol.md) |
| [tools](tools) | Button tester and message recorder for a PC |
| [research](research) | Original recordings and the experiments that found the wake-up message |
| [tests](tests) | Checks the decoder against the recordings, no hardware needed |

```
python -m unittest discover tests
python case/check_case.py
```

## Disclaimer

This is a hobby project, not connected with Nissan. You work on your car at your own risk. Released under the [MIT licence](LICENSE).
