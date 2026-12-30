# Looks for the display message that wakes the buttons, by changing one byte at
# a time in the switch's own hello: <n> 24 04 01.
# Needs talk_test.py on the board. Run with: python -m mpremote run research/scan_test.py

import time
import talk_test


def candidates():
    # The first byte counts 1, 2, 3, 1... so the switch doesn't see duplicates.
    n = 0
    for name, make in (("n 24 04 xx", lambda v: (0x24, 0x04, v)),
                       ("n 24 xx 01", lambda v: (0x24, v, 0x01)),
                       ("n xx 04 01", lambda v: (v, 0x04, 0x01)),
                       ("n 24 xx", lambda v: (0x24, v)),
                       ("n xx", lambda v: (v,)),
                       ("n 24 04 01 xx", lambda v: (0x24, 0x04, 0x01, v))):
        print("P," + name)
        for value in range(256):
            yield (n % 3 + 1,) + make(value)
            n += 1


def run():
    bus = talk_test.Bus()
    todo = candidates()
    started = time.ticks_ms()
    try:
        bus.listen(600)
        done = False
        while not done:
            before = bus.ch.edges()
            bus.after_message()
            if bus.ch.edges() == before:
                print("P,the switch stopped saying hello: watching it")
                bus.listen(4000)
                return
            heard = time.ticks_ms()
            while time.ticks_diff(time.ticks_ms(), heard) < 400:
                payload = next(todo, None)
                if payload is None or time.ticks_diff(time.ticks_ms(), started) > 62000:
                    done = True
                    break
                bus.send((0x34, 0x28, 0x00) + payload)
        print("P,finished: listening")
        bus.listen(2500)
    finally:
        bus.close()
        print("P,end")


if __name__ == "__main__":
    run()
