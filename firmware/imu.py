"""ICM-20948 accelerometer. Magnetometer stays off. Motion wakes the screen."""

from firmware import config

REG_BANK = 0x7F
REG_PWR = 0x06
REG_ACCEL_H = 0x2D
BANK_0 = 0x00
BANK_2 = 0x20
PWR_RESET = 0x80
PWR_RUN = 0x01
# +/-2 g, low-pass on. Matches the vendor bank-2 accel config with DLPF.
ACCEL_CFG = 0x31
ACCEL_CFG_REG = 0x14


def _s16(hi, lo):
    raw = ((hi & 0xFF) << 8) | (lo & 0xFF)
    if raw & 0x8000:
        raw -= 0x10000
    return raw


def decode_accel(data):
    return (
        _s16(data[0], data[1]),
        _s16(data[2], data[3]),
        _s16(data[4], data[5]),
    )


def moved(prev, sample, threshold=None):
    if threshold is None:
        threshold = config.IMU_WAKE_DELTA
    if prev is None or sample is None:
        return False
    total = (
        abs(int(sample[0]) - int(prev[0]))
        + abs(int(sample[1]) - int(prev[1]))
        + abs(int(sample[2]) - int(prev[2]))
    )
    return total >= threshold


class Motion:
    def __init__(self, threshold=None):
        if threshold is None:
            threshold = config.IMU_WAKE_DELTA
        self.threshold = threshold
        self.prev = None

    def update(self, sample):
        if sample is None:
            return False
        sample = (int(sample[0]), int(sample[1]), int(sample[2]))
        if self.prev is None:
            self.prev = sample
            return False
        hit = moved(self.prev, sample, self.threshold)
        self.prev = sample
        return hit


def init_imu(i2c, sleep_ms):
    """Wake the accel only. The magnetometer is left powered down."""
    addr = config.IMU_ADDR
    i2c.writeto_mem(addr, REG_BANK, bytes([BANK_0]))
    i2c.writeto_mem(addr, REG_PWR, bytes([PWR_RESET]))
    sleep_ms(100)
    i2c.writeto_mem(addr, REG_PWR, bytes([PWR_RUN]))
    i2c.writeto_mem(addr, REG_BANK, bytes([BANK_2]))
    i2c.writeto_mem(addr, ACCEL_CFG_REG, bytes([ACCEL_CFG]))
    i2c.writeto_mem(addr, REG_BANK, bytes([BANK_0]))
    sleep_ms(50)


def read_accel(i2c):
    try:
        data = i2c.readfrom_mem(config.IMU_ADDR, REG_ACCEL_H, 6)
    except Exception:
        return None
    if data is None or len(data) < 6:
        return None
    return decode_accel(data)
