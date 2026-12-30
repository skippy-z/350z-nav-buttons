"""Checks the case: watertight STLs, no overlapping parts, and correctly separated wiring.

  python check_case.py
"""
import itertools
import os
import struct
import sys
from collections import Counter
import make_case as m

def common(a, b):
    axes = [sorted(set(p) | set(q)) for p, q in zip(a.axes(), b.axes())]
    A, B = a.cells(axes)[1], b.cells(axes)[1]
    return sum((axes[0][i+1]-axes[0][i])*(axes[1][j+1]-axes[1][j])*(axes[2][k+1]-axes[2][k]) for i, j, k in A & B)
def pieces(s):
    left = set(s.cells()[1]); n = 0
    while left:
        n += 1; todo = [left.pop()]
        while todo:
            c = todo.pop()
            for a in range(3):
                for d in (1, -1):
                    q = list(c); q[a] += d; q = tuple(q)
                    if q in left: left.remove(q); todo.append(q)
    return n
ok = True
for name in ("solder-board", "case", "lid"):
    b = open(os.path.join(m.HERE, name + ".stl"), "rb").read(); n = struct.unpack_from("<I", b, 80)[0]
    edges = Counter(); vol = 0; pts = []
    for i in range(n):
        t = [tuple(round(x, 3) for x in struct.unpack_from("<3f", b, 84 + 50*i + 12 + 12*k)) for k in range(3)]
        pts += t
        for k in range(3): edges[(t[k], t[(k+1) % 3])] += 1
        (a, c, d) = t; vol += (a[0]*(c[1]*d[2]-c[2]*d[1]) - a[1]*(c[0]*d[2]-c[2]*d[0]) + a[2]*(c[0]*d[1]-c[1]*d[0])) / 6
    bad = sum(1 for (p, q), c in edges.items() if c != edges.get((q, p), 0))
    size = [round(max(p[i] for p in pts) - min(p[i] for p in pts), 2) for i in range(3)]
    ok &= bad == 0 and vol > 0; print(name, "size", size, "volume %.0f mm3" % vol, "open edges", bad)
P = {"case": m.base(), "board": m.board(), "zero": m.zero_block(), "lid": m.lid(), "resistors": m.resistor_block()}
for k in ("case", "board", "lid"):
    n = pieces(P[k]); ok &= n == 1; print(k, "is", n, "piece")
for a, b in itertools.combinations(P, 2):
    c = common(P[a], P[b])
    if c > 1e-6: ok = False; print("OVERLAP", a, b, round(c, 3))
def segs():
    for net, paths in m.TRACES.items():
        for p in paths:
            for a, b in zip(p, p[1:]): yield net, min(a[0],b[0]), min(a[1],b[1]), max(a[0],b[0]), max(a[1],b[1])
S = list(segs()); H = [(n, x, y, x, y) for n, x, y, _ in m.WIRE_HOLES + m.ZERO_PINS]
for (v, lo, hi), x in zip(m.RESISTORS, m.COLS): H += [(lo, x, m.LO, x, m.LO), (hi, x, m.HI, x, m.HI)]
def gap(p, q): return (max(p[1]-q[3], q[1]-p[3], 0)**2 + max(p[2]-q[4], q[2]-p[4], 0)**2) ** .5
A = S + H; near = min((gap(p, q), p[0], q[0]) for p, q in itertools.combinations(A, 2) if p[0] != q[0])
print("closest different wires, centre to centre: %.2f mm (%s / %s)" % near); ok &= near[0] >= 2.4
for h in H:   # every hole sits on its own net, and each net is one connected group
    if not any(s[0] == h[0] and gap(h, s) < 0.15 for s in S): ok = False; print("NOT CONNECTED", h)
for net in m.TRACES:
    L = [s for s in S if s[0] == net]; g = [L.pop()]
    while True:
        n = [s for s in L if any(gap(s, q) < 0.01 for q in g)]
        if not n: break
        g += n; L = [s for s in L if s not in n]
    if L: ok = False; print("BROKEN NET", net)
for r in m.RIDGES:
    for a in A:
        if gap(a, ("r",) + r) < 0.3: ok = False; print("RIDGE ON WIRE", r, a)
assert {(n, w) for n, _, _, w in m.WIRE_HOLES} == {("RED","red"),("GREEN","green")}
assert {n: set(w) for n, _, _, w in m.SLOTS} == {"GND":{"black","black/white","black/yellow","+ car ground"},"12V":{"orange","yellow","+ car 12 V"}}
boxes = [(n, x-m.WIRE/2, y-m.WIRE/2, x+m.WIRE/2, y+m.WIRE/2) for n, x, y, _ in m.WIRE_HOLES] + [(n, m.END-m.SLOT_W/2, a, m.END+m.SLOT_W/2, b) for n, a, b, _ in m.SLOTS]
for h in boxes:
    if not any(t[0] == h[0] and gap(h, t) == 0 for t in S): ok = False; print("HOLE OFF ITS WIRE", h)
    for r in m.RIDGES:
        if gap(h, ("r",)+r) < 1e-6 and min(h[3], r[2])-max(h[1], r[0]) > 1e-6 and min(h[4], r[3])-max(h[2], r[1]) > 1e-6: ok = False; print("RIDGE OVER HOLE", h, r)
    for a in A:
        if a[0] != h[0] and gap(a, h) < 1.2: ok = False; print("OTHER WIRE NEAR HOLE", a, h, gap(a, h))
for p, q in itertools.combinations(boxes, 2):      # a wall must fill the space between neighbouring holes
    if gap(p, q) < 0.65: ok = False; print("HOLES TOO CLOSE", p, q)
for p, q in zip(sorted(boxes, key=lambda b: b[2]), sorted(boxes, key=lambda b: b[2])[1:]):
    if not any(r[0] <= 35.1 and r[2] >= 38.2 and r[1] >= p[4]-1e-6 and r[3] <= q[2]+1e-6 for r in m.RIDGES): ok = False; print("NO WALL BETWEEN", p, q)
holes = [(x, y, m.LEAD/2) for x in m.COLS for y in (m.LO, m.HI)]
for r in m.RIDGES:
    for x, y, h in holes:
        if x-h < r[2]-1e-6 and x+h > r[0]+1e-6 and y-h < r[3]-1e-6 and y+h > r[1]+1e-6: ok = False; print("RIDGE OVER HOLE", r, x, y)
print("7 connector wires + 2 car wires placed; wall between every neighbouring hole")
print("backlight: yellow to 12 V, black/white to ground")
print("closed size: %.1f x %.1f x %.1f mm" % (m.IN_L + 2*m.WALL, m.IN_W + 2*m.WALL, m.TOP + m.LID))
print("CASE OK" if ok else "CASE BAD")
sys.exit(0 if ok else 1)
