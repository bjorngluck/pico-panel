"""Host checks for the fixed-frame UART reader."""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "firmware"))

import uart_app


def test_round_trip_and_dropped_controls():
    frame = uart_app.encode_frame(0x20)
    assert list(frame)[0] == 0xE7
    assert list(frame)[1] == 0x10
    assert all(not (0x01 <= b <= 0x05) for b in frame)
    try:
        uart_app.encode_frame(0x03)
        raise AssertionError("reserved code accepted")
    except ValueError:
        pass

    parser = uart_app.Parser()
    noise = bytes((0x01, 0x02, 0x03, 0x04, 0x05, 0x0D))
    spliced = bytes((frame[0], 0x03, frame[1], 0x01, frame[2], 0x05, frame[3]))
    found = parser.feed_all(noise + spliced + noise)
    assert found == [0x20]

    parser = uart_app.Parser()
    assert parser.feed_all(b"\r\n\x03\x01\x05\x04") == []


class FakeUart:
    def __init__(self, data):
        self.data = data
        self.out = bytearray()

    def any(self):
        return len(self.data)

    def read(self, n):
        chunk = self.data[:n]
        self.data = self.data[n:]
        return chunk

    def write(self, buf):
        self.out.extend(buf)


def test_service_writes_frames_not_prompts():
    src = open(os.path.join(ROOT, "firmware", "uart_app.py"), "r").read()
    assert "dupterm" not in src
    assert ">>>" not in src

    frame = uart_app.encode_frame(0x11)
    raw = b"\r\x03\x01\x05\x04" + frame
    uart = FakeUart(raw)
    accepted = uart_app.service(uart, uart_app.Parser(), uart.write)
    assert accepted == [0x11]
    blob = bytes(uart.out)
    assert b">>>" not in blob
    assert b"raw REPL" not in blob
    assert blob == frame


if __name__ == "__main__":
    test_round_trip_and_dropped_controls()
    test_service_writes_frames_not_prompts()
    print("PASS")
