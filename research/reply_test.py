# Reply test for the 350Z nav switch (SAE J1850 PWM).
# Run from RAM with:  python -m mpremote run research/reply_test.py
#
# Sends a one-byte in-frame reply after each message, THROUGH the 4.7k resistors.
# Never run this with red or green wired straight to the board.
#   GP1 (red, BUS+):   released at rest, driven only while replying
#   GP2 (green, BUS-): held high at rest, low during each pulse

import machine
import rp2
import time
import uctypes
import navswitch as recorder

FREQ = 4_000_000          # 4 cycles per microsecond
TIMER = 93                # reply starts about 48 us after the last bit began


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


def listen(ch, ms):
    end = time.ticks_add(time.ticks_ms(), ms)
    while time.ticks_diff(end, time.ticks_ms()) > 0:
        ch.service()


def run():
    size = recorder.RING_BYTES
    memory = bytearray(2 * size)
    ring = (uctypes.addressof(memory) + size - 1) & ~(size - 1)
    ch = recorder.Channel(0, 1, ring)
    tx = None
    try:
        print("P,1 listening only")
        listen(ch, 3000)

        tx = rp2.StateMachine(4, replier, freq=FREQ, in_base=machine.Pin(1),
                              jmp_pin=machine.Pin(1), set_base=machine.Pin(1))
        print("P,2 green held high")
        listen(ch, 3000)

        tx.put(TIMER)
        tx.put(0x00 << 24)
        tx.active(1)
        print("P,3 replying 00 on red and green")
        listen(ch, 5000)

        print("P,4 trying every reply value")
        for value in range(256):
            while tx.tx_fifo() >= 4:
                ch.service()
                if time.ticks_diff(time.ticks_ms(), ch.last) > 3000:
                    print("P,stopped: the switch went quiet at %d" % value)
                    return
            tx.put(value << 24)
        listen(ch, 1500)

        machine.Pin(2, machine.Pin.IN)     # let go of green
        tx.put(0x00 << 24)
        print("P,5 replying 00 on red only")
        listen(ch, 3000)
    finally:
        if tx:
            tx.active(0)
        machine.Pin(1, machine.Pin.IN)
        machine.Pin(2, machine.Pin.IN)
        ch.close()
        print("P,end")


if __name__ == "__main__":
    run()
