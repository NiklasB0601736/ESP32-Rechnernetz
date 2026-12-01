"""Bounded CBOR profile for this simulator (RFC 8949).

Supports definite-length maps/arrays, text, bytes, ints, booleans, null and
64-bit floats. Not a general CBOR implementation. No tags or indefinite items.
"""
import math
import struct


def _head(major, value):
    for additional, length, limit in ((24, 1, 256), (25, 2, 65536), (26, 4, 2**32), (27, 8, 2**64)):
        if value < 24:
            return bytes([(major << 5) | value])
        if value < limit:
            return bytes([(major << 5) | additional]) + value.to_bytes(length, 'big')
    raise ValueError('integer too large')


def encode(value):
    if value is None: return b'\xf6'
    if value is False: return b'\xf4'
    if value is True: return b'\xf5'
    if isinstance(value, int): return _head(0 if value >= 0 else 1, value if value >= 0 else -1-value)
    if isinstance(value, float):
        if not math.isfinite(value): raise ValueError('non-finite number')
        return b'\xfb' + struct.pack('>d', value)
    if isinstance(value, (str, bytes)):
        raw = value.encode('utf-8') if isinstance(value, str) else value
        return _head(3 if isinstance(value, str) else 2, len(raw)) + raw
    if isinstance(value, (list, tuple)): return _head(4, len(value)) + b''.join(encode(v) for v in value)
    if isinstance(value, dict): return _head(5, len(value)) + b''.join(encode(k)+encode(v) for k, v in value.items())
    raise ValueError('unsupported CBOR type')


def decode(raw):
    if not isinstance(raw, bytes) or len(raw) > 65536: raise ValueError('CBOR size limit')
    position = 0

    def read(count):
        nonlocal position
        if count < 0 or position+count > len(raw): raise ValueError('truncated CBOR')
        result = raw[position:position+count]
        position += count
        return result

    def item(depth=0):
        if depth > 16: raise ValueError('CBOR nesting limit')
        first = read(1)[0]
        major, info = first >> 5, first & 31
        if major == 7:
            if info in (20, 21, 22): return {20: False, 21: True, 22: None}[info]
            if info == 27:
                result = struct.unpack('>d', read(8))[0]
                if not math.isfinite(result): raise ValueError('non-finite CBOR')
                return result
            raise ValueError('unsupported CBOR simple value')
        if info < 24: length = info
        elif info in (24, 25, 26, 27): length = int.from_bytes(read(2**(info-24)), 'big')
        else: raise ValueError('indefinite CBOR not supported')
        if major == 0: return length
        if major == 1: return -1-length
        if length > 65536: raise ValueError('CBOR container limit')
        if major == 2: return read(length)
        if major == 3: return read(length).decode('utf-8')
        if major == 4: return [item(depth+1) for _ in range(length)]
        if major == 5:
            result = {}
            for _ in range(length):
                key, value = item(depth+1), item(depth+1)
                if not isinstance(key, (str, int)) or key in result: raise ValueError('invalid CBOR map key')
                result[key] = value
            return result
        raise ValueError('unsupported CBOR major type')

    value = item()
    if position != len(raw): raise ValueError('trailing CBOR data')
    return value
