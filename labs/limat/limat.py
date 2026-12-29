"""DC-S5 2.9 Movie coefficient layout. Pure integer model, no device I/O."""
KEPT = {0, 2, 3, 5, 9, 10}


def pack(slots, reduced=False):
    """Pack twelve signed halfwords into six words in Movie order."""
    if len(slots) != 12 or any(type(x) is not int or not -32768 <= x <= 32767
                               for x in slots):
        raise ValueError("expected twelve signed 16-bit integers")
    halves = [(v & 65535) if not reduced or i in KEPT else 0
              for i, v in enumerate(slots)]
    return tuple(lo | (hi << 16) for lo, hi in zip(halves[::2], halves[1::2]))


def blend(a, b, weight):
    """Interpolate one coefficient between endpoints. Half ties round upward."""
    t = max(0, min(weight - 256, 256))
    return a + ((b - a) * t + 128) // 256
