"""5x7 status text. One line buffer, drawn only when that line changes."""

from firmware import config


def _rows(*text):
    return tuple(int(row, 2) for row in text)


# Bit 4 is the left pixel. Enough for the status page and the empty-cell screen.
FONT = {
    " ": _rows("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    "%": _rows("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    "-": _rows("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    ".": _rows("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    "/": _rows("00001", "00001", "00010", "00100", "01000", "10000", "10000"),
    ":": _rows("00000", "00100", "00100", "00000", "00100", "00100", "00000"),
    "0": _rows("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": _rows("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": _rows("01110", "10001", "00001", "00010", "00100", "01000", "11111"),
    "3": _rows("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": _rows("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": _rows("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": _rows("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": _rows("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": _rows("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": _rows("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    "a": _rows("00000", "00000", "01110", "00001", "01111", "10001", "01111"),
    "b": _rows("10000", "10000", "11110", "10001", "10001", "10001", "11110"),
    "c": _rows("00000", "00000", "01110", "10000", "10000", "10001", "01110"),
    "e": _rows("00000", "00000", "01110", "10001", "11111", "10000", "01110"),
    "g": _rows("00000", "00000", "01111", "10001", "01111", "00001", "01110"),
    "h": _rows("10000", "10000", "10110", "11001", "10001", "10001", "10001"),
    "i": _rows("00100", "00000", "01100", "00100", "00100", "00100", "01110"),
    "l": _rows("01100", "00100", "00100", "00100", "00100", "00100", "01110"),
    "m": _rows("00000", "00000", "11010", "10101", "10101", "10101", "10101"),
    "n": _rows("00000", "00000", "10110", "11001", "10001", "10001", "10001"),
    "p": _rows("00000", "00000", "11110", "10001", "11110", "10000", "10000"),
    "r": _rows("00000", "00000", "10110", "11001", "10000", "10000", "10000"),
    "t": _rows("00100", "00100", "01110", "00100", "00100", "00101", "00010"),
    "v": _rows("00000", "00000", "10001", "10001", "10001", "01010", "00100"),
    "y": _rows("00000", "00000", "10001", "10001", "01111", "00001", "01110"),
}


def glyph_rows(ch):
    return FONT.get(ch, FONT[" "])


def format_fixed(value, digits):
    number = float(value)
    sign = ""
    if number < 0:
        sign = "-"
        number = -number
    scale = 1
    i = 0
    while i < digits:
        scale *= 10
        i += 1
    scaled = int(number * scale + 0.5)
    whole = scaled // scale
    if digits <= 0:
        return sign + str(whole)
    frac = scaled % scale
    text = str(frac)
    while len(text) < digits:
        text = "0" + text
    return "%s%d.%s" % (sign, whole, text)


def paint_line(text, width=None, scale=2):
    """White glyphs on a black line. Returns a RGB565 buffer."""
    if width is None:
        width = config.SCREEN_W
    height = config.LINE_H
    buf = bytearray(width * height * 2)
    advance = 6 * scale
    x = 2
    y = 1
    limit_y = height
    i = 0
    while i < len(text):
        rows = glyph_rows(text[i])
        row = 0
        while row < 7:
            bits = rows[row]
            col = 0
            while col < 5:
                if (bits >> (4 - col)) & 1:
                    sy = 0
                    while sy < scale:
                        sx = 0
                        py = y + row * scale + sy
                        while sx < scale:
                            px = x + col * scale + sx
                            if 0 <= px < width and 0 <= py < limit_y:
                                off = (py * width + px) * 2
                                buf[off] = 0xFF
                                buf[off + 1] = 0xFF
                            sx += 1
                        sy += 1
                col += 1
            row += 1
        x += advance
        if x >= width:
            break
        i += 1
    return buf
