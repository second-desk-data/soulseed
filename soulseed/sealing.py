"""Sealed capsules: encryption at rest for private capsules.

The scheme is built only from hashlib and hmac, and it is stated here
exactly, with its limits:

  Keys        SHA-512("soulseed-seal-v1" || agent secret) split into a
              32 byte encryption key and a 32 byte MAC key. Only the
              holder of the agent's Ed25519 private key can derive them.
  Cipher      a keystream of HMAC-SHA256(enc_key, nonce || counter)
              blocks XORed with the plaintext. The nonce is 16 fresh
              random bytes per capsule.
  Integrity   encrypt-then-MAC: HMAC-SHA256(mac_key, nonce || ct) is
              stored with the capsule and checked before decryption.

Honest limits: this is a careful construction from standard library
primitives, not a standardised AEAD. Python's standard library has no
AES or ChaCha20, so v1 uses the HMAC keystream above. It keeps a sealed
payload unreadable to anyone without the agent's key, and any change
to the ciphertext is detected by the MAC (and would also break the
capsule's signature and the chain). It has not had a public security
review. Treat it as privacy against casual and offline readers, not as
a substitute for a reviewed cipher in high risk settings.

The chain stays publicly verifiable while sealed: author, type,
timestamp, prev link, and signature are all outside the sealed payload,
and the signature covers the sealed form, so anyone can verify the
chain's integrity without being able to read the private parts.
"""

import hashlib
import hmac
import os

_DOMAIN = b"soulseed-seal-v1"


def _derive(secret):
    material = hashlib.sha512(_DOMAIN + secret).digest()
    return material[:32], material[32:]


def _keystream(enc_key, nonce, length):
    out = bytearray()
    counter = 0
    while len(out) < length:
        out.extend(hmac.new(enc_key, nonce + counter.to_bytes(4, "big"),
                            hashlib.sha256).digest())
        counter += 1
    return bytes(out[:length])


def is_sealed(payload):
    return isinstance(payload, dict) and payload.get("sealed") is True


def seal(secret, plaintext_bytes):
    """Seal bytes to the agent's key. Returns the sealed payload dict."""
    enc_key, mac_key = _derive(secret)
    nonce = os.urandom(16)
    stream = _keystream(enc_key, nonce, len(plaintext_bytes))
    ct = bytes(a ^ b for a, b in zip(plaintext_bytes, stream))
    mac = hmac.new(mac_key, nonce + ct, hashlib.sha256).hexdigest()
    return {"sealed": True, "v": 1, "nonce": nonce.hex(),
            "ct": ct.hex(), "mac": mac}


def unseal(secret, sealed):
    """Recover the plaintext bytes, or raise ValueError if the MAC fails
    (wrong key, or the sealed payload was altered)."""
    enc_key, mac_key = _derive(secret)
    nonce = bytes.fromhex(sealed["nonce"])
    ct = bytes.fromhex(sealed["ct"])
    expected = hmac.new(mac_key, nonce + ct, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, sealed["mac"]):
        raise ValueError("sealed capsule does not authenticate "
                         "(wrong key, or it was altered)")
    stream = _keystream(enc_key, nonce, len(ct))
    return bytes(a ^ b for a, b in zip(ct, stream))
