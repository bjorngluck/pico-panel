"""The panel font draws the setup alphabet, including punctuation."""

from firmware.text import FONT, glyph_rows, missing_glyphs, paint_line


def test_setup_alphabet_is_not_blank():
    sample = "Pico Panel WiFi setup Wifi Network: pico-panel Password: abcd2345 Open Browser: 192.168.4.1 Gateway: https://gateway.example.com:10443 Looking for Wi-Fi networks Connected"
    assert missing_glyphs(sample) == []
    for ch in sample:
        rows = glyph_rows(ch)
        if ch != " ":
            assert any(rows), ch


def test_unknown_glyph_is_visible():
    assert glyph_rows("~") == FONT["?"]
    buf = paint_line("Password: abcd2345")
    assert any(buf)
