# How the switch talks

Worked out from the recordings in [research/captures.jsonl](../research/captures.jsonl). All bytes are hexadecimal.

## Signal

SAE J1850 PWM on two wires at about 5 V. Red is BUS+ and idles low. Green is BUS− and idles high.

| Part | Red wire high for | Whole bit |
|---|---|---|
| Start of message | about 31 µs | about 46 µs |
| 1 | about 8 µs | about 23 µs |
| 0 | about 15 µs | about 23 µs |

Bits are sent most significant first. The last byte is the J1850 checksum: CRC-8, polynomial 1D, start value FF, result inverted.

## Messages

Every message starts with three header bytes. `n` counts 01, 02, 03 and repeats.

| Direction | Message (without checksum) | Meaning |
|---|---|---|
| Switch → display | `34 00 28 n 24 04 01` | Hello, about twice a second until answered |
| Display → switch | `34 28 00 n 25` | Wakes the buttons |
| Switch → display | `34 00 28 n 34 <code>` | Button held, repeated about every 100 ms |
| Switch → display | `34 00 28 n 37` | Released |

Two things are needed before the buttons work:

1. **Acknowledge every message.** A one-byte in-frame reply of `00` must follow each message. The firmware starts it about 49 µs after the last bit began. Without it, the switch repeats the message, also with the header `24 00 28`.
2. **Answer the hello** with the wake-up message above.

## Button codes

| Code | Button | Code | Button |
|---|---|---|---|
| 47 | Joystick up | 3B | MAP |
| 40 | Up-right | 23 | DEST |
| 41 | Right | 48 | ROUTE |
| 42 | Down-right | 25 | Zoom in |
| 43 | Down | 22 | Zoom out |
| 44 | Down-left | 3C | INFO |
| 45 | Left | 49 | SETTING |
| 46 | Up-left | 26 | VOICE |
| 66 | Joystick press | 3A | Day/night |
| 63 | BACK | 21 | CANCEL |
