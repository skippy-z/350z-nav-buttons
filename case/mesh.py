"""Small box-modelling helper: solids from boxes, STL files and pictures."""
import math
import struct
import zlib
from bisect import bisect_left


class Solid:
    """Boxes added and cut in order, turned into a watertight mesh."""

    def __init__(self):
        self.ops = []

    def add(self, x0, y0, z0, x1, y1, z1):
        self.ops.append((1, x0, y0, z0, x1, y1, z1))

    def cut(self, x0, y0, z0, x1, y1, z1):
        self.ops.append((0, x0, y0, z0, x1, y1, z1))

    def axes(self):
        return [sorted({round(o[i], 4) for o in self.ops for i in (a + 1, a + 4)}) for a in range(3)]

    def cells(self, axes=None):
        axes = axes or self.axes()
        full = set()
        for keep, *b in self.ops:
            spans = [range(bisect_left(axes[a], round(b[a], 4)), bisect_left(axes[a], round(b[a + 3], 4)))
                     for a in range(3)]
            block = {(i, j, k) for i in spans[0] for j in spans[1] for k in spans[2]}
            full = full | block if keep else full - block
        return axes, full

    def quads(self):
        axes, full = self.cells()
        out = []
        for c in full:
            lo = [axes[a][c[a]] for a in range(3)]
            hi = [axes[a][c[a] + 1] for a in range(3)]
            for a in range(3):
                u, v = (a + 1) % 3, (a + 2) % 3
                for side in (0, 1):
                    n = list(c)
                    n[a] += 1 if side else -1
                    if tuple(n) in full:
                        continue
                    pts = []
                    for p, q in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        pt = [0, 0, 0]
                        pt[a] = hi[a] if side else lo[a]
                        pt[u] = hi[u] if p else lo[u]
                        pt[v] = hi[v] if q else lo[v]
                        pts.append(tuple(pt))
                    out.append((pts if side else pts[::-1], a, 1 if side else -1))
        return out


def flip(quads):
    """Turns a part upside down for printing, resting on z = 0."""
    top = max(p[2] for q, _, _ in quads for p in q)
    return [([(x, -y, top - z) for x, y, z in q], a, -n if a else n) for q, a, n in quads]


def write_stl(path, quads):
    tris = [(q[0], q[1], q[2]) for q, _, _ in quads] + [(q[0], q[2], q[3]) for q, _, _ in quads]
    low = min(p[2] for t in tris for p in t)
    with open(path, "wb") as f:
        f.write(b"350Z nav switch adapter".ljust(80) + struct.pack("<I", len(tris)))
        for t in tris:
            a, b = ([t[k][i] - t[0][i] for i in range(3)] for k in (1, 2))
            n = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
            size = math.sqrt(sum(v * v for v in n))
            f.write(struct.pack("<3f", *[v / size for v in n]))
            for x, y, z in t:
                f.write(struct.pack("<3f", x, y, z - low))
            f.write(b"\0\0")


def render(path, parts, size=(1000, 760), yaw=-35, pitch=32):
    """Small shaded picture. parts: (quads, colour, offset)."""
    w, h = size
    cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    cp, sp = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))

    def view(p):
        x, y = p[0] * cy - p[1] * sy, p[0] * sy + p[1] * cy
        return x, p[2] * cp + y * sp, y * cp - p[2] * sp

    faces = []
    for quads, colour, off in parts:
        for q, a, n in quads:
            normal = [0, 0, 0]
            normal[a] = n
            if view(normal)[2] < 0:
                shade = (0.72, 0.86, 1.0)[a]
                faces.append(([view([p[i] + off[i] for i in range(3)]) for p in q],
                              bytes(int(c * shade) for c in colour)))
    xs = [p[0] for f, _ in faces for p in f]
    ys = [p[1] for f, _ in faces for p in f]
    k = min((w - 60) / (max(xs) - min(xs)), (h - 60) / (max(ys) - min(ys)))
    ox, oy = (w - k * (max(xs) + min(xs))) / 2, (h + k * (max(ys) + min(ys))) / 2
    pix, depth = bytearray(b"\xf6\xf6\xf4" * (w * h)), [1e9] * (w * h)
    for f, colour in faces:
        p = [(ox + k * x, oy - k * y, d) for x, y, d in f]
        (ax, ay, ad), (bx, by, bd), (cx, cy2, cd) = p[0], p[1], p[3]
        ux, uy, vx, vy = bx - ax, by - ay, cx - ax, cy2 - ay
        det = ux * vy - uy * vx
        if abs(det) < 1e-9:
            continue
        for y in range(max(0, int(min(q[1] for q in p))), min(h, int(max(q[1] for q in p)) + 2)):
            for x in range(max(0, int(min(q[0] for q in p))), min(w, int(max(q[0] for q in p)) + 2)):
                s = ((x - ax) * vy - (y - ay) * vx) / det
                t = ((y - ay) * ux - (x - ax) * uy) / det
                if -0.001 <= s <= 1.001 and -0.001 <= t <= 1.001:
                    d = ad + s * (bd - ad) + t * (cd - ad)
                    if d < depth[y * w + x]:
                        depth[y * w + x] = d
                        pix[3 * (y * w + x):3 * (y * w + x) + 3] = colour
    raw = b"".join(b"\0" + bytes(pix[3 * w * y:3 * w * (y + 1)]) for y in range(h))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
