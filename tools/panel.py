"""Live view of the 350Z nav switch: buttons turn green while you hold them.

  python panel.py

Works with the RP2040-Zero (USB keyboard) or the Pico (recorder). Needs capture.py
in the same folder. The bottom lines show whether the switch can be heard, and
which key the PC received (only while this window is in front).
"""
import math
import queue
import sys
import threading
import time
import tkinter as tk

import capture

BUTTONS = {                       # code: (label, x, y, width, height)
    0x3B: ("MAP", 40, 60, 95, 80), 0x23: ("DEST", 140, 60, 95, 80),
    0x48: ("ROUTE", 240, 60, 95, 80),
    0x25: ("ZOOM +", 40, 150, 145, 60), 0x22: ("ZOOM \u2212", 190, 150, 145, 60),
    0x63: ("BACK", 390, 270, 160, 60),
    0x3C: ("INFO", 605, 60, 95, 80), 0x49: ("SETTING", 705, 60, 95, 80),
    0x26: ("VOICE", 805, 60, 95, 80),
    0x3A: ("DAY / NIGHT", 605, 150, 145, 60), 0x21: ("CANCEL", 755, 150, 145, 60),
}
JOYSTICK = {                      # code: (label, clockwise angle from up)
    0x47: ("Up", 0), 0x40: ("Up-right", 45), 0x41: ("Right", 90), 0x42: ("Down-right", 135),
    0x43: ("Down", 180), 0x44: ("Down-left", 225), 0x45: ("Left", 270), 0x46: ("Up-left", 315),
}
PRESS = 0x66
STICK_X, STICK_Y, STICK_R = 470, 145, 105
HELD, RELEASED = 0x34, 0x37
HOLD_TIMEOUT = 0.35               # held buttons repeat every 0.1 s

BACKGROUND, KEY, EDGE, TEXT = "#17181b", "#2b2d32", "#4a4d55", "#e8e8e8"
GREEN, SEEN = "#22c55e", "#15803d"
GREY, AMBER = "#a5a8b0", "#f59e0b"

# Friendlier names for the default keys on Windows.
KEY_NAMES = {0x25: "Left", 0x26: "Up", 0x27: "Right", 0x28: "Down", 0x0D: "Enter", 0x08: "Backspace"}
KEY_NAMES.update({0x7C + i: f"F{13 + i}" for i in range(12)})


def read_pico(out):
    """Background thread: keeps connecting, and puts (kind, value) on the queue."""
    import serial
    from serial.tools import list_ports
    while True:
        ports = [p.device for p in list_ports.comports() if p.vid == capture.PICO_VID]
        if not ports:
            out.put(("status", "Board not found: plug in its USB cable"))
            time.sleep(1)
            continue
        try:
            with serial.Serial(ports[0], 115200, timeout=0.5) as ser:
                out.put(("status", f"Connected on {ports[0]}. Press a button."))
                while True:
                    event = capture.parse(ser.readline().decode("ascii", "replace"))
                    if event and event["type"] == "frame" and event["gpio"] == 1:
                        for message in capture.messages(event):
                            out.put(("message", bytes.fromhex(message)))
                            out.put(("signal", True))
                    elif event and event["type"] == "status":
                        out.put(("signal", False))
        except serial.SerialException:
            out.put(("status", f"Can't use {ports[0]}: another program has it, or it was unplugged"))
            time.sleep(1)


