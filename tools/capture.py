"""Record what the 350Z nav switch sends, one button at a time.

  python capture.py                              guided, asks for each button name
  python capture.py --label MAP --seconds 6      one recording, no questions

Every recording is appended to captures.jsonl next to this script.
"""
import argparse
import json
import sys
import threading
import time
from collections import Counter
from pathlib import Path

OUT = Path(__file__).with_name("captures.jsonl")
BOARD_VID = 0x2E8A


def parse(line):
    """One line from the board -> dict, or None if it is damaged or a comment."""
    p = line.strip().split(",")
    try:
        if p[0] == "F" and len(p) >= 6:
            return {"type": "frame", "gpio": int(p[1]), "ms": int(p[2]),
                    "idle_us": int(p[3]) / 10, "first": int(p[4]),
                    "widths_us": [int(w) / 10 for w in p[5:]]}
        if p[0] == "S" and len(p) == 6:
            return {"type": "status", "ms": int(p[1]), "levels": [int(p[2]), int(p[3])],
                    "edges": [int(p[4]), int(p[5])]}
        if p[0] == "O" and len(p) == 3:
            return {"type": "overrun", "gpio": int(p[1]), "lost": int(p[2])}
    except ValueError:
        pass
    return None


def crc_ok(data):
    """SAE J1850 checksum: CRC-8, polynomial 0x1D, start 0xFF, inverted."""
    crc = 0xFF
    for byte in data[:-1]:
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1D if crc & 0x80 else crc << 1) & 0xFF
    return len(data) > 3 and crc ^ 0xFF == data[-1]


def messages(frame):
    """Decode J1850 PWM: ~31us start pulse, then ~8us high = 1, ~15us high = 0."""
    w = frame["widths_us"]
    highs = w[0::2] if frame["first"] else w[1::2]
    copies, bits = [], None
    for high in highs:
        if high > 22:
            bits = ""
            copies.append(bits)
        elif bits is not None:
            copies[-1] += "1" if high < 11.5 else "0"
    found = []
    for bits in copies:
        # The message ends at a valid checksum; a one-byte reply may follow it.
        for size in (len(bits), len(bits) - 8):
            if size >= 32 and size % 8 == 0:
                data = int(bits[:size], 2).to_bytes(size // 8, "big")
                if crc_ok(data):
                    found.append(data.hex(" ").upper())
                    break
    return found


def count_messages(events):
    """How often each valid message was sent (back-to-back copies count once)."""
    seen = Counter()
    for e in events:
        if e["type"] == "frame" and e["gpio"] == 1:
            seen.update(set(messages(e)))
    return seen


def load_baseline():
    """Every message seen in the 'idle' recordings so far."""
    known = set()
    if OUT.exists():
        for line in OUT.read_text(encoding="utf-8").splitlines():
            rec = json.loads(line)
            if rec["label"].lower() == "idle":
                known |= set(count_messages(rec["events"]))
    return known


def verdict(label, events, baseline):
    """(succeeded, text to show)"""
    seen = count_messages(events)
    if label.lower() == "idle":
        if seen:
            return True, f"OK: the switch is talking ({len(seen)} different messages at rest)."
        return False, "PROBLEM: nothing heard from the switch. Check its power, ground and the red wire."
    if not seen:
        return False, "FAILED: nothing heard from the switch at all. Check its power and the red wire."
    if not baseline:
        return False, "CAN'T TELL: there is no 'idle' recording to compare with. Record one first."
    new = {m: n for m, n in seen.items() if m not in baseline}
    if not new:
        return False, f"FAILED: {label} did nothing. Only the usual at-rest messages were seen."
    lines = [f"SUCCESS: {label} sent something new:"]
    lines += [f"    {m}   (x{n})" for m, n in sorted(new.items(), key=lambda i: -i[1])]
    return True, "\n".join(lines)


def find_port():
    from serial.tools import list_ports
    ports = [p.device for p in list_ports.comports() if p.vid == BOARD_VID]
    if len(ports) != 1:
        sys.exit("No board found: check the cable carries data, not just power." if not ports
                 else f"Several boards found, choose one with --port: {ports}")
    return ports[0]


class Reader(threading.Thread):
    """Reads all the time, so old data never piles up while waiting for typing."""

    def __init__(self, ser):
        super().__init__(daemon=True)
        self.ser = ser
        self.keep = None
        self.error = None

    def run(self):
        try:
            while True:
                event = parse(self.ser.readline().decode("ascii", "replace"))
                keep = self.keep
                if event and keep is not None:
                    keep.append(event)
        except Exception as e:              # board unplugged, port closed
            self.error = e


def record(reader, label, seconds):
    baseline = load_baseline()
    reader.keep = events = []
    time.sleep(seconds)
    reader.keep = None
    if reader.error:
        sys.exit(f"Lost the connection to the board: {reader.error}")
    if not any(e["type"] == "status" for e in events):
        sys.exit("The board is connected but silent. Unplug it, plug it back in and try again.")
    events = list(events)
    with OUT.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"label": label, "seconds": seconds, "events": events}) + "\n")
    ok, text = verdict(label, events, baseline)
    print("  " + text, flush=True)
    lost = sum(e["lost"] for e in events if e["type"] == "overrun")
    if lost:
        print(f"  Note: {lost} pulses were missed, so it's worth repeating this one.", flush=True)
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", help="serial port, e.g. COM5 (default: find the board)")
    ap.add_argument("--label", help="record once under this name, then exit")
    ap.add_argument("--seconds", type=float, default=6)
    args = ap.parse_args()

    import serial
    port = args.port or find_port()
    try:
        connection = serial.Serial(port, 115200, timeout=0.5)
    except serial.SerialException as e:
        sys.exit(f"Can't open {port}. Is another capture.py window or Thonny still using it?\n({e})")
    with connection as ser:
        reader = Reader(ser)
        reader.start()
        time.sleep(1.5)                  # let anything old drain away
        if args.label:
            sys.exit(0 if record(reader, args.label, args.seconds) else 1)
        results = []
        print("First, don't touch the switch...")
        record(reader, "idle", args.seconds)
        while True:
            label = input("\nButton name (Enter alone to finish): ").strip()
            if not label:
                break
            print(f"Press and release {label} slowly, about once a second, for {args.seconds:.0f}s...")
            results.append((label, record(reader, label, args.seconds)))
    print("\nResults:")
    for label, ok in results:
        print(f"  {'SUCCESS' if ok else 'FAILED ':7}  {label}")
    print(f"Saved to {OUT}")


if __name__ == "__main__":
    main()
