"""Makes the through-hole board, case and lid for the 350Z nav switch adapter.

  python make_case.py

The RP2040-Zero and four resistors sit on a 1 mm board, and every joint is
underneath. The low walls underneath keep different wires apart and are also the
board's feet. mm. x runs from the USB end to the wire end, y across, z up.
"""
import os
from mesh import Solid, flip, render, write_stl

HERE = os.path.dirname(os.path.abspath(__file__))
IMAGES = os.path.join(HERE, "..", "docs", "images")

ZERO_L, ZERO_W, ZERO_T = 23.5, 18.0, 1.1     # RP2040-Zero, measured from a photo
USB_W, USB_H = 10.2, 3.25
WALL, FLOOR, LID = 1.2, 0.8, 1.0
SPAN = ZERO_W + 0.5                          # the board is 0.2 inside this each side
GAP = 0.3                                    # extra room in the case, each side
IN_Y0, IN_Y1 = -GAP, SPAN + GAP
IN_L, IN_W = 39.0, IN_Y1 - IN_Y0
BOARD_X0, BOARD_X1 = 0.2, 38.2
BOARD_T, FEET = 1.0, 1.6
BOARD_Z = FLOOR + FEET                       # underside of the board
ZERO_Z = BOARD_Z + BOARD_T
TOP = ZERO_Z + ZERO_T + USB_H + 0.25
MID = SPAN / 2
# The Zero has parts underneath (0.85 mm tall, 3.5 mm either side of the middle).
# They hang in an opening that runs its whole length. The shallow step beside it
# clears the solder under the USB socket.
WINDOW = (0.0, 5.0, 24.2, 13.5)
STEP = (0.0, 3.85, 9.0, 14.65)
STEP_D = 0.4

LEAD, WIRE = 1.2, 1.8                        # square hole sizes
COLS = [25.6, 28.2, 30.8, 33.4]              # one resistor each, lying across
LO, HI = 4.1, 14.26                          # resistor legs, 0.4 inch apart
END = 36.2                                   # row of wire holes

# value, net at LO, net at HI
RESISTORS = [("8.2k", "GND", "PIN 1"), ("4.7k", "RED", "PIN 1"),
             ("4.7k", "GREEN", "PIN 2"), ("8.2k", "GND", "PIN 2")]
# net, x, y, what goes in it
WIRE_HOLES = [("GREEN", END, 8.97, "green"), ("RED", END, 11.5, "red")]
# Wires that are joined anyway share one slot: net, y from, y to, what goes in it
SLOTS = [("GND", 0.75, 7.35, ["black", "black/white", "black/yellow", "+ car ground"]),
         ("12V", 13.1, 17.75, ["orange", "yellow", "+ car 12 V"])]
SLOT_W = 2.2
# net, x, y, name. Slots 1.8 mm long, because Zero clones vary a little.
ZERO_PINS = [("PIN 1", 4.4, 16.87, "1"), ("PIN 2", 6.9, 16.87, "2"), ("GND", 4.4, 1.63, "GND")]
# Bare wire or resistor legs along the underside
TRACES = {
    "PIN 1": [[(COLS[1], HI), (4.4, HI), (4.4, 16.87)]],
    "PIN 2": [[(COLS[3], HI), (COLS[2], HI), (COLS[2], 16.87), (6.9, 16.87)]],
    "RED": [[(END, 11.5), (COLS[1], 11.5), (COLS[1], LO)]],
    "GREEN": [[(END, 8.97), (COLS[2], 8.97), (COLS[2], LO)]],
    "GND": [[(END, 6.45), (END, 1.63), (4.4, 1.63)], [(COLS[3], LO), (COLS[3], 1.63)], [(COLS[0], LO), (COLS[0], 1.63)]],
    "12V": [[(END, 14.0), (END, 16.85)]],
}
RIDGES = [(26.5, 2.5, 32.45, 3.2),                                          # ground / red and green legs
          (31.75, 2.5, 32.45, 8.05), (31.75, 7.37, BOARD_X1, 8.05),         # ground / green
          (29.15, 2.5, 29.85, 10.57), (29.15, 9.9, BOARD_X1, 10.57),        # green / red
          (26.5, 2.5, 27.2, 13.08), (26.5, 12.42, BOARD_X1, 13.08),         # red / the rest
          (34.2, 12.42, 34.9, 18.3),                                        # 12 V / Zero 2
          (5.3, 15.2, 6.0, 18.3), (5.3, 15.2, 29.85, 15.9), (29.15, 12.42, 29.85, 15.9),   # Zero 1 / Zero 2
          (0.2, 0.2, 1.4, 4.8), (0.2, 13.7, 1.4, 18.3), (8.0, 0.2, 22.0, 1.0)]             # feet


