# Research

You don't need anything here to build the adapter. It shows how the [protocol](../docs/protocol.md) was found.

- `captures.jsonl`: recordings made with `tools/capture.py`, one per line. The early button recordings contain only hellos, because the switch had not been woken yet. The last two contain every button.
- `reply_test.py`: found the in-frame reply the switch accepts.
- `talk_test.py`, `scan_test.py`, `wake_test.py`: found the message that wakes the buttons.

The scripts use the same resistor wiring as the finished adapter. They need `navswitch.py` on the board, and the last two also need `talk_test.py`:

```
python -m mpremote cp firmware/navswitch.py research/talk_test.py :
python -m mpremote run research/wake_test.py
```
