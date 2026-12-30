"""The panel font draws the setup alphabet, including punctuation."""

from firmware.text import FONT, fill_buf, glyph_rows, missing_glyphs, paint_line, paint_text


def test_setup_alphabet_is_not_blank():
    sample = "Pico Panel WiFi setup Wifi Network: pico-panel Password: abcd2345 Open Browser: 192.168.4.1 Gateway: https://gateway.example.com:10444 Looking for Wi-Fi networks Connected"
    assert missing_glyphs(sample) == []
    for ch in sample:
        rows = glyph_rows(ch)
        if ch != " ":
            assert any(rows), ch


def test_unknown_glyph_is_visible():
    assert glyph_rows("~") == FONT["?"]
    buf = paint_line("Password: abcd2345")
    assert any(buf)


def test_fill_buf_paints_every_pixel():
    buf = bytearray(4 * 2 * 2)
    fill_buf(buf, 4, 2, 0xF800)
    assert buf == bytes((0xF8, 0x00)) * 8


def test_paint_text_skips_bands_outside_the_glyphs():
    buf = bytearray(8 * 4 * 2)
    paint_text(buf, 8, 4, "A", 0, -14, 0xFFFF, scale=2)
    assert buf == bytearray(len(buf))
    paint_text(buf, 8, 4, "A", 0, 4, 0xFFFF, scale=2)
    assert buf == bytearray(len(buf))