class Panel:
    def __init__(self, root):
        self.root = root
        self.events = queue.Queue()
        self.held = None
        self.last_heard = 0
        self.seen = set()
        self.shapes = {}
        root.title("350Z nav switch")
        root.configure(bg=BACKGROUND)
        root.resizable(False, False)
        self.canvas = c = tk.Canvas(root, width=940, height=360, bg=BACKGROUND, highlightthickness=0)
        c.pack()
        for code, (label, x, y, w, h) in BUTTONS.items():
            self.shapes[code] = c.create_rectangle(x, y, x + w, y + h, fill=KEY, outline=EDGE, width=2)
            c.create_text(x + w / 2, y + h / 2, text=label, fill=TEXT, font=("Segoe UI", 12, "bold"))
        box = (STICK_X - STICK_R, STICK_Y - STICK_R, STICK_X + STICK_R, STICK_Y + STICK_R)
        for code, (label, angle) in JOYSTICK.items():
            # Tk measures angles anticlockwise from the right.
            self.shapes[code] = c.create_arc(*box, start=90 - angle - 22.5, extent=45,
                                             fill=KEY, outline=EDGE, width=2)
            a = math.radians(angle)
            c.create_text(STICK_X + 78 * math.sin(a), STICK_Y - 78 * math.cos(a), text="\u2191",
                          angle=-angle % 360, fill=TEXT, font=("Segoe UI", 20))
        self.shapes[PRESS] = c.create_oval(STICK_X - 45, STICK_Y - 45, STICK_X + 45, STICK_Y + 45,
                                           fill=KEY, outline=EDGE, width=2)
        c.create_text(STICK_X, STICK_Y, text="PRESS", fill=TEXT, font=("Segoe UI", 11, "bold"))
        self.now = tk.Label(root, text="\u2014", bg=BACKGROUND, fg=GREEN, font=("Segoe UI", 20, "bold"))
        self.now.pack()
        self.status = tk.Label(root, text="Starting...", bg=BACKGROUND, fg="#a5a8b0", font=("Segoe UI", 11))
        self.status.pack()
        self.heard = False
        self.signal = tk.Label(root, text="", bg=BACKGROUND, fg=GREY, font=("Segoe UI", 11))
        self.signal.pack()
        self.key = tk.Label(root, text="Key received by this PC: none yet", bg=BACKGROUND, fg=GREY,
                            font=("Segoe UI", 11))
        self.key.pack(pady=(0, 12))
        root.bind("<KeyPress>", self.on_key)

    def on_key(self, event):
        name = KEY_NAMES.get(event.keycode) if sys.platform == "win32" else None
        self.key.config(text="Key received by this PC: " + (name or event.keysym), fg=GREEN)

    def set_signal(self, message):
        self.heard = self.heard or message
        if self.heard:
            self.signal.config(text="Switch signal: heard", fg=GREEN)
        else:
            self.signal.config(text="Switch signal: nothing heard yet. Press a button; if this stays, check "
                                    "battery, red on 1, green on 2", fg=AMBER)

    def name(self, code):
        if code in BUTTONS:
            return BUTTONS[code][0]
        if code in JOYSTICK:
            return "Joystick " + JOYSTICK[code][0].lower()
        return "Joystick press" if code == PRESS else f"Unknown button {code:02X}"

    def set_held(self, code):
        if code == self.held:
            return
        if self.held in self.shapes:
            self.canvas.itemconfig(self.shapes[self.held], fill=KEY, outline=SEEN)
        self.held = code
        if code is None:
            self.now.config(text="\u2014")
            return
        self.now.config(text=self.name(code))
        if code in self.shapes:
            self.canvas.itemconfig(self.shapes[code], fill=GREEN, outline=GREEN)
            self.seen.add(code)
            self.status.config(text=f"{len(self.seen)} of {len(self.shapes)} working")

    def handle(self, message, now):
        data = message[4:-1]              # skip the header and counter, drop the checksum
        if len(data) == 2 and data[0] == HELD:
            self.last_heard = now
            self.set_held(data[1])
        elif len(data) == 1 and data[0] == RELEASED:
            self.set_held(None)
        elif data == b"\x24\x04\x01":
            self.set_held(None)
            self.status.config(text="Waking the switch...")
        elif message[1] == 0x28 and data == b"\x25":
            self.status.config(text="Wake-up message sent. Press a button.")

    def tick(self):
        now = time.monotonic()
        while not self.events.empty():
            kind, value = self.events.get()
            if kind == "status":
                self.set_held(None)
                self.status.config(text=value)
            elif kind == "signal":
                self.set_signal(value)
            else:
                self.handle(value, now)
        if self.held is not None and now - self.last_heard > HOLD_TIMEOUT:
            self.set_held(None)
        self.root.after(20, self.tick)


def main():
    root = tk.Tk()
    panel = Panel(root)
    threading.Thread(target=read_pico, args=(panel.events,), daemon=True).start()
    panel.tick()
    root.mainloop()


if __name__ == "__main__":
    main()
