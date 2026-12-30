# Starts the nav switch keyboard, and restarts the board if anything goes wrong.
import machine
import sys
import time

try:
    import nav_keys
    nav_keys.run()
except Exception as e:
    sys.print_exception(e)
    time.sleep(3)
    machine.reset()
