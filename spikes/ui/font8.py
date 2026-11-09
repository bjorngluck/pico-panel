"""8x8 glyphs drawn at 2x. Lower case is folded to upper case."""

from __future__ import annotations

# 16 hex chars, 8 bytes, high bit is the left pixel.
_HEX = {
    " ": "0000000000000000",
    "-": "00000000FF000000",
    ".": "0000000000001818",
    "0": "3C667E76666C3C00",
    "1": "1838181818187E00",
    "2": "3C66060C18307F00",
    "3": "3C66061C06663C00",
    "4": "0C1C3C6C7F0C0C00",
    "5": "7E607C0606663C00",
    "6": "1C30607C66663C00",
    "7": "7E060C1818303000",
    "8": "3C663C663C663C00",
    "9": "3C66663E060C3800",
    "A": "183C66C3C3FFC3C3",
    "B": "FC667C66667C6600",
    "C": "3C66C0C0C0663C00",
    "D": "F86C6666666CF800",
    "E": "FE62C0F8C062FE00",
    "F": "FE62C0F8C0C0C000",
    "G": "3C66C0CEC6663C00",
    "H": "C3C3C3FFC3C3C3C3",
    "I": "3C18181818183C00",
    "J": "1E0C0C0C0CCC7800",
    "K": "C6CCD8F0D8CCC600",
    "L": "C0C0C0C0C0C6FE00",
    "M": "C3667E7E6E66C3C3",
    "N": "C3E3F3DBCFC7C3C3",
    "O": "3C66C3C3C3663C00",
    "P": "FC667C60C0C0C000",
    "Q": "3C66C3C3DB6E3C07",
    "R": "FC667C6CC6C6C600",
    "S": "7CC0C07C06667C00",
    "T": "FF18181818181800",
    "U": "C3C3C3C3C3663C00",
    "V": "C3C366663C181800",
    "W": "C3C3C36E7E3666C3",
    "X": "C3663C183C66C300",
    "Y": "C3C3663C18181800",
    "Z": "FF860C183060FF00",
}


def glyph_rows(char):
    key = char.upper() if ("a" <= char <= "z") else char
    raw = _HEX.get(key, "0000000000000000")
    return tuple(int(raw[index:index + 2], 16) for index in range(0, 16, 2))


def draw_text_x2(fb, text, x, y, color):
    """Draw text with the 8x8 font scaled by 2. Advance is 16 px."""
    cursor = x
    for char in text:
        rows = glyph_rows(char)
        for row, bits in enumerate(rows):
            mask = 0x80
            col = 0
            while mask:
                if bits & mask:
                    fb.fill_rect(cursor + col * 2, y + row * 2, 2, 2, color)
                mask >>= 1
                col += 1
        cursor += 16
    return cursor
