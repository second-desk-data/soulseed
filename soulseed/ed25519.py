# MIT License
#
# Copyright (c) 2026 Soulseed contributors
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
"""Pure Python Ed25519 signatures, implemented from RFC 8032.

The group law runs in extended twisted Edwards coordinates (Hisil et
al.), so a scalar multiplication costs field multiplications instead of
field inversions; signing and verifying take tens of milliseconds. The
public functions follow RFC 8032 sections 5.1.5 to 5.1.7 exactly and
pass the RFC 8032 section 7.1 test vectors, which the test suite checks
byte for byte. Pure Python is still far slower than a native library,
and this code is not constant time; both limits are stated in the
README rather than hidden.
"""

import hashlib

b = 256
q = 2 ** 255 - 19
l = 2 ** 252 + 27742317777372353535851937790883648493


def _h(m):
    return hashlib.sha512(m).digest()


def _inv(x):
    return pow(x, q - 2, q)


d = (-121665 * _inv(121666)) % q
_I = pow(2, (q - 1) // 4, q)


def _xrecover(y):
    xx = (y * y - 1) * _inv(d * y * y + 1)
    x = pow(xx, (q + 3) // 8, q)
    if (x * x - xx) % q != 0:
        x = (x * _I) % q
    if x % 2 != 0:
        x = q - x
    return x


# Points are extended coordinates (X, Y, Z, T) with x = X/Z, y = Y/Z,
# and T = XY/Z. The identity is (0, 1, 1, 0).
_By = (4 * _inv(5)) % q
_Bx = _xrecover(_By)
B = (_Bx, _By, 1, (_Bx * _By) % q)
_IDENTITY = (0, 1, 1, 0)


def _add(P, Q):
    X1, Y1, Z1, T1 = P
    X2, Y2, Z2, T2 = Q
    A = ((Y1 - X1) * (Y2 - X2)) % q
    Bv = ((Y1 + X1) * (Y2 + X2)) % q
    C = (T1 * 2 * d * T2) % q
    D = (Z1 * 2 * Z2) % q
    E = (Bv - A) % q
    F = (D - C) % q
    G = (D + C) % q
    H = (Bv + A) % q
    return ((E * F) % q, (G * H) % q, (F * G) % q, (E * H) % q)


def _double(P):
    X1, Y1, Z1, _T1 = P
    A = (X1 * X1) % q
    Bv = (Y1 * Y1) % q
    C = (2 * Z1 * Z1) % q
    D = (-A) % q
    E = ((X1 + Y1) * (X1 + Y1) - A - Bv) % q
    G = (D + Bv) % q
    F = (G - C) % q
    H = (D - Bv) % q
    return ((E * F) % q, (G * H) % q, (F * G) % q, (E * H) % q)


def _scalarmult(P, e):
    Q = _IDENTITY
    for i in range(e.bit_length() - 1, -1, -1):
        Q = _double(Q)
        if (e >> i) & 1:
            Q = _add(Q, P)
    return Q


def _point_equal(P, Q):
    X1, Y1, Z1, _ = P
    X2, Y2, Z2, _ = Q
    return ((X1 * Z2 - X2 * Z1) % q == 0
            and (Y1 * Z2 - Y2 * Z1) % q == 0)


def _encodepoint(P):
    X, Y, Z, _T = P
    zinv = _inv(Z)
    x = (X * zinv) % q
    y = (Y * zinv) % q
    out = bytearray(y.to_bytes(32, "little"))
    if x & 1:
        out[31] |= 0x80
    return bytes(out)


def _bit(h, i):
    return (h[i // 8] >> (i % 8)) & 1


def _hint(m):
    h = _h(m)
    return sum(2 ** i * _bit(h, i) for i in range(2 * b))


def _clamp(h):
    return 2 ** (b - 2) + sum(2 ** i * _bit(h, i) for i in range(3, b - 2))


def _decodepoint(s):
    y = sum(2 ** i * _bit(s, i) for i in range(0, b - 1))
    if y >= q:
        raise ValueError("y coordinate out of range")
    x = _xrecover(y)
    if (x & 1) != _bit(s, b - 1):
        x = q - x
    if (-x * x + y * y - 1 - d * x * x * y * y) % q != 0:
        raise ValueError("point is not on the curve")
    return (x, y, 1, (x * y) % q)


def publickey(secret):
    """Derive the 32 byte public key from a 32 byte secret (RFC 8032 5.1.5)."""
    if len(secret) != 32:
        raise ValueError("secret must be 32 bytes")
    a = _clamp(_h(secret))
    return _encodepoint(_scalarmult(B, a))


def sign(message, secret, pub=None):
    """Produce a 64 byte Ed25519 signature over message (RFC 8032 5.1.6)."""
    if len(secret) != 32:
        raise ValueError("secret must be 32 bytes")
    if pub is None:
        pub = publickey(secret)
    h = _h(secret)
    a = _clamp(h)
    r = _hint(h[b // 8: b // 4] + message)
    R = _scalarmult(B, r)
    S = (r + _hint(_encodepoint(R) + pub + message) * a) % l
    return _encodepoint(R) + S.to_bytes(32, "little")


def verify(signature, message, pub):
    """Return True if signature is a valid Ed25519 signature (RFC 8032 5.1.7)."""
    if len(signature) != 64 or len(pub) != 32:
        return False
    try:
        R = _decodepoint(signature[0:32])
        A = _decodepoint(pub)
    except Exception:
        return False
    S = int.from_bytes(signature[32:64], "little")
    if S >= l:
        return False
    h = _hint(signature[0:32] + pub + message)
    return _point_equal(_scalarmult(B, S), _add(R, _scalarmult(A, h)))
