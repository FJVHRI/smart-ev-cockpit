"""Validate a canvas PNG without image libraries or writing an uploaded file."""
import base64
import struct
import zlib

from .common import ApiError, require


def signature_png(value):
    prefix = 'data:image/png;base64,'
    require(isinstance(value, str) and value.startswith(prefix), '请在签名区域手写签名')
    error = '签名图片无效，请清除后重签'
    try:
        raw = base64.b64decode(value[len(prefix):], validate=True)
        require(raw.startswith(b'\x89PNG\r\n\x1a\n'), error)
        pos, compressed = 8, bytearray()
        while pos < len(raw):
            size, kind = struct.unpack_from('>I4s', raw, pos)
            chunk = raw[pos + 8:pos + 8 + size]
            crc, = struct.unpack_from('>I', raw, pos + 8 + size)
            require(zlib.crc32(kind + chunk) == crc, error)
            if pos == 8:
                require(kind == b'IHDR', error)
                w, h, depth, mode, method, filt, interlace = struct.unpack('>IIBBBBB', chunk)
                require(0 < w * h <= 2_100_000 and max(w, h) <= 4096 and depth == 8 and mode in (2, 6)
                        and method == filt == interlace == 0, error)
            elif kind == b'IDAT':
                compressed.extend(chunk)
            elif kind == b'IEND':
                require(size == 0 and pos + 12 == len(raw), error)
                break
            pos += size + 12
        else:
            raise ApiError(error)
        channels = 4 if mode == 6 else 3
        stride = 1 + w * channels
        decoder = zlib.decompressobj()
        pixels = decoder.decompress(compressed, stride * h + 1)
        require(decoder.eof and len(pixels) == stride * h and max(pixels[::stride]) <= 4, error)
        require(has_ink(pixels, stride, channels), '请在签名区域手写签名')
    except (struct.error, ValueError, zlib.error) as exc:
        raise ApiError(error) from exc
    return value


def has_ink(data, stride, n):
    # Predict each scanline for a solid image in the five PNG filter modes.
    # A left or upper predictor equals the first pixel anywhere away from edges.
    first = data[1:n + 1]
    row = first * ((stride - 1) // n)
    half = bytes((x + 1) // 2 for x in first)
    zeros = bytes(len(row))
    for pos in range(0, len(data), stride):
        kind = data[pos]
        if kind == 0 or (kind == 2 and pos == 0):
            expected = row
        elif kind == 1 or (kind == 4 and pos == 0):
            expected = first + zeros[n:]
        elif kind == 3:
            expected = half + zeros[n:] if pos else first + half * (len(row) // n - 1)
        else:
            expected = zeros
        actual = data[pos + 1:pos + stride]
        if n == 4 and first[3] == 0:
            # Hidden RGB values in fully transparent pixels do not count.
            if actual[3::4] != expected[3::4]:
                return True
        elif actual != expected:
            return True
    return False
