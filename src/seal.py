"""The certificate this computer shows to a paired phone.

Nobody signs it but the computer itself. The phone learns its fingerprint from the QR code and talks to no other one,
so nobody in between can listen or pretend to be this computer. Python can use such a certificate, but not make one,
so the few steps for that are here: a key on the curve P-256, and the file format X.509. The encryption is OpenSSL's.
"""
import base64
import hashlib
import secrets
from datetime import datetime, timedelta

PRIME = 2 ** 256 - 2 ** 224 + 2 ** 192 + 2 ** 96 - 1
ORDER = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
START = (0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296, 0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5)


def add(a, b):
    """The sum of two points on the curve. None is the point far out."""
    if a is None or b is None:
        return a or b
    if a[0] == b[0]:
        if (a[1] + b[1]) % PRIME == 0:
            return None
        slope = (3 * a[0] * a[0] - 3) * pow(2 * a[1], -1, PRIME)
    else:
        slope = (b[1] - a[1]) * pow(b[0] - a[0], -1, PRIME)
    x = (slope * slope - a[0] - b[0]) % PRIME
    return x, (slope * (a[0] - x) - a[1]) % PRIME


def times(number, point=START):
    total = None
    while number:
        if number & 1:
            total = add(total, point)
        point, number = add(point, point), number >> 1
    return total


def sign(key, data):
    digest = int.from_bytes(hashlib.sha256(data).digest(), "big")
    while True:
        once = secrets.randbelow(ORDER - 1) + 1
        r = times(once)[0] % ORDER
        s = pow(once, -1, ORDER) * (digest + r * key) % ORDER
        if r and s:
            return row(whole(r), whole(s))


# The file format. Every part is a kind, a length and its bytes.

def part(kind, *inside):
    data = b"".join(inside)
    size = bytes([len(data)]) if len(data) < 128 else (lambda raw: bytes([128 + len(raw)]) + raw)(len(data).to_bytes((len(data).bit_length() + 7) // 8, "big"))
    return bytes([kind]) + size + data


def row(*inside):
    return part(0x30, *inside)


def whole(number):
    return part(0x02, number.to_bytes(number.bit_length() // 8 + 1, "big"))


def name_of(*numbers):
    """What something is, as a row of numbers that the standard gives out."""
    data = bytes([numbers[0] * 40 + numbers[1]])
    for number in numbers[2:]:
        digits = [number & 127]
        while number > 127:
            number >>= 7
            digits.append(number & 127 | 128)
        data += bytes(reversed(digits))
    return part(0x06, data)


def bits(data):
    return part(0x03, b"\0", data)


def text(kind, data):
    body = base64.encodebytes(data).decode().replace("\n", "")
    lines = "\n".join(body[at:at + 64] for at in range(0, len(body), 64))
    return f"-----BEGIN {kind}-----\n{lines}\n-----END {kind}-----\n"


def make(owner="Voxtide"):
    """A new key and its certificate, both as text for a file."""
    key = secrets.randbelow(ORDER - 1) + 1
    x, y = times(key)
    point, curve, signed = b"\4" + x.to_bytes(32, "big") + y.to_bytes(32, "big"), name_of(1, 2, 840, 10045, 3, 1, 7), row(name_of(1, 2, 840, 10045, 4, 3, 2))
    who = row(part(0x31, row(name_of(2, 5, 4, 3), part(0x0C, owner.encode("utf-8")))))
    now = datetime.utcnow()
    since, until = (part(0x17, day.strftime("%y%m%d%H%M%SZ").encode()) for day in (now - timedelta(days=2), now + timedelta(days=20 * 365)))
    names = row(name_of(2, 5, 29, 17), part(0x04, row(part(0x82, b"voxtide.local"))))
    body = row(part(0xA0, whole(2)), whole(secrets.randbits(120) | 1), signed, who, row(since, until), who, row(row(name_of(1, 2, 840, 10045, 2, 1), curve), bits(point)), part(0xA3, row(names)))
    return (text("EC PRIVATE KEY", row(whole(1), part(0x04, key.to_bytes(32, "big")), part(0xA0, curve), part(0xA1, bits(point)))),
            text("CERTIFICATE", row(body, signed, bits(sign(key, body)))))


def fingerprint(certificate):
    """SHA-256 of a certificate file, the way the QR code carries it."""
    raw = base64.b64decode("".join(line for line in certificate.splitlines() if not line.startswith("-")))
    return base64.urlsafe_b64encode(hashlib.sha256(raw).digest()).decode().rstrip("=")
