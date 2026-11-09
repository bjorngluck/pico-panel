"""XPT2046 raw samples to screen points, debounce, and tile hit testing."""

from __future__ import annotations

import json


def solve_affine(samples):
    """Three (raw_x, raw_y, screen_x, screen_y) points to six affine terms."""
    if len(samples) != 3:
        raise ValueError("need 3 points")
    rows = [(float(p[0]), float(p[1]), 1.0) for p in samples]

    def solve(vals):
        matrix = [list(rows[i]) + [float(vals[i])] for i in range(3)]
        for col in range(3):
            pivot = col
            for row in range(col, 3):
                if abs(matrix[row][col]) > abs(matrix[pivot][col]):
                    pivot = row
            matrix[col], matrix[pivot] = matrix[pivot], matrix[col]
            div = matrix[col][col]
            if abs(div) < 1e-9:
                raise ValueError("points are colinear")
            for col2 in range(col, 4):
                matrix[col][col2] /= div
            for row in range(3):
                if row == col:
                    continue
                factor = matrix[row][col]
                for col2 in range(col, 4):
                    matrix[row][col2] -= factor * matrix[col][col2]
        return matrix[0][3], matrix[1][3], matrix[2][3]

    ax, bx, cx = solve([p[2] for p in samples])
    ay, by, cy = solve([p[3] for p in samples])
    return (ax, bx, cx, ay, by, cy)


class Affine:
    def __init__(self, coeff):
        self.coeff = coeff

    def map(self, raw_x, raw_y):
        a, b, c, d, e, f = self.coeff
        return (a * raw_x + b * raw_y + c, d * raw_x + e * raw_y + f)


def load_calib(path):
    with open(path, "rb") as handle:
        raw = json.loads(handle.read().decode())
    samples = []
    for point in raw["points"]:
        rx, ry = point["raw"]
        sx, sy = point["screen"]
        samples.append((rx, ry, sx, sy))
    return Affine(solve_affine(samples))


class Debouncer:
    """A press counts after it stays down for hold_ms. One event per press."""

    def __init__(self, hold_ms=30):
        self.hold_ms = hold_ms
        self._candidate = False
        self._since = 0
        self._stable = False

    def feed(self, pressed, now):
        if pressed != self._candidate:
            self._candidate = pressed
            self._since = now
            return None
        if now - self._since < self.hold_ms:
            return None
        if pressed == self._stable:
            return None
        self._stable = pressed
        if pressed:
            return "down"
        return "up"


def hit_tile(x, y, tiles):
    for tile in tiles:
        if tile.contains(x, y):
            return tile
    return None


def inside(bounds, x, y):
    left, top, width, height = bounds
    return left <= x < left + width and top <= y < top + height


# XPT2046 control bytes: 12-bit, differential.
XPT_X = 0xD0
XPT_Y = 0x90


def decode_xpt_pair(x_bytes, y_bytes):
    """Turn the two reply bytes of each axis into a 12-bit raw sample."""
    raw_x = ((x_bytes[1] << 8) | x_bytes[2]) >> 3
    raw_y = ((y_bytes[1] << 8) | y_bytes[2]) >> 3
    return raw_x & 0x0FFF, raw_y & 0x0FFF
