"""Runs the firmware's decoder against real recordings, on a PC. No hardware needed.

  python -m unittest discover tests
"""
import json
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "firmware"), str(ROOT / "tools")]

# Stand-ins for the MicroPython-only modules.
for name in ("machine", "uctypes", "usb", "usb.device"):
    sys.modules[name] = MagicMock()
rp2 = MagicMock()
rp2.asm_pio = lambda **options: lambda program: program
sys.modules["rp2"] = rp2
keyboard = types.ModuleType("usb.device.keyboard")
keyboard.KeyboardInterface = object
keyboard.KeyCode = types.SimpleNamespace(ENTER=0x28, BACKSPACE=0x2A, RIGHT=0x4F, LEFT=0x50, DOWN=0x51, UP=0x52)
sys.modules["usb.device.keyboard"] = keyboard

import capture  # noqa: E402
import nav_keys  # noqa: E402
import navswitch  # noqa: E402

nav_keys.time = MagicMock(ticks_ms=lambda: 0, ticks_diff=lambda a, b: a - b)


def recorded_frames():
    with open(ROOT / "research" / "captures.jsonl", encoding="utf-8") as f:
        for line in f:
            for event in json.loads(line)["events"]:
                if event["type"] == "frame" and event["gpio"] == 1:
                    yield event


def firmware_message(frame):
    return navswitch.message(frame["first"], [round(w * 10) for w in frame["widths_us"]])


class DecodeTest(unittest.TestCase):
    def test_firmware_agrees_with_pc_tool(self):
        decoded = 0
        for frame in recorded_frames():
            data = firmware_message(frame)
            if data:
                decoded += 1
                full = navswitch.with_crc(data).hex(" ").upper()
                self.assertIn(full, capture.messages(frame))
        self.assertGreater(decoded, 1000)

    def test_every_button_was_recorded_and_is_mapped(self):
        codes = set()
        for frame in recorded_frames():
            data = firmware_message(frame)
            if data and len(data) == 6 and data[4] == 0x34:
                codes.add(data[5])
        self.assertEqual(codes, set(nav_keys.KEYS))

    def test_hello_is_answered(self):
        waker = navswitch.Waker(MagicMock(), MagicMock(), None)
        for frame in recorded_frames():
            waker.on_frame(frame["first"], [round(w * 10) for w in frame["widths_us"]])
            if waker.wanted:
                return
        self.fail("no hello recognised")

    def test_encoded_message_decodes(self):
        data = bytes((0x34, 0x28, 0x00, 0x01, 0x25))
        widths, last = [], None
        for word in navswitch.encode(navswitch.with_crc(data)):
            for half in (word >> 16, word & 0xFFFF):
                red = half >> 14 & 1
                width = ((half & 0xFFF) + 4) * 10 // 4
                if red == last:              # padding just makes the last low longer
                    widths[-1] += width
                else:
                    widths.append(width)
                last = red
        self.assertEqual(navswitch.message(0, widths), data)

    def test_press_and_release(self):
        usb = MagicMock()
        keys = nav_keys.NavKeys(usb)
        keys.on_message(bytes.fromhex("34002801343B"))
        usb.send_keys.assert_called_with((nav_keys.F13,), 0)
        keys.on_message(bytes.fromhex("3400280237"))
        usb.send_keys.assert_called_with((), 0)


if __name__ == "__main__":
    unittest.main()
