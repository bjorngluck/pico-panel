"""Map the light sensor to a backlight duty and smooth it."""

try:
    import config
except ImportError:
    from firmware import config


def clamp(value, lo, hi):
    if value < lo:
        return lo
    if value > hi:
        return hi
    return value


def map_light(raw, adc_full=None, bl_max=None):
    """Linear map of an ADC count onto a duty. Values may fall outside the clamp."""
    if adc_full is None:
        adc_full = config.ADC_FULL
    if bl_max is None:
        bl_max = config.BL_MAX
    return int(raw) * int(bl_max) // int(adc_full)


def brightness(raw):
    """clamp(map(light sensor), BL_MIN, BL_MAX)."""
    return clamp(map_light(raw), config.BL_MIN, config.BL_MAX)


class Smoother:
    """Integer average. The first sample is used as-is, later samples move part way."""

    def __init__(self, weight=None):
        if weight is None:
            weight = config.BL_SMOOTH
        self.weight = weight
        self.value = None

    def push(self, sample):
        sample = int(sample)
        if self.value is None or self.weight <= 1:
            self.value = sample
            return sample
        prev = self.value
        self.value = (prev * (self.weight - 1) + sample) // self.weight
        return self.value
