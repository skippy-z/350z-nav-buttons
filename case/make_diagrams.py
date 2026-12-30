"""Draws the wiring and soldering diagrams from the same sizes as the print files.

  python make_diagrams.py
"""
import os
import make_case as m

COLOUR = {"12V": "#e07b1a", "RED": "#d23b3b", "GREEN": "#1f9d57", "GND": "#33373d", "PIN 1": "#8b4fc0", "PIN 2": "#2f6fd0"}
BODY = {"4.7k": "#f1dfb8", "8.2k": "#bcd8ee"}


def svg(width, height, label, shapes):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.0f} {height:.0f}" role="img" aria-label="{label}" '
            'font-family="Segoe UI, Arial, sans-serif" font-size="18" font-weight="600" fill="#1d2126">'
            f'<rect width="100%" height="100%" fill="#fff"/>{"".join(shapes)}</svg>\n')


def text(x, y, words, extra=""):
    return f'<text x="{x:.0f}" y="{y:.0f}" {extra}>{words}</text>'


def line(points, colour, width=5):
    path = " ".join(f"{x:.0f},{y:.0f}" for x, y in points)
    return f'<polyline points="{path}" fill="none" stroke="{colour}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"/>'


def dot(x, y, colour):
    return f'<circle cx="{x:.0f}" cy="{y:.0f}" r="7" fill="{colour}"/>'


def resistor(x, y, value, w=84, h=34):
    return (f'<rect x="{x - w / 2}" y="{y - h / 2}" width="{w}" height="{h}" rx="9" fill="{BODY[value]}" stroke="#777"/>'
            + text(x, y + 6, value, 'text-anchor="middle" font-size="16"'))


def wiring():
    names = ["orange", "yellow", "black/white", "red", "green", "black", "black/yellow"]
    y = [70 + 62 * i for i in range(7)]
    right, bold = 'text-anchor="end"', 'font-weight="700"'
    s = [text(150, 28, "Switch's one-line connector", bold + ' text-anchor="middle"'),
         '<rect x="170" y="42" width="56" height="432" rx="8" fill="#2a2d31"/>']
    for i in range(7):
        s += [f'<rect x="186" y="{y[i] - 11}" width="24" height="22" fill="#e9c56a"/>',
              text(198, y[i] + 6, i + 1, 'text-anchor="middle" font-size="16"'), text(158, y[i] + 6, names[i], right)]
    orange, black, violet, blue = COLOUR["12V"], COLOUR["GND"], COLOUR["PIN 1"], COLOUR["PIN 2"]
    s += [line([(212, y[0]), (600, y[0])], orange), text(612, y[0] + 6, "Car 12 V, switched and fused"),
          line([(212, y[1]), (300, y[1]), (300, y[0])], orange), dot(300, y[0], orange),
          text(316, y[1] + 6, "backlight + joined to 12 V: always lit", 'font-size="16" fill="#a5560c"')]
    # Ground rail on the left, crossing the red and green wires
    g = 412
    hop = f'<path d="M262 {y[2]} V{y[3] - 11} a11 11 0 0 1 0 22 V{y[4] - 11} a11 11 0 0 1 0 22 V{y[6]}" fill="none" stroke="{black}" stroke-width="5"/>'
    s += [line([(212, y[3]), (652, y[3])], COLOUR["RED"]), line([(420, y[3]), (652, y[3])], violet),
          line([(212, y[4]), (652, y[4])], COLOUR["GREEN"]), line([(420, y[4]), (652, y[4])], blue),
          line([(212, y[2]), (262, y[2])], black), hop,
          text(280, y[2] + 6, "backlight − joined to ground", 'font-size="16" fill="#33373d"')]
    s.append('<rect x="640" y="216" width="250" height="196" rx="12" fill="#e8eefb" stroke="#5a79b8" stroke-width="2"/>')
    s += [text(765, 244, "RP2040-Zero", bold + ' text-anchor="middle"'), text(878, y[3] + 38, "USB-C to computer", right)]
    for yy, words in ((y[3], "1"), (y[4], "2"), (380, "GND")):
        s += [f'<circle cx="652" cy="{yy}" r="8" fill="#e9c56a" stroke="#777"/>', text(670, yy + 6, words, bold)]
    s += [resistor(380, y[3], "4.7k"), resistor(380, y[4], "4.7k"),
          f'<path d="M570 {y[3]} V{y[4] - 11} a11 11 0 0 1 0 22 V{g}" fill="none" stroke="{violet}" stroke-width="5"/>',
          line([(480, y[4]), (480, g)], blue), line([(570, 385), (570, g)], black), line([(480, 385), (480, g)], black),
          resistor(570, 366, "8.2k", 44, 40), resistor(480, 366, "8.2k", 44, 40),
          dot(570, y[3], violet), dot(480, y[4], blue),
          line([(212, y[5]), (262, y[5])], black), dot(262, y[5], black),
          line([(262, g), (625, g), (625, 380), (650, 380)], black), dot(262, g, black), dot(480, g, black), dot(570, g, black),
          line([(212, y[6]), (600, y[6])], black), dot(262, y[6], black), text(612, y[6] + 6, "Car ground")]
    return svg(910, 490, "Wiring diagram", s)


