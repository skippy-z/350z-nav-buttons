# Changing what each button sends

The board decides which key each button sends, so there is nothing to set up on the computer. You need `mpremote`, installed in [Load the firmware](../README.md#load-the-firmware).

## 1. Edit the list

Open [firmware/nav_keys.py](../firmware/nav_keys.py) in any text editor and find `KEYS`. Each line is one button:

```python
    0x3B: (F13,),             # MAP
```

`0x3B` is the button, so leave it alone. The part in brackets is what it sends, so change that:

| To send | Write |
|---|---|
| One key | `(K.SPACE,)` |
| A letter | `(K.M,)` |
| A shortcut, such as Ctrl+C | `(K.LEFT_CTRL, K.C)` |
| Nothing | `()` |

For example, to make MAP send M:

```python
    0x3B: (K.M,),             # MAP
```

Keep the comma inside the brackets when there is only one key, and the comma at the end of the line. One button can send up to six keys at once, plus any modifiers.

## 2. Copy it to the board

Close the button tester and Thonny, plug the board in, then run this in the repository's folder:

```
python -m mpremote cp firmware/nav_keys.py :
python -m mpremote reset
```

## 3. Check it

Run `python tools/panel.py` and press the button. The bottom line shows the key that arrived. If the board stops responding, there is probably a typing mistake in the list. To see the error, run:

```
python -m mpremote exec "import nav_keys"
```

Fix the file and copy it again. If that command shows no error, the list is fine.

## Key names

| Keys | Names |
|---|---|
| Letters | `K.A` to `K.Z` |
| Number row | `K.N1` to `K.N9`, `K.N0` |
| Arrows | `K.UP` `K.DOWN` `K.LEFT` `K.RIGHT` |
| Common | `K.ENTER` `K.ESCAPE` `K.BACKSPACE` `K.TAB` `K.SPACE` `K.DELETE` `K.INSERT` |
| Moving around | `K.HOME` `K.END` `K.PAGEUP` `K.PAGEDOWN` |
| F1 to F12 | `K.F1` to `K.F12` |
| F13 to F24 | `F13` to `F24`, **without** the `K.` |
| Symbols | `K.MINUS` `K.EQUAL` `K.COMMA` `K.DOT` `K.SLASH` `K.SEMICOLON` `K.QUOTE` |
| Modifiers | `K.LEFT_CTRL` `K.LEFT_SHIFT` `K.LEFT_ALT` `K.LEFT_UI` (Windows key), and the same with `RIGHT_` |
| Number pad | `K.KP_0` to `K.KP_9`, `K.KP_PLUS` `K.KP_MINUS` `K.KP_ENTER` |

- Letters are key positions, as on a real keyboard, so the computer's keyboard layout decides which character appears.
- Volume and play/pause keys are not supported, because they are not part of the standard keyboard keys this firmware sends. Many programs let you assign F13 to F24 to those jobs instead.
- F13 to F24 are the defaults because ordinary keyboards don't have them, so they rarely clash with anything.
