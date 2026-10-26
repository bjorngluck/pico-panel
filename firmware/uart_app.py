"""UART0 reader for the production image. Fixed frames only.

Frame (4 bytes): 0xE7, 0x10, code, crc.
crc is (0xE7 ^ 0x10 ^ code) | 0x80, so it is never in 0x01..0x05.
Bytes 0x01 through 0x05 are dropped and never enter the frame buffer.
Those bytes are Ctrl-A, Ctrl-B, Ctrl-C, Ctrl-D and Ctrl-E.

service() reads whatever is already buffered and returns. The UI calls it
once per turn. This module does not attach the UART to the interactive console.
"""

SYNC0 = 0xE7
SYNC1 = 0x10
FRAME_LEN = 4
BAUD = 115200


def crc_byte(code):
    return (SYNC0 ^ SYNC1 ^ (code & 0xFF)) | 0x80


def encode_frame(code):
    """Build one frame. Codes 0x01..0x05 are refused."""
    code = code & 0xFF
    if 0x01 <= code <= 0x05:
        raise ValueError("code reserved")
    return bytes((SYNC0, SYNC1, code, crc_byte(code)))


class Parser:
    def __init__(self):
        self.buf = bytearray()

    def feed(self, byte):
        """Return a code when a full valid frame closes, else None."""
        if 0x01 <= byte <= 0x05:
            return None
        self.buf.append(byte)
        if len(self.buf) > FRAME_LEN:
            self.buf = self.buf[-FRAME_LEN:]
        if len(self.buf) < FRAME_LEN:
            return None
        if self.buf[0] != SYNC0 or self.buf[1] != SYNC1:
            return None
        code = self.buf[2]
        if 0x01 <= code <= 0x05:
            return None
        if self.buf[3] != crc_byte(code):
            return None
        self.buf = bytearray()
        return code

    def feed_all(self, data):
        found = []
        for byte in data:
            code = self.feed(byte)
            if code is not None:
                found.append(code)
        return found


def service(uart, parser, write):
    """Non-blocking. Writes one fixed frame back per accepted code."""
    n = uart.any()
    if not n:
        return []
    data = uart.read(n)
    if not data:
        return []
    accepted = []
    for byte in data:
        code = parser.feed(byte)
        if code is None:
            continue
        accepted.append(code)
        write(encode_frame(code))
    return accepted


def open_uart(UART, Pin):
    return UART(0, baudrate=BAUD, tx=Pin(0), rx=Pin(1))


def main():
    """One service turn. The UI loop calls service() itself."""
    from machine import Pin, UART

    uart = open_uart(UART, Pin)
    return service(uart, Parser(), uart.write)