def layout(under):
    k = 21

    def p(x, y):
        return 190 + (m.SPAN - y if under else y) * k, 46 + x * k

    def rect(x0, y0, x1, y1, style):
        a, b = p(x0, y0), p(x1, y1)
        x, w = min(a[0], b[0]), abs(a[0] - b[0])
        return f'<rect x="{x:.0f}" y="{a[1]:.0f}" width="{w:.0f}" height="{b[1] - a[1]:.0f}" {style}/>'
    s = [rect(m.BOARD_X0, 0.2, m.BOARD_X1, m.SPAN - 0.2, 'rx="5" fill="#eef1ee" stroke="#8b948d" stroke-width="2"')]
    middle = 'text-anchor="middle"'
    if under:
        x0, y0, x1, y1 = m.WINDOW
        s.append(rect(m.BOARD_X0, y0, x1, y1, 'fill="#fff" stroke="#8b948d" stroke-width="2"'))
        c = p(12, m.MID)
        s += [text(c[0], c[1], "opening for the", middle), text(c[0], c[1] + 24, "Zero's own parts", middle)]
        s += [rect(*r, 'fill="#aeb8b0"') for r in m.RIDGES]
        for net, paths in m.TRACES.items():
            s += [line([p(*q) for q in path], COLOUR[net], 9) for path in paths]
    else:
        s += [rect(0.3, 0.25, 23.8, 18.25, 'rx="6" fill="#dfe8fa" stroke="#5a79b8" stroke-width="2"'),
              rect(-0.8, m.MID - 4.5, 6.5, m.MID + 4.5, 'rx="6" fill="#c9ced6" stroke="#777"')]
        c = p(3, m.MID)
        s += [text(c[0], c[1] + 6, "USB-C", middle), text(c[0], p(14, 0)[1], "RP2040-Zero", middle)]
        for (value, _, _), x in zip(m.RESISTORS, m.COLS):
            c = p(x, (m.LO + m.HI) / 2)
            s += [line([p(x, m.LO), p(x, m.HI)], "#777", 4), resistor(c[0], c[1], value, 6.4 * k, 2.3 * k)]
    for x in m.COLS:
        for y in (m.LO, m.HI):
            c = p(x, y)
            s.append(f'<circle cx="{c[0]:.0f}" cy="{c[1]:.0f}" r="8" fill="#fff" stroke="#333" stroke-width="2"/>')
    for net, x, y, name in m.ZERO_PINS:
        c = p(x, y)
        s.append(f'<circle cx="{c[0]:.0f}" cy="{c[1]:.0f}" r="11" fill="#fff" stroke="{COLOUR[net]}" stroke-width="5"/>')
        side = c[0] > p(0, m.MID)[0]
        s.append(text(c[0] + (45 if side else -45), c[1] + 6, f"Zero {name}", f'text-anchor="{"start" if side else "end"}" fill="{COLOUR[net]}"'))
    foot = p(m.BOARD_X1, 0)[1]
    def label(x, words, net):
        return [text(x, foot + 24 + 22 * i, w, f'{middle} font-size="16" fill="{COLOUR[net]}"') for i, w in enumerate(words)]
    for net, x, y, name in m.WIRE_HOLES:
        c = p(x, y)
        s.append(f'<circle cx="{c[0]:.0f}" cy="{c[1]:.0f}" r="14" fill="#fff" stroke="{COLOUR[net]}" stroke-width="6"/>')
        s += label(c[0], [name], net)
    for net, y0, y1, names in m.SLOTS:
        s.append(rect(m.END - m.SLOT_W / 2, y0, m.END + m.SLOT_W / 2, y1, f'rx="12" fill="#fff" stroke="{COLOUR[net]}" stroke-width="6"'))
        s += label(p(0, (y0 + y1) / 2)[0], names, net)
    return svg(770, foot + 110, f"Board from {'below' if under else 'above'}", s)


def main():
    for name, picture in (("wiring", wiring()), ("board-top", layout(False)), ("board-underneath", layout(True))):
        with open(os.path.join(m.IMAGES, name + ".svg"), "w", encoding="utf-8", newline="\n") as f:
            f.write(picture)
    print("diagrams written")


if __name__ == "__main__":
    main()
