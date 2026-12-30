# Finds which message makes a freshly powered switch stop saying hello.
# Needs talk_test.py on the board. Start it, then reconnect the switch's 12V.

import time
import talk_test

# Most likely first; the rest were sent just before the switch first went quiet.
CANDIDATES = (0x24, 0x20, 0x19, 0x1A, 0x1B, 0x1C, 0x1D, 0x1E, 0x1F, 0x21, 0x22, 0x23, 0x25)


def quiet(bus, ms):
    before = bus.ch.edges()
    bus.listen(ms)
    return bus.ch.edges() == before


def run():
    bus = talk_test.Bus()
    try:
        print("P,waiting for the switch to say hello")
        start = bus.ch.edges()
        limit = time.ticks_add(time.ticks_ms(), 330000)
        # A few stray edges are normal at power-up; a real hello has over 100.
        while bus.ch.edges() - start < 600:
            bus.listen(100)
            if time.ticks_diff(limit, time.ticks_ms()) < 0:
                print("P,gave up: no hello heard")
                return
        # The start-up self-test comes first; the real hello follows seconds later.
        while quiet(bus, 1000) or quiet(bus, 1000) or quiet(bus, 1000):
            pass
        print("P,hello heard")
        n = 0
        for value in CANDIDATES:
            for _ in range(3):                    # once with each sequence number
                bus.after_message()
                print("P,trying %02X" % value)
                bus.send((0x34, 0x28, 0x00, n % 3 + 1, value))
                n += 1
                if quiet(bus, 1600):
                    print("P,WOKE with %02X" % value)
                    bus.listen(3000)
                    return
        print("P,none of them worked")
    finally:
        bus.close()
        print("P,end")


if __name__ == "__main__":
    run()
