# Talks to the 350Z nav switch as if the board were the car's display.
# Run from RAM with:  python -m mpremote run research/talk_test.py
# Uses the same wiring and 4.7k resistors as the finished adapter.

import array
import machine
import rp2
import time
import uctypes
import navswitch as rec


# Plays (pins, directions, delay) steps, 16 bits each, two per word.
@rp2.asm_pio(out_init=(rp2.PIO.IN_LOW, rp2.PIO.OUT_HIGH), autopull=True, pull_thresh=32,
             out_shiftdir=rp2.PIO.SHIFT_LEFT, fifo_join=rp2.PIO.JOIN_TX)
def player():
    out(pins, 2)
    out(pindirs, 2)
    out(x, 12)
    label("hold")
    jmp(x_dec, "hold")


def with_crc(data):
    crc = 0xFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1D if crc & 0x80 else crc << 1) & 0xFF
    return bytes(data) + bytes([crc ^ 0xFF])


def step(pins, dirs, cycles):
    return pins << 14 | dirs << 12 | (cycles - 4)


def encode(data):
    """Whole J1850 PWM message as words for player(); 4 cycles per microsecond."""
    steps = [step(0b10, 0b11, 8), step(0b01, 0b11, 124), step(0b10, 0b11, 62)]
    for byte in data:
        for i in range(7, -1, -1):
            high = 30 if byte >> i & 1 else 60
            steps.append(step(0b01, 0b11, high))
            steps.append(step(0b10, 0b11, 92 - high))
    steps[-1] = step(0b10, 0b10, 32)         # let go of red so the switch can answer
    if len(steps) % 2:
        steps.append(step(0b10, 0b10, 8))
    return array.array("I", [steps[i] << 16 | steps[i + 1] for i in range(0, len(steps), 2)])


class Bus:
    def __init__(self):
        size = rec.RING_BYTES
        self.memory = bytearray(2 * size)
        ring = (uctypes.addressof(self.memory) + size - 1) & ~(size - 1)
        self.ch = rec.Channel(0, 1, ring)
        red = machine.Pin(1)
        self.reply = rp2.StateMachine(4, rec.replier, freq=rec.REPLY_FREQ, in_base=red,
                                      jmp_pin=red, set_base=red)
        self.reply.put(rec.REPLY_TIMER)
        self.reply.put(rec.REPLY << 24)
        self.reply.active(1)
        self.play = rp2.StateMachine(5, player, freq=rec.REPLY_FREQ, out_base=red)
        self.play.active(1)

    def listen(self, ms):
        end = time.ticks_add(time.ticks_ms(), ms)
        while time.ticks_diff(end, time.ticks_ms()) > 0:
            self.ch.service()

    def after_message(self):
        """Wait until the switch has just spoken, leaving about 480 ms clear."""
        start, limit = self.ch.edges(), time.ticks_add(time.ticks_ms(), 1500)
        while self.ch.edges() == start and time.ticks_diff(limit, time.ticks_ms()) > 0:
            self.ch.service()
        self.listen(12)

    def send(self, data):
        words = encode(with_crc(data))
        self.reply.active(0)                 # don't answer our own message
        self.play.put(words)
        self.listen(8)
        self.reply.active(1)
        self.listen(4)

    def close(self):
        self.reply.active(0)
        self.play.active(0)
        machine.Pin(1, machine.Pin.IN)
        machine.Pin(2, machine.Pin.IN)
        self.ch.close()


def run():
    bus = Bus()
    try:
        bus.listen(1000)
        print("P,A which header does the switch answer")
        for batch in ((0x34, 0x24, 0x14, 0x44, 0x54, 0x64, 0x74, 0x04),
                      (0x30, 0x20, 0x35, 0x25, 0x36, 0x26, 0x3C, 0x2C)):
            bus.after_message()
            for header in batch:
                bus.send((header, 0x28, 0x00, 0x01, 0x24, 0x04, 0x01))
        bus.listen(2500)

        print("P,B its own message sent back, straight after each one")
        for n in range(9):
            bus.after_message()
            bus.send((0x34, 0x28, 0x00, 1 + n % 3, 0x24, 0x04, 0x01))
        bus.listen(2500)

        print("P,C short messages")
        for payload in ((0x01,), (0x02,), (0x03,), (0x01, 0x24), (0x01, 0x00),
                        (0x01, 0x24, 0x04, 0x00), (0x24, 0x04, 0x01), (0x01, 0x28, 0x04, 0x01)):
            bus.after_message()
            bus.send((0x34, 0x28, 0x00) + payload)
        bus.listen(2500)
    finally:
        bus.close()
        print("P,end")


if __name__ == "__main__":
    run()
