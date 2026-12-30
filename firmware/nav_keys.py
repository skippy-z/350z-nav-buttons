# Turns the 350Z nav switch into a USB keyboard (RP2040-Zero or Pico).
# Needs navswitch.py and the usb-device-keyboard library.

import time
import usb.device
from usb.device.keyboard import KeyboardInterface, KeyCode as K

LAST_KEY = 0x73               # F24, the highest code the board can send
F13, F14, F15, F16, F17, F18, F19, F20, F21, F22, F23, F24 = range(0x68, LAST_KEY + 1)

# WHAT EACH BUTTON SENDS. Change the part in brackets, and keep the comma.
# Examples: (K.SPACE,)   (K.M,)   (K.LEFT_CTRL, K.C)   () for nothing
# All the key names are listed in docs/changing-keys.md.
KEYS = {
    0x47: (K.UP,),            # joystick up
    0x40: (K.UP, K.RIGHT),
    0x41: (K.RIGHT,),         # joystick right
    0x42: (K.DOWN, K.RIGHT),
    0x43: (K.DOWN,),          # joystick down
    0x44: (K.DOWN, K.LEFT),
    0x45: (K.LEFT,),          # joystick left
    0x46: (K.UP, K.LEFT),
    0x66: (K.ENTER,),         # joystick press
    0x63: (K.BACKSPACE,),     # BACK
    0x3B: (F13,),             # MAP
    0x23: (F14,),             # DEST
    0x48: (F15,),             # ROUTE
    0x25: (F16,),             # zoom in
    0x22: (F17,),             # zoom out
    0x3C: (F18,),             # INFO
    0x49: (F19,),             # SETTING
    0x26: (F20,),             # VOICE
    0x3A: (F21,),             # day/night
    0x21: (F22,),             # CANCEL
}
HOLD_MS = 350                 # held buttons repeat every 100 ms


class Keyboard(KeyboardInterface):
    """The library's keyboard, extended to allow keys up to F24."""

    def __init__(self):
        super().__init__()
        old = self.report_descriptor
        new = old.replace(b"\x25\x65", bytes((0x25, LAST_KEY)))
        new = new.replace(b"\x29\x65", bytes((0x29, LAST_KEY)))
        if len(new) != len(old) or new == old:
            raise RuntimeError("unexpected keyboard library version")
        self.report_descriptor = new


class NavKeys:
    def __init__(self, keyboard):
        self.keyboard = keyboard
        self.want = ()
        self.sent = ()
        self.heard = 0

    def on_message(self, data):
        """data: a message from the switch, 34 00 28 <n> then 34 <code> or 37."""
        if data[1:3] != b"\x00\x28":
            return
        if len(data) == 6 and data[4] == 0x34:
            self.want = KEYS.get(data[5], ())
            self.heard = time.ticks_ms()
        elif len(data) == 5 and data[4] == 0x37:
            self.want = ()
        self.tick()

    def tick(self):
        # Let go if the switch vanishes while a button is held.
        if self.want and time.ticks_diff(time.ticks_ms(), self.heard) > HOLD_MS:
            self.want = ()
        # Never waits: if USB is busy, this simply tries again next time round.
        if self.want != self.sent and self.keyboard.send_keys(self.want, 0):
            self.sent = self.want


def start():
    keyboard = Keyboard()
    usb.device.get().init(keyboard, builtin_driver=True)
    return keyboard


def run():
    import navswitch
    keys = NavKeys(start())
    # Also reports over USB serial, which tools/panel.py on the PC displays.
    navswitch.main(on_message=keys.on_message, tick=keys.tick)
