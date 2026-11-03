import os
import time
import uuid


def uuid7() -> uuid.UUID:
    """UUID versión 7 (RFC 9562): ordenable por tiempo, mejora la localidad de los índices."""
    ms = time.time_ns() // 1_000_000
    aleatorio = int.from_bytes(os.urandom(10))
    valor = (ms & ((1 << 48) - 1)) << 80
    valor |= 0x7 << 76
    valor |= ((aleatorio >> 62) & 0xFFF) << 64
    valor |= 0b10 << 62
    valor |= aleatorio & ((1 << 62) - 1)
    return uuid.UUID(int=valor)
