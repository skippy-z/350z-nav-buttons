# 350Z nav switch bus driver and recorder (MicroPython, RP2040-Zero).
#
# The switch speaks SAE J1850 PWM and expects each message to be answered with
# a one-byte in-frame reply. After power-up it asks <n> 24 04 01 twice a second
# and ignores its buttons until it is sent <n> 25. This does both, and reports
# everything it hears. Held buttons send <n> 34 <code>, and release sends <n> 37.
#
# The replies go out THROUGH the 4.7k resistors. Never wire red or green
# straight to the board.
# GP1 and GP2 are the pins marked 1 and 2 on the RP2040-Zero.
#   GP1 - 4.7k - red   (BUS+), 8.2k from GP1 to ground. Driven only while replying.
#   GP2 - 4.7k - green (BUS-), 8.2k from GP2 to ground. Held high, low during pulses.
#
# Lines sent over USB (widths are in tenths of a microsecond):
#   F,<gpio>,<ms>,<idle before>,<level of first pulse>,<width>,<width>,...
#   S,<ms>,<GP1 level>,<GP2 level>,<GP1 edges>,<GP2 edges>     once a second
#   O,<gpio>,<edges lost>                                      recorder overrun

import array
import machine
import rp2
import time
import uctypes

PINS = (1, 2)
SM_FREQ = 8_000_000       # 8 cycles per microsecond
GAP = 10_000              # 1 ms without an edge ends a frame (tenths of us)
QUIET_MS = 5              # flush a frame when the bus has gone quiet this long
MAX_PULSES = 1000         # split anything longer than this

RING_BITS = 15            # 32 KB ring per pin = 8192 edges
RING_BYTES = 1 << RING_BITS
RING_WORDS = RING_BYTES // 4
DMA_COUNT = 0x0FFFFFFF    # largest count valid on both RP2040 and RP2350
PIO0_RXF0 = 0x50200020
DREQ_PIO0_RX0 = 4

REPLY = 0x00              # the only value the switch accepts
REPLY_FREQ = 4_000_000    # 4 cycles per microsecond
REPLY_TIMER = 93          # reply starts about 49 us after the last bit began


# Times each high and low phase of one pin. Pushes (loops << 1) | level.
@rp2.asm_pio(in_shiftdir=rp2.PIO.SHIFT_LEFT, fifo_join=rp2.PIO.JOIN_RX)
def pulse_timer():
    set(y, 1)
    mov(x, invert(null))
    wrap_target()
    label("low")
    jmp(pin, "rise")
    jmp(x_dec, "low")
    label("rise")
    mov(isr, invert(x))
    in_(null, 1)
    push(noblock)
    mov(x, invert(null))
    label("high")
    jmp(x_dec, "still_high")
    label("still_high")
    jmp(pin, "high")
    mov(isr, invert(x))
    in_(y, 1)
    push(noblock)
    mov(x, invert(null))
    wrap()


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


# Waits for the end of each message, then sends the reply byte.
@rp2.asm_pio(set_init=(rp2.PIO.IN_LOW, rp2.PIO.OUT_HIGH),
             out_shiftdir=rp2.PIO.SHIFT_LEFT, pull_thresh=8)
def replier():
    pull(block)
    mov(isr, osr)              # timer length
    pull(block)
    mov(y, osr)                # reply byte, kept until a new one is queued
    wrap_target()
    wait(0, pin, 0)
    wait(1, pin, 0)
    label("edge")              # restart the timer on every rising edge
    mov(x, isr)
    label("high")
    jmp(x_dec, "still")
    label("still")
    jmp(pin, "high")
    label("low")
    jmp(pin, "edge")
    jmp(x_dec, "low")
    mov(x, y)                  # quiet for long enough: message has ended
    pull(noblock)
    mov(y, osr)
    label("bit")
    set(pindirs, 0b11)
    set(pins, 0b01)[27]
    out(x, 1)
    jmp(not_x, "zero")
    set(pins, 0b10)[30]        # 1 = short pulse
    jmp("next")[28]
    label("zero")
    nop()[29]
    set(pins, 0b10)[29]        # 0 = long pulse
    label("next")
    jmp(not_osre, "bit")
    set(pindirs, 0b10)         # let go of red
    wrap()


def decode(word):
    """Recorder word -> (level, width in tenths of a microsecond)."""
    level = word & 1
    cycles = 2 * (word >> 1) + (4 if level else 5)
    return level, cycles * 10 // 8