def board():
    s = Solid()
    s.add(BOARD_X0, 0.2, BOARD_Z, BOARD_X1, SPAN - 0.2, ZERO_Z)
    for x0, y0, x1, y1 in RIDGES:
        s.add(x0, y0, FLOOR, x1, y1, BOARD_Z)
    for x in COLS:
        for y in (LO, HI):
            s.cut(x - LEAD / 2, y - LEAD / 2, BOARD_Z, x + LEAD / 2, y + LEAD / 2, ZERO_Z)
    for _, x, y, _ in WIRE_HOLES:
        s.cut(x - WIRE / 2, y - WIRE / 2, BOARD_Z, x + WIRE / 2, y + WIRE / 2, ZERO_Z)
    for _, y0, y1, _ in SLOTS:
        s.cut(END - SLOT_W / 2, y0, BOARD_Z, END + SLOT_W / 2, y1, ZERO_Z)
    for _, x, y, _ in ZERO_PINS:
        s.cut(x - 0.9, y - 0.6, BOARD_Z, x + 0.9, y + 0.6, ZERO_Z)
    x0, y0, x1, y1 = WINDOW
    s.cut(x0, y0, BOARD_Z, x1, y1, ZERO_Z)
    x0, y0, x1, y1 = STEP
    s.cut(x0, y0, ZERO_Z - STEP_D, x1, y1, ZERO_Z)
    return s


def base():
    s = Solid()
    s.add(-WALL, IN_Y0 - WALL, 0, IN_L + WALL, IN_Y1 + WALL, TOP)
    s.cut(0, IN_Y0, FLOOR, IN_L, IN_Y1, TOP)
    s.cut(-WALL, MID - USB_W / 2, ZERO_Z + ZERO_T - 0.3, 0, MID + USB_W / 2, TOP)
    s.cut(IN_L, 0.6, ZERO_Z, IN_L + WALL, SPAN - 0.6, TOP)          # wires drop in here
    for y0, y1 in ((IN_Y0 - 0.5, IN_Y0), (IN_Y1, IN_Y1 + 0.5)):                  # lid clicks in here
        for x0, x1 in ((9.5, 17.5), (27.5, 35.5)):
            s.cut(x0, y0, TOP - 2.2, x1, y1, TOP - 1.0)
    return s


def lid():
    s = Solid()
    s.add(-WALL, IN_Y0 - WALL, TOP, IN_L + WALL, IN_Y1 + WALL, TOP + LID)
    for y0, y1, r0, r1 in ((IN_Y0 + 0.3, 1.25, IN_Y0 - 0.25, IN_Y0 + 0.3),
                           (SPAN - 1.25, IN_Y1 - 0.3, IN_Y1 - 0.3, IN_Y1 + 0.25)):
        s.add(9, y0, ZERO_Z + ZERO_T + 0.3, 18, y1, TOP)            # holds the Zero down
        s.add(27, y0, TOP - 2.5, 36, y1, TOP)
        for x0, x1 in ((10, 17), (28, 35)):
            s.add(x0, r0, TOP - 2.0, x1, r1, TOP - 1.2)
    for y0, y1 in ((0.3, 2.6), (SPAN - 2.6, SPAN - 0.3)):          # stops the Zero sliding back
        s.add(23.95, y0, ZERO_Z + 0.2, 24.75, y1, TOP)
    s.add(IN_L + 0.1, 0.9, ZERO_Z + 3.4, IN_L + WALL, SPAN - 0.9, TOP)   # closes above the wires
    return s


def zero_block():
    s = Solid()
    y = MID - ZERO_W / 2
    s.add(0.3, y, ZERO_Z, 0.3 + ZERO_L, y + ZERO_W, ZERO_Z + ZERO_T)
    s.add(-0.85, MID - 4.5, ZERO_Z + ZERO_T, 6.5, MID + 4.5, ZERO_Z + ZERO_T + USB_H)
    s.add(0.5, MID - 3.7, ZERO_Z - 1.0, 23.6, MID + 3.7, ZERO_Z)         # parts underneath
    s.add(0.5, MID - 5.0, ZERO_Z - 0.3, 7.5, MID + 5.0, ZERO_Z)          # USB socket solder
    return s


def resistor_block():
    s = Solid()
    for x in COLS:
        m = (LO + HI) / 2
        s.add(x - 1.2, m - 3.2, ZERO_Z, x + 1.2, m + 3.2, ZERO_Z + 2.4)
        s.add(x - 0.3, LO - 0.3, ZERO_Z + 0.9, x + 0.3, HI + 0.3, ZERO_Z + 1.5)
        for y in (LO, HI):
            s.add(x - 0.3, y - 0.3, BOARD_Z - 1.0, x + 0.3, y + 0.3, ZERO_Z + 1.5)
    return s


def main():
    write_stl(os.path.join(HERE, "solder-board.stl"), flip(board().quads()))
    write_stl(os.path.join(HERE, "case.stl"), base().quads())
    write_stl(os.path.join(HERE, "lid.stl"), flip(lid().quads()))
    grey, green, blue, white = (150, 156, 165), (60, 170, 110), (70, 120, 200), (225, 225, 220)
    render(os.path.join(IMAGES, "exploded.png"),
           [(base().quads(), grey, (0, 0, 0)), (board().quads(), green, (0, 0, 13)),
            (resistor_block().quads(), (222, 200, 160), (0, 0, 18)),
            (zero_block().quads(), blue, (0, 0, 21)), (lid().quads(), white, (0, 0, 31))], size=(1000, 900))
    render(os.path.join(IMAGES, "board-underside.png"), [(flip(board().quads()), green, (0, 0, 0))],
           size=(900, 560), pitch=50)
    print("done")


if __name__ == "__main__":
    main()