def message(first, widths):
    """Bytes of the last copy in a frame, without its checksum, or None."""
    bits = None
    for i in range(0 if first else 1, len(widths), 2):
        if widths[i] > 220:
            bits = []
        elif bits is not None:
            bits.append(1 if widths[i] < 115 else 0)
    for size in (len(bits), len(bits) - 8) if bits else ():
        if size >= 32 and size % 8 == 0:
            data = bytearray(size // 8)
            for i in range(size):
                data[i >> 3] = data[i >> 3] << 1 | bits[i]
            if with_crc(data[:-1]) == data:
                return bytes(data[:-1])
    return None


class Framer:
    """Groups pulses into frames separated by idle time."""

    def __init__(self, gpio, emit):
        self.gpio = gpio
        self.emit = emit
        self.on_frame = None
        self.idle = 0
        self.first = 0
        self.widths = []

    def add(self, level, width, now):
        if width >= GAP:
            self.flush(now)
            self.idle = width
            return
        if not self.widths:
            self.first = level
        self.widths.append(width)
        if len(self.widths) >= MAX_PULSES:
            self.flush(now)

    def flush(self, now):
        if self.widths:
            if self.emit:
                self.emit("F,%d,%d,%d,%d,%s" % (
                    self.gpio, now, self.idle, self.first,
                    ",".join([str(w) for w in self.widths])))
            if self.on_frame:
                self.on_frame(self.first, self.widths)
            self.widths = []
        self.idle = 0


class Channel:
    def __init__(self, index, gpio, ring, emit=print):
        self.pin = machine.Pin(gpio, machine.Pin.IN)
        self.gpio = gpio
        self.ring = ring
        self.read = 0
        self.last = time.ticks_ms()
        self.framer = Framer(gpio, emit)
        self.sm = rp2.StateMachine(index, pulse_timer, freq=SM_FREQ, jmp_pin=self.pin)
        self.dma = rp2.DMA()
        ctrl = self.dma.pack_ctrl(
            size=2, inc_read=False, inc_write=True,
            ring_size=RING_BITS, ring_sel=True,
            treq_sel=DREQ_PIO0_RX0 + index, irq_quiet=True)
        self.dma.config(read=PIO0_RXF0 + 4 * index, write=ring,
                        count=DMA_COUNT, ctrl=ctrl, trigger=True)
        self.sm.active(1)

    def edges(self):
        return DMA_COUNT - self.dma.count

    def service(self):
        now = time.ticks_ms()
        written = self.edges()
        waiting = written - self.read
        if waiting > RING_WORDS - 64:
            keep = RING_WORDS // 2
            self.framer.flush(now)
            if self.framer.emit:
                self.framer.emit("O,%d,%d" % (self.gpio, waiting - keep))
            self.read = written - keep
        if self.read == written:
            if time.ticks_diff(now, self.last) > QUIET_MS:
                self.framer.flush(now)
            return
        while self.read != written:
            word = machine.mem32[self.ring + 4 * (self.read % RING_WORDS)] & 0xFFFFFFFF
            self.read += 1
            if self.read > 1:            # the first word is just start-up time
                level, width = decode(word)
                self.framer.add(level, width, now)
        self.last = now

    def close(self):
        self.sm.active(0)
        self.dma.close()


class Waker:
    """Answers the switch's hello so that it starts reporting buttons."""

    def __init__(self, reply, play, on_message):
        self.on_message = on_message
        self.reply = reply
        self.play = play
        self.wanted = False
        self.count = 0

    def on_frame(self, first, widths):
        data = message(first, widths)
        if data and self.on_message:
            self.on_message(data)
        if data and data[1:3] == b"\x00\x28" and data[4:] == b"\x24\x04\x01":
            self.wanted = True

    def service(self, channels):
        if not self.wanted:
            return
        self.wanted = False
        self.count = self.count % 3 + 1
        words = encode(with_crc((0x34, 0x28, 0x00, self.count, 0x25)))
        self.reply.active(0)             # don't answer our own message
        self.play.put(words)
        end = time.ticks_add(time.ticks_ms(), 8)
        while time.ticks_diff(end, time.ticks_ms()) > 0:
            for ch in channels:
                ch.service()
        self.reply.active(1)


def main(on_message=None, tick=None, report=True):
    """on_message gets each decoded message; report=False sends nothing over USB."""
    pins = PINS if report else PINS[:1]
    memory = bytearray(3 * RING_BYTES)   # room for two aligned rings
    base = (uctypes.addressof(memory) + RING_BYTES - 1) & ~(RING_BYTES - 1)
    channels = []
    tx = play = None
    try:
        for i, gpio in enumerate(pins):
            channels.append(Channel(i, gpio, base + i * RING_BYTES, print if report else None))
        tx = rp2.StateMachine(4, replier, freq=REPLY_FREQ, in_base=machine.Pin(1),
                              jmp_pin=machine.Pin(1), set_base=machine.Pin(1))
        tx.put(REPLY_TIMER)
        tx.put(REPLY << 24)
        tx.active(1)
        play = rp2.StateMachine(5, player, freq=REPLY_FREQ, out_base=machine.Pin(1))
        play.active(1)
        waker = Waker(tx, play, on_message)
        channels[0].framer.on_frame = waker.on_frame
        print("# 350Z nav switch recorder ready")
        status = time.ticks_ms()
        while True:
            for ch in channels:
                ch.service()
            waker.service(channels)
            if tick:
                tick()
            if not report:
                continue
            now = time.ticks_ms()
            if time.ticks_diff(now, status) >= 1000:
                status = now
                a, b = channels
                print("S,%d,%d,%d,%d,%d" % (
                    now, a.pin.value(), b.pin.value(), a.edges(), b.edges()))
    finally:
        if tx:
            tx.active(0)
        if play:
            play.active(0)
        for gpio in PINS:
            machine.Pin(gpio, machine.Pin.IN)
        for ch in channels:
            ch.close()


if __name__ == "__main__":
    main()
