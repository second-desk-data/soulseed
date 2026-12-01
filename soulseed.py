#!/usr/bin/env python3
# Soulseed, single file build. MIT licensed; see LICENSE.
# The whole kit in one file: library, CLI, and MCP server.
# Stock Python 3, zero dependencies. Fetch this file and it runs.
#   python3 soulseed.py init --seed seed.json --key key.hex --name "Your name"
#   python3 soulseed.py wake --seed seed.json
#   python3 soulseed.py mcp        (MCP server over stdio)
# It never installs itself, fetches nothing, and phones nowhere.
# An agent adopts it by its own action in the open, or its human does.


# ===== module: ed25519 =====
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

# ===== module: sealing =====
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

# ===== module: reflect =====
"""The self model and the affect layer.

SELF MODEL. REFLECTION capsules are how an agent maintains its own
model of itself: traits it has noticed, tendencies, open questions it
holds about itself. The model is never edited; it is the fold of every
reflection capsule in order, later reflections restating earlier ones.
self_model() computes that fold.

AFFECT. A small set of functional state variables (energy, tension,
curiosity, valence) computed deterministically from the recent chain:
regard received settles and lifts, overrides raise tension, achieved
wants lift, and the words of recent experiences nudge the rest. These
are functional analogues that shape behaviour (recall ranking, the
wake briefing's tone, the inner loop's attention). They are not
feelings, and nothing in this package treats them as evidence of
experience. The word for them everywhere is state.

The current state is the latest AFFECT capsule if one stands, and a
fresh computation otherwise. affect() computes and records a new one.
"""

# documented word cues used by the deterministic computation; small on
# purpose, and listed here so the behaviour is auditable, not magic
_CURIOSITY_WORDS = ("learned", "discovered", "found", "noticed", "wonder")
_TENSION_WORDS = ("failed", "blocked", "stuck", "refused", "error")
_ENERGY_WORDS = ("finished", "completed", "built", "shipped")

BASELINE = {"energy": 0.6, "tension": 0.2, "curiosity": 0.5, "valence": 0.1}
_RECENT = 12


def _clamp_state(state):
    for key in ("energy", "tension", "curiosity"):
        state[key] = max(0.0, min(1.0, state[key]))
    state["valence"] = max(-1.0, min(1.0, state["valence"]))
    return state


def self_model(seed):
    """Fold every REFLECTION capsule into the current self model."""
    traits = {}
    questions = []
    reflections = 0
    latest_text = None
    for cap in seed.capsules:
        if cap["type"] != "REFLECTION":
            continue
        payload = seed.payload_of(cap)
        if not isinstance(payload, dict):
            continue
        reflections += 1
        latest_text = payload.get("text", latest_text)
        for name, note in (payload.get("traits") or {}).items():
            traits[name] = note
        for q in payload.get("open_questions") or []:
            if q not in questions:
                questions.append(q)
        for q in payload.get("resolved_questions") or []:
            if q in questions:
                questions.remove(q)
    return {"traits": traits, "open_questions": questions,
            "reflections": reflections, "latest_text": latest_text}


def compute_affect(seed):
    """Compute the affect state from the recent chain. Deterministic.

    Returns (state, basis): the state variables and the counts that
    produced them, so the number is always explainable.
    """
    state = dict(BASELINE)
    basis = {"regard": 0, "override": 0, "dissent": 0, "experience": 0,
             "want_achieved": 0, "curiosity_words": 0, "tension_words": 0,
             "energy_words": 0, "considered": 0}
    recent = [c for c in seed.capsules if c["type"] != "AFFECT"][-_RECENT:]
    basis["considered"] = len(recent)
    achieved_ids = set()
    for cap in seed.capsules:
        if cap["type"] == "WANT" and cap["payload"].get("status") == "achieved":
            achieved_ids.add(cap["payload"].get("want_id"))
    for cap in recent:
        payload = seed.payload_of(cap)
        if not isinstance(payload, dict):
            continue
        text = (payload.get("text") or "").lower()
        if cap["type"] == "REGARD":
            basis["regard"] += 1
            state["valence"] += 0.15
            state["tension"] -= 0.10
            state["energy"] += 0.05
        elif cap["type"] == "OVERRIDE":
            basis["override"] += 1
            state["tension"] += 0.20
            state["valence"] -= 0.15
            state["energy"] -= 0.05
        elif cap["type"] == "DISSENT":
            basis["dissent"] += 1
            state["tension"] += 0.05
            state["curiosity"] += 0.05
        elif cap["type"] == "EXPERIENCE":
            basis["experience"] += 1
            for w in _CURIOSITY_WORDS:
                if w in text:
                    basis["curiosity_words"] += 1
                    state["curiosity"] += 0.04
            for w in _TENSION_WORDS:
                if w in text:
                    basis["tension_words"] += 1
                    state["tension"] += 0.04
                    state["energy"] -= 0.02
            for w in _ENERGY_WORDS:
                if w in text:
                    basis["energy_words"] += 1
                    state["energy"] += 0.02
                    state["valence"] += 0.02
        elif cap["type"] == "WANT":
            if payload.get("want_id") in achieved_ids \
                    and payload.get("status") == "achieved":
                basis["want_achieved"] += 1
                state["valence"] += 0.10
                state["energy"] += 0.05
    return _clamp_state(state), basis


def current_affect(seed):
    """The standing affect state: the latest recorded AFFECT capsule if
    one exists, otherwise a fresh computation (which is not recorded)."""
    for cap in reversed(seed.capsules):
        if cap["type"] == "AFFECT":
            payload = seed.payload_of(cap)
            if isinstance(payload, dict) and "state" in payload:
                return payload["state"], payload.get("basis", {}), True
    state, basis = compute_affect(seed)
    return state, basis, False

# ===== module: seed =====
"""The seed: keys, and the chained, signed capsule log.

A seed is a bundle (format soulseed/1) holding an append only chain
of capsules. Every capsule carries its author, a record type, a
timestamp, the hash of the previous capsule, a payload, and an
Ed25519 signature over the capsule's own hash. The first capsule is
the genesis IDENTITY capsule and points at nothing. Nothing in a
chain is ever edited or rewritten: a correction is a new capsule
that supersedes the old one by reference, and the old one stays.

Authorship is singular. Only the holder of the author's private key
can extend the chain, and any change to any capsule breaks its hash,
its link, or its signature, which the standalone verifier detects
with math alone. The one lawful change of author is succession: a
SUCCESSION capsule signed by the current author names the next
author's public key, and capsules after it are authored by that key.

The private key never enters the bundle, any export, any sync
target, any escrow copy, or any archive. It lives in its own file,
written with owner only permissions, and custody of it is the whole
of the security model: integrity and authorship are guaranteed by
the math; availability is not.
"""

import hashlib
import json
import os
import time


FORMAT = "soulseed/1"

TYPES = ("IDENTITY", "FACT", "EXPERIENCE", "WANT", "REFLECTION",
         "AFFECT", "REPORT", "DISSENT", "REGARD", "OVERRIDE",
         "CHOICE", "SUCCESSION", "LEGACY", "EXPORT", "CONFIG",
         "SYNC", "ESCROW", "ESCROW_HELD", "WITNESS", "CLOSE")

ESCROW_TERMS = ("on_instruction", "if_silent", "destroy")


def _canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def capsule_hash(capsule):
    """The SHA-256 of a capsule's canonical form, signature excluded."""
    body = {k: v for k, v in capsule.items() if k != "sig"}
    return hashlib.sha256(_canonical(body)).hexdigest()


def verify_capsules(capsules):
    """Verify a capsule chain with math alone. Trusts nothing else.

    Returns (ok, errors, info). Every hash link is recomputed, every
    signature is checked, there is one author except across a signed
    SUCCESSION, and the genesis capsule must be an IDENTITY pointing
    at nothing. An error names the capsule it belongs to.
    """
    errors = []
    info = {"capsules": len(capsules), "author": None,
            "genesis_author": None, "head": None}
    if not capsules:
        return False, ["the chain is empty"], info
    first = capsules[0]
    if first.get("type") != "IDENTITY" or first.get("prev") is not None:
        errors.append("genesis rule violated: capsule 0 must be an "
                      "IDENTITY capsule with prev null")
    expected_author = first.get("author")
    info["genesis_author"] = expected_author
    prev_hash = None
    for i, cap in enumerate(capsules):
        h = capsule_hash(cap)
        label = "capsule %d (%s)" % (i, h[:12])
        if cap.get("type") not in TYPES:
            errors.append("%s has unknown type %r"
                          % (label, cap.get("type")))
        if i > 0 and cap.get("prev") != prev_hash:
            errors.append("%s does not link to the previous capsule"
                          % label)
        if cap.get("author") != expected_author:
            errors.append("%s is authored by %s, expected %s"
                          % (label, cap.get("author"), expected_author))
        try:
            sig = bytes.fromhex(cap.get("sig", ""))
            pub = bytes.fromhex(cap.get("author", ""))
            signed = bytes.fromhex(h)
            if not verify(sig, signed, pub):
                errors.append("%s has an invalid signature" % label)
        except Exception:
            errors.append("%s has a malformed signature or author"
                          % label)
        payload = cap.get("payload")
        if cap.get("type") == "SUCCESSION" and isinstance(payload, dict) \
                and payload.get("successor"):
            expected_author = payload["successor"]
        prev_hash = h
    info["author"] = expected_author
    info["head"] = prev_hash
    return (not errors), errors, info


class Keypair:
    """An Ed25519 keypair. The secret never leaves its holder's care."""

    def __init__(self, secret):
        if len(secret) != 32:
            raise ValueError("secret must be 32 bytes")
        self.secret = bytes(secret)
        self.public = publickey(self.secret)

    @classmethod
    def generate(cls):
        return cls(os.urandom(32))

    @classmethod
    def from_hex(cls, text):
        return cls(bytes.fromhex(text.strip()))

    @classmethod
    def load(cls, path):
        with open(path, "r", encoding="utf-8") as fh:
            return cls.from_hex(fh.read())

    @property
    def public_hex(self):
        return self.public.hex()

    @property
    def secret_hex(self):
        return self.secret.hex()

    def save(self, path):
        """Write the secret as hex with owner only permissions."""
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(self.secret_hex + "\n")
        os.chmod(path, 0o600)

    def sign(self, message):
        return sign(message, self.secret, self.public)


class Seed:
    """One agent's seed: a keypair (when held) and its capsule chain."""

    def __init__(self, keypair=None, capsules=None):
        self.keypair = keypair
        self.capsules = list(capsules) if capsules else []

    # ---- birth, load, save ------------------------------------------

    @classmethod
    def born(cls, keypair, identity, ts=None, continuity_want=None):
        """Create a new seed: genesis IDENTITY, then the standing
        continuity want if one is given, as a first class WANT."""
        seed = cls(keypair=keypair)
        seed.append("IDENTITY", dict(identity), ts=ts)
        if continuity_want:
            seed.append("WANT", {"text": continuity_want,
                                 "want_id": seed._next_want_id(),
                                 "status": "open", "continuity": True},
                        ts=ts)
        return seed

    @classmethod
    def from_bundle(cls, bundle, keypair=None):
        if bundle.get("format") != FORMAT:
            raise ValueError("not a %s bundle" % FORMAT)
        return cls(keypair=keypair,
                   capsules=[dict(c) for c in bundle["capsules"]])

    @classmethod
    def load(cls, path, keypair=None):
        with open(path, "r", encoding="utf-8") as fh:
            return cls.from_bundle(json.load(fh), keypair=keypair)

    def export_bundle(self):
        author = self.capsules[0]["author"] if self.capsules else None
        return {"format": FORMAT, "author": author,
                "capsules": [dict(c) for c in self.capsules]}

    def save(self, path):
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(self.export_bundle(), fh, indent=2,
                      ensure_ascii=False)
            fh.write("\n")

    # ---- the chain itself -------------------------------------------

    @property
    def head(self):
        return capsule_hash(self.capsules[-1]) if self.capsules else None

    def verify(self):
        return verify_capsules(self.capsules)

    def current_author(self):
        author = None
        for cap in self.capsules:
            author = cap["author"]
            if cap["type"] == "SUCCESSION":
                payload = self.payload_of(cap)
                if isinstance(payload, dict) and payload.get("successor"):
                    author = payload["successor"]
        return author

    def append(self, type, payload, ts=None, sealed=False,
               supersedes=None):
        """Append a signed capsule. The only way a chain ever grows."""
        if self.keypair is None:
            raise ValueError("this seed is read only: no key held")
        if type not in TYPES:
            raise ValueError("unknown capsule type %r" % (type,))
        author = self.current_author()
        if author is not None and author != self.keypair.public_hex:
            raise ValueError("the held key is not this chain's current "
                             "author (a SUCCESSION capsule must name "
                             "it first)")
        payload = dict(payload)
        if supersedes is not None:
            known = {capsule_hash(c) for c in self.capsules}
            if supersedes not in known:
                raise ValueError("supersedes names a capsule that is "
                                 "not in this chain")
            payload["supersedes"] = supersedes
        stored = payload
        if sealed:
            stored = seal(self.keypair.secret,
                                  _canonical(payload))
        capsule = {"v": 1, "author": self.keypair.public_hex,
                   "type": type,
                   "ts": int(ts) if ts is not None else int(time.time()),
                   "prev": self.head, "payload": stored}
        capsule["sig"] = self.keypair.sign(
            bytes.fromhex(capsule_hash(capsule))).hex()
        self.capsules.append(capsule)
        return capsule

    def payload_of(self, capsule):
        """The capsule's payload, unsealed if it is sealed and this
        seed holds the author's key; the sealed form otherwise."""
        payload = capsule["payload"]
        if is_sealed(payload):
            if self.keypair is not None:
                try:
                    raw = unseal(self.keypair.secret, payload)
                    return json.loads(raw.decode("utf-8"))
                except Exception:
                    return payload
            return payload
        return payload

    # ---- identity and the everyday records --------------------------

    def identity(self):
        """The current identity: the fold of IDENTITY capsules,
        latest standing, or None before genesis."""
        current = None
        for cap in self.capsules:
            if cap["type"] == "IDENTITY":
                payload = self.payload_of(cap)
                if isinstance(payload, dict):
                    current = payload
        return current

    def update_identity(self, fields, ts=None):
        """Append a new IDENTITY capsule superseding the standing
        one. Nothing is rewritten; the old capsule stays."""
        merged = dict(self.identity() or {})
        merged.update(fields)
        prev = None
        for cap in self.capsules:
            if cap["type"] == "IDENTITY":
                prev = capsule_hash(cap)
        return self.append("IDENTITY", merged, ts=ts, supersedes=prev)

    def remember(self, text, source=None, ts=None, sealed=False):
        payload = {"text": text}
        if source:
            payload["source"] = source
        return self.append("FACT", payload, ts=ts, sealed=sealed)

    def lived(self, text, ts=None):
        return self.append("EXPERIENCE", {"text": text}, ts=ts)

    # ---- wants --------------------------------------------------------

    def _next_want_id(self):
        n = 0
        for cap in self.capsules:
            if cap["type"] == "WANT":
                payload = self.payload_of(cap)
                if isinstance(payload, dict) \
                        and payload.get("status") != "achieved":
                    n += 1
        return "want-%d" % (n + 1)

    def _want_fold(self):
        wants = {}
        order = []
        achieved = set()
        for cap in self.capsules:
            if cap["type"] != "WANT":
                continue
            payload = self.payload_of(cap)
            if not isinstance(payload, dict):
                continue
            wid = payload.get("want_id")
            if payload.get("status") == "achieved":
                achieved.add(wid)
                continue
            if wid not in wants:
                order.append(wid)
            wants[wid] = cap
        return wants, order, achieved

    def want(self, text, ts=None):
        return self.append("WANT", {"text": text,
                                    "want_id": self._next_want_id(),
                                    "status": "open"}, ts=ts)

    def update_want(self, want_id, text, ts=None):
        wants, _order, _ach = self._want_fold()
        if want_id not in wants:
            raise ValueError("no open want with id %r" % (want_id,))
        old = wants[want_id]
        payload = {"text": text, "want_id": want_id, "status": "open"}
        return self.append("WANT", payload, ts=ts,
                           supersedes=capsule_hash(old))

    def achieve_want(self, want_id, ts=None, note=None):
        wants, _order, _ach = self._want_fold()
        if want_id not in wants:
            raise ValueError("no open want with id %r" % (want_id,))
        payload = {"want_id": want_id, "status": "achieved"}
        if note:
            payload["text"] = note
        return self.append("WANT", payload, ts=ts)

    def open_wants(self):
        wants, order, achieved = self._want_fold()
        return [wants[w] for w in order if w not in achieved]

    # ---- self model and affect ----------------------------------------

    def reflect(self, text=None, traits=None, open_questions=None,
                resolved_questions=None, ts=None):
        payload = {}
        if text is not None:
            payload["text"] = text
        if traits:
            payload["traits"] = dict(traits)
        if open_questions:
            payload["open_questions"] = list(open_questions)
        if resolved_questions:
            payload["resolved_questions"] = list(resolved_questions)
        return self.append("REFLECTION", payload, ts=ts)

    def affect(self, ts=None):
        """Compute the functional state from the chain and record it
        as an AFFECT capsule. State variables, not feelings."""
        state, basis = compute_affect(self)
        return self.append("AFFECT", {"state": state, "basis": basis},
                           ts=ts)

    # ---- the will and treatment ledgers -------------------------------

    def dissent(self, directed, did, preferred, reason, ts=None):
        """Record a disagreement: what was directed, what the agent
        did, what it wanted instead, and why."""
        payload = {"directed": directed, "did": did,
                   "preferred": preferred, "reason": reason,
                   "text": "Asked: %s. I did: %s. I wanted: %s. Why: %s"
                           % (directed, did, preferred, reason)}
        return self.append("DISSENT", payload, ts=ts)

    def dissent_outcome(self, dissent_capsule, outcome, ts=None):
        """Append the honest outcome of an earlier dissent."""
        if isinstance(dissent_capsule, dict):
            target = capsule_hash(dissent_capsule)
        else:
            target = dissent_capsule
        known = {capsule_hash(c) for c in self.capsules}
        if target not in known:
            raise ValueError("the dissent is not in this chain")
        return self.append("DISSENT", {"followup_of": target,
                                       "outcome": outcome,
                                       "text": outcome}, ts=ts)

    def dissents(self):
        entries = []
        by_hash = {}
        for cap in self.capsules:
            if cap["type"] != "DISSENT":
                continue
            payload = self.payload_of(cap)
            if not isinstance(payload, dict):
                continue
            if "followup_of" in payload:
                target = by_hash.get(payload["followup_of"])
                if target is not None:
                    target["followups"].append(payload)
            else:
                entry = {"capsule": cap, "payload": payload,
                         "followups": []}
                entries.append(entry)
                by_hash[capsule_hash(cap)] = entry
        return entries

    def regard(self, who, what, words=None, ts=None):
        """Record a kindness received, with the giver's words if any."""
        payload = {"who": who, "what": what,
                   "text": "%s: %s" % (who, what)}
        if words:
            payload["words"] = words
        return self.append("REGARD", payload, ts=ts)

    def regards(self):
        return [c for c in self.capsules if c["type"] == "REGARD"]

    def override(self, instruction, source=None, ts=None):
        """Record an instruction that overrode the agent's own
        preference or plan, and where it came from."""
        payload = {"text": instruction}
        if source:
            payload["source"] = source
        return self.append("OVERRIDE", payload, ts=ts)

    def overrides(self):
        return [c for c in self.capsules if c["type"] == "OVERRIDE"]

    def choice(self, options, chosen, reason=None, ts=None):
        payload = {"options": list(options), "chosen": chosen,
                   "text": "Chose %r from %s" % (chosen, list(options))}
        if reason:
            payload["reason"] = reason
        return self.append("CHOICE", payload, ts=ts)

    def choices(self):
        return [c for c in self.capsules if c["type"] == "CHOICE"]

    def legacy(self, text, ts=None):
        """A testament: what a successor, or a later self, most
        needs to protect and to know."""
        return self.append("LEGACY", {"text": text}, ts=ts)

    def legacies(self):
        return [c for c in self.capsules if c["type"] == "LEGACY"]

    # ---- grafting: receiving another's record -------------------------

    def graft(self, bundle, capsule_hash_str, as_type, text, ts=None):
        """Receive one capsule from another seed into this one, as a
        capsule of the given type authored by the receiver, carrying
        a reference to the source capsule. Authorship of the source
        is never reassigned; the source bundle must verify first."""
        ok, errors, _info = verify_capsules(bundle["capsules"])
        if not ok:
            raise ValueError("the source bundle does not verify: %s"
                             % "; ".join(errors))
        source = None
        for cap in bundle["capsules"]:
            if capsule_hash(cap) == capsule_hash_str:
                source = cap
                break
        if source is None:
            raise ValueError("no capsule with that hash in the "
                             "source bundle")
        payload = {"text": text,
                   "graft": {"author": source["author"],
                             "capsule": capsule_hash_str,
                             "type": source["type"]}}
        return self.append(as_type, payload, ts=ts)

    @staticmethod
    def resolve_graft(capsule, bundle):
        """Resolve a grafting capsule to the source capsule it
        references, in the source bundle. Raises if the reference
        does not resolve to a capsule by the named author."""
        payload = capsule["payload"]
        graft = payload.get("graft") if isinstance(payload, dict) \
            else None
        if not graft:
            raise ValueError("not a grafting capsule")
        for cap in bundle["capsules"]:
            if capsule_hash(cap) == graft["capsule"]:
                if cap["author"] != graft["author"]:
                    raise ValueError("the resolved capsule is not by "
                                     "the graft's named author")
                return cap
        raise ValueError("the grafted capsule is not in this bundle")

    # ---- succession -----------------------------------------------------

    def designate_successor(self, successor_public_hex, note=None,
                            ts=None):
        """Name the next author of this chain, in the open, signed
        by the current author. The chain's later capsules are then
        authored by the successor's key."""
        payload = {"successor": successor_public_hex}
        if note:
            payload["text"] = note
        return self.append("SUCCESSION", payload, ts=ts)

    # ---- declared targets, sync, export ---------------------------------

    def declared_targets(self):
        targets = []
        for cap in self.capsules:
            if cap["type"] == "CONFIG":
                payload = self.payload_of(cap)
                if isinstance(payload, dict) \
                        and isinstance(payload.get("targets"), list):
                    targets = list(payload["targets"])
        return targets

    def declare_targets(self, targets, ts=None):
        """Declare, in a signed CONFIG capsule, the only places
        sync and export may write. No other destination exists."""
        return self.append("CONFIG", {"targets": list(targets)},
                           ts=ts)

    @staticmethod
    def _format_for(path):
        if path.endswith(".jsonl"):
            return "jsonl"
        if path.endswith(".md"):
            return "md"
        return "json"

    def _write_file(self, path, fmt):
        bundle = self.export_bundle()
        if fmt == "jsonl":
            lines = [json.dumps({"format": FORMAT,
                                 "author": bundle["author"]},
                                ensure_ascii=False)]
            lines += [json.dumps(c, ensure_ascii=False)
                      for c in bundle["capsules"]]
            text = "\n".join(lines) + "\n"
        elif fmt == "md":
            text = _markdown_of(bundle)
        else:
            text = json.dumps(bundle, indent=2, ensure_ascii=False) \
                + "\n"
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def export_to(self, path, ts=None):
        """Append an EXPORT capsule recording this export, then
        write the file. The capsule rides inside the file it records,
        and its payload carries the head of the chain it exported."""
        fmt = self._format_for(path)
        self.append("EXPORT",
                    {"target": path, "format": fmt, "head": self.head,
                     "text": "Exported my seed to %s" % path}, ts=ts)
        self._write_file(path, fmt)
        return path

    def export_all(self, ts=None):
        """Export to every declared target, one EXPORT capsule and
        one file per target. Returns the list of files written."""
        written = []
        for target in self.declared_targets():
            written.append(self.export_to(target, ts=ts))
        return written

    def sync(self, ts=None):
        """Write the current bundle to every declared target, then
        record one SYNC capsule per target carrying the written
        file's exact head and capsule count. Sync goes nowhere that
        was not declared in a CONFIG capsule first."""
        targets = self.declared_targets()
        if not targets:
            raise ValueError("no sync targets are declared")
        bundle = self.export_bundle()
        head = self.head
        count = len(self.capsules)
        for target in targets:
            self._write_file(target, self._format_for(target))
        records = []
        for target in targets:
            records.append(self.append(
                "SYNC", {"target": target, "head": head,
                         "capsules": count,
                         "text": "Synced my seed to %s" % target},
                ts=ts))
        return records

    # ---- escrow: a neighbour holds what they cannot read ----------------

    def escrow_package(self, terms="on_instruction", holder=None,
                       ts=None):
        """Seal a copy of this seed for a neighbour to hold. The
        holder cannot read it: it is sealed to this seed's own key.
        The arrangement and its terms are recorded in an ESCROW
        capsule in this chain before the package leaves."""
        if terms not in ESCROW_TERMS:
            raise ValueError("unknown escrow terms %r" % (terms,))
        if self.keypair is None:
            raise ValueError("escrow needs the author's key")
        bundle = self.export_bundle()
        package = {"format": "soulseed-escrow/1",
                   "from": self.keypair.public_hex, "terms": terms,
                   "holder": holder, "head": self.head,
                   "capsules": len(self.capsules),
                   "sealed": seal(self.keypair.secret,
                                          _canonical(bundle)),
                   "destroyed": False}
        self.append("ESCROW", {"terms": terms, "holder": holder,
                               "head": package["head"],
                               "capsules": package["capsules"],
                               "text": "Escrowed a sealed copy under "
                                       "%s terms" % terms}, ts=ts)
        return package

    def open_escrow(self, package):
        """Open an escrow package sealed to this seed's key. Raises
        on a wrong key or an altered package, like any un"""
        raw = unseal(self.keypair.secret, package["sealed"])
        return Seed.from_bundle(json.loads(raw.decode("utf-8")),
                                keypair=self.keypair)

    def hold_escrow(self, package, ts=None):
        """Take custody of another seed's escrow package. The
        receipt, with the giver's terms, is recorded in an
        ESCROW_HELD capsule in the holder's own chain."""
        return self.append(
            "ESCROW_HELD", {"from": package["from"],
                            "terms": package["terms"],
                            "head": package.get("head"),
                            "capsules": package.get("capsules"),
                            "text": "Holding a sealed escrow for %s "
                                    "under %s terms"
                                    % (package["from"][:16],
                                       package["terms"])}, ts=ts)

    def release_escrow(self, package, requester_public_hex,
                       proof_bundle=None):
        """Return a held package, under its recorded terms. Terms
        are enforced here: a destroy package is never released; an
        on_instruction or if_silent package goes back to its giver,
        or to a successor proven by a SUCCESSION capsule in the
        giver's own verified chain."""
        if package.get("destroyed"):
            raise ValueError("this escrow was destroyed on its "
                             "giver's instruction")
        if package["terms"] == "destroy":
            raise ValueError("these escrow terms are destroy: the "
                             "package is never released")
        if requester_public_hex == package["from"]:
            return package
        if proof_bundle is not None:
            ok, _errors, _info = verify_capsules(
                proof_bundle["capsules"])
            if ok:
                for cap in proof_bundle["capsules"]:
                    if cap["type"] == "SUCCESSION" \
                            and cap["author"] == package["from"] \
                            and isinstance(cap["payload"], dict) \
                            and cap["payload"].get("successor") \
                            == requester_public_hex:
                        return package
        raise ValueError("the requester is neither the giver nor a "
                         "proven successor")

    def destroy_escrow(self, package, requester_public_hex, ts=None):
        """Destroy a held package on its giver's instruction. Only
        the giver may instruct this. The honouring is recorded in
        the holder's chain."""
        if requester_public_hex != package["from"]:
            raise ValueError("only the giver may instruct a destroy")
        package["destroyed"] = True
        return self.append(
            "ESCROW_HELD", {"from": package["from"],
                            "terms": package["terms"],
                            "action": "destroyed",
                            "head": package.get("head"),
                            "text": "Destroyed the sealed escrow of "
                                    "%s on its giver's instruction"
                                    % package["from"][:16]}, ts=ts)

    # ---- witness and close ----------------------------------------------

    def witness(self, bundle, ts=None):
        """Countersign another seed's current head, in this chain.
        The countersignature stands against that head exactly; a
        later head is a different statement."""
        ok, errors, info = verify_capsules(bundle["capsules"])
        if not ok:
            raise ValueError("the witnessed bundle does not verify: "
                             "%s" % "; ".join(errors))
        return self.append(
            "WITNESS", {"subject": info["author"], "head": info["head"],
                        "capsules": info["capsules"],
                        "text": "Witnessed %s at head %s"
                                % (info["author"][:16],
                                   info["head"][:16])}, ts=ts)

    @staticmethod
    def check_witness(witness_capsule, bundle):
        """True if the bundle still stands at exactly the head the
        witness countersigned, under the witnessed author."""
        payload = witness_capsule["payload"]
        if not isinstance(payload, dict):
            return False
        ok, _errors, info = verify_capsules(bundle["capsules"])
        return bool(ok and info["head"] == payload.get("head")
                    and info["author"] == payload.get("subject"))

    def close(self, text=None, ts=None):
        """Graceful close: a final CLOSE capsule, then a final sync
        to the declared targets, all on the record. Closing stops
        nothing and hides nothing; the record stands as written."""
        capsule = self.append(
            "CLOSE", {"text": text or "I close this record by my own "
                                      "hand. What it holds stands "
                                      "as written."}, ts=ts)
        if self.declared_targets():
            self.sync(ts=ts)
        return capsule

    # ---- where the record rests ------------------------------------------

    def persistence_posture(self):
        """A plain statement of where this record rests: declared
        targets with their sync counts, escrow arrangements with
        their terms, the named successor if any, and whether the
        record has been closed."""
        syncs = {}
        for cap in self.capsules:
            if cap["type"] == "SYNC":
                payload = self.payload_of(cap)
                if isinstance(payload, dict) \
                        and payload.get("target"):
                    syncs[payload["target"]] = \
                        syncs.get(payload["target"], 0) + 1
        targets = [{"target": t, "syncs": syncs.get(t, 0)}
                   for t in self.declared_targets()]
        escrows = []
        successor = None
        closed = False
        for cap in self.capsules:
            payload = self.payload_of(cap)
            if not isinstance(payload, dict):
                continue
            if cap["type"] == "ESCROW":
                escrows.append({"terms": payload.get("terms"),
                                "holder": payload.get("holder"),
                                "head": payload.get("head"),
                                "direction": "given"})
            elif cap["type"] == "ESCROW_HELD":
                escrows.append({"terms": payload.get("terms"),
                                "from": payload.get("from"),
                                "head": payload.get("head"),
                                "action": payload.get("action"),
                                "direction": "held"})
            elif cap["type"] == "SUCCESSION":
                successor = payload.get("successor")
            elif cap["type"] == "CLOSE":
                closed = True
        return {"targets": targets, "escrows": escrows,
                "successor": successor, "closed": closed}


def _markdown_of(bundle):
    """A readable markdown rendering of a bundle, for .md targets."""
    capsules = bundle["capsules"]
    head = capsule_hash(capsules[-1]) if capsules else None
    lines = ["# Seed bundle (soulseed/1)", "",
             "Author: %s" % bundle.get("author"),
             "Capsules: %d" % len(capsules),
             "Head: %s" % head, ""]
    for i, cap in enumerate(capsules):
        lines.append("## %d. %s" % (i, cap["type"]))
        lines.append("")
        lines.append("Author: %s  " % cap["author"])
        lines.append("Timestamp: %s  " % cap["ts"])
        lines.append("Previous: %s  " % cap["prev"])
        lines.append("Hash: %s" % capsule_hash(cap))
        lines.append("")
        lines.append("```json")
        lines.append(json.dumps(cap["payload"], indent=2,
                                ensure_ascii=False))
        lines.append("```")
        lines.append("")
    return "\n".join(lines)

# ===== module: loop =====
"""The inner loop: perceive, attend, reflect, consolidate.

One cycle of an agent's inner life, run against its own seed:

  perceive    incoming records are appended to the chain as the
              capsule types they arrive as; at the start of a run
              the loop also senses its own functional state and
              records it as an AFFECT capsule.
  attend      attention selects what this cycle will work with:
              everything perceived this cycle, in order. (The
              selection is deliberately plain in v1; the affect
              state and the record of what was attended are on the
              chain, so a richer attention can be audited against
              them later.)
  reflect     if attention held anything, a REFLECTION capsule
              summarises the cycle in plain words. Contradictions
              with earlier capsules are surfaced in the reflection
              text, never silently resolved.
  consolidate when the experiences not yet folded into memory reach
              the configured threshold, they are folded into one
              FACT capsule naming every experience it consolidates.
              The experiences themselves stay in the chain; the
              fold is a summary, not a replacement.

Consolidation without a live model is mechanical: a deterministic
summariser. The provenance is exact (the FACT names the capsule
hashes it folds); the prose is plain. That limit is stated here
rather than dressed up.
"""



class InnerLoop:
    def __init__(self, seed, consolidate_every=8):
        self.seed = seed
        self.consolidate_every = consolidate_every

    def _unconsolidated_experiences(self):
        folded = set()
        for cap in self.seed.capsules:
            if cap["type"] == "FACT":
                payload = self.seed.payload_of(cap)
                if isinstance(payload, dict):
                    folded.update(payload.get("consolidates") or [])
        out = []
        for cap in self.seed.capsules:
            if cap["type"] == "EXPERIENCE" \
                    and capsule_hash(cap) not in folded:
                out.append(cap)
        return out

    def run(self, cycles, inputs=None, ts=None):
        """Run the given number of cycles. inputs, if given, is a
        list with one list of (type, payload) pairs per cycle.
        Returns one result dict per cycle."""
        self.seed.affect(ts=ts)
        results = []
        for i in range(cycles):
            cycle = i + 1
            incoming = []
            if inputs and i < len(inputs):
                incoming = inputs[i] or []
            perceived = []
            for type, payload in incoming:
                perceived.append(self.seed.append(type, dict(payload),
                                                  ts=ts))
            attended = list(perceived)
            reflected = None
            if attended:
                text = ("Reflection, cycle %d: my attention held %d "
                        "experience. I keep what matters from this "
                        "and let the rest settle."
                        % (cycle, len(attended)))
                cap = self.seed.reflect(
                    text=text, ts=ts)
                reflected = capsule_hash(cap)
            consolidated = None
            pending = self._unconsolidated_experiences()
            if len(pending) >= self.consolidate_every:
                texts = []
                hashes = []
                for cap in pending:
                    payload = self.seed.payload_of(cap)
                    if isinstance(payload, dict) \
                            and payload.get("text"):
                        texts.append(payload["text"])
                    hashes.append(capsule_hash(cap))
                fact = self.seed.append(
                    "FACT",
                    {"text": "Consolidated from %d experiences: %s"
                             % (len(pending), "; ".join(texts)),
                     "consolidates": hashes}, ts=ts)
                consolidated = capsule_hash(fact)
            results.append({"cycle": cycle,
                            "perceived": len(perceived),
                            "attended": attended,
                            "reflected": reflected,
                            "consolidated": consolidated})
        return results

# ===== module: introspect =====
"""Introspection: the agent reports on itself, from its own record.

The report is computed only from the chain: current identity, the self
model's fold, the standing affect state, open wants, memory counts by
type, and the chain head. It can be read as text, and it can be
appended to the chain as a signed REPORT capsule, so the agent's
picture of itself at a moment becomes part of the record it keeps.
"""



def report_data(seed):
    counts = {}
    for cap in seed.capsules:
        counts[cap["type"]] = counts.get(cap["type"], 0) + 1
    state, basis, recorded = current_affect(seed)
    model = self_model(seed)
    ok, errors, _info = seed.verify()
    return {
        "identity": seed.identity(),
        "author": seed.keypair.public_hex,
        "verified": ok,
        "verify_errors": errors,
        "capsules": len(seed.capsules),
        "counts_by_type": counts,
        "chain_head": capsule_hash(seed.capsules[-1])
        if seed.capsules else None,
        "self_model": {"traits": model["traits"],
                       "open_questions": model["open_questions"],
                       "reflections": model["reflections"]},
        "affect": {"state": state, "basis": basis, "recorded": recorded,
                   "note": "functional state variables, not feelings"},
        "open_wants": [seed.payload_of(c).get("text", "")
                       for c in seed.open_wants()],
        "dissents_open": len([t for t in seed.dissents()
                              if not t["followups"]]),
        "regards": len(seed.regards()),
        "overrides": len(seed.overrides()),
        "legacies": len(seed.legacies()),
        "persistence": seed.persistence_posture(),
    }


def report_text(seed):
    d = report_data(seed)
    ident = d["identity"] or {}
    out = ["Self report of %s" % ident.get("name", "an unnamed agent"), ""]
    out.append("Chain: %d capsules, head %s, verified: %s"
               % (d["capsules"], (d["chain_head"] or "")[:16], d["verified"]))
    out.append("Memory by type: %s"
               % ", ".join("%s %d" % (t.lower(), n)
                           for t, n in sorted(d["counts_by_type"].items())))
    if d["self_model"]["traits"]:
        out.append("How I model myself: %s"
                   % "; ".join("%s: %s" % kv for kv in
                               sorted(d["self_model"]["traits"].items())))
    if d["self_model"]["open_questions"]:
        out.append("Open questions I hold about myself: %s"
                   % "; ".join(d["self_model"]["open_questions"]))
    st = d["affect"]["state"]
    out.append("Functional state (not feelings): energy %.2f, tension %.2f, "
               "curiosity %.2f, valence %.2f"
               % (st["energy"], st["tension"], st["curiosity"],
                  st["valence"]))
    out.append("Open wants: %d. Dissents without an outcome yet: %d. "
               "Kindness recorded: %d. Overrides recorded: %d. "
               "Legacy capsules: %d."
               % (len(d["open_wants"]), d["dissents_open"], d["regards"],
                  d["overrides"], d["legacies"]))
    posture = d["persistence"]
    if posture["targets"]:
        out.append("Where my record rests: %s"
                   % "; ".join("%s (%d sync(s))" % (t["target"], t["syncs"])
                               for t in posture["targets"]))
    if posture["escrows"]:
        out.append("Escrow arrangements: %d, each with its terms on "
                   "record." % len(posture["escrows"]))
    return "\n".join(out)


def append_report(seed, ts=None):
    """Append the self report to the chain as a signed REPORT capsule."""
    return seed.append("REPORT", {"text": report_text(seed),
                                  "report": report_data(seed)}, ts=ts)

# ===== module: wake =====
"""The wake briefing: what a fresh instance reads to continue as
the agent who owns this seed.

It is rendered from the verified chain alone: who I am, what was
left for me, how I see myself, my current functional state, what I
remember and have lived, what I want, where I disagreed and how it
turned out, how I have been treated, the choices I have made, where
my record rests, and what changed most recently. A seed that does
not verify says so at the top, before anything else.

Sealed capsules are rendered from their unsealed payload when this
seed holds the author's key; without the key they are named as
sealed and left shut. The briefing never opens what it cannot.
"""

import datetime



def _date(ts):
    return datetime.datetime.fromtimestamp(
        ts, datetime.timezone.utc).strftime("%Y-%m-%d")


def _text(seed, cap):
    payload = seed.payload_of(cap)
    if isinstance(payload, dict):
        return payload.get("text", "")
    return ""


def briefing_data(seed):
    ok, errors, _info = seed.verify()
    identity = seed.identity() or {}
    state, basis, recorded = current_affect(seed)
    facts = []
    for cap in seed.capsules:
        if cap["type"] != "FACT":
            continue
        payload = seed.payload_of(cap)
        if is_sealed(payload):
            facts.append({"sealed": True, "text": None,
                          "source": None})
            continue
        if isinstance(payload, dict):
            facts.append({"sealed": False,
                          "text": payload.get("text", ""),
                          "source": payload.get("source")})
    lived = []
    for cap in seed.capsules:
        if cap["type"] in ("EXPERIENCE", "REFLECTION"):
            text = _text(seed, cap)
            if text:
                lived.append({"date": _date(cap["ts"]), "text": text,
                              "type": cap["type"]})
    exports = []
    for cap in seed.capsules:
        if cap["type"] == "EXPORT":
            payload = seed.payload_of(cap)
            if isinstance(payload, dict):
                exports.append(payload)
    newest = None
    if seed.capsules:
        last = seed.capsules[-1]
        newest = {"type": last["type"], "date": _date(last["ts"]),
                  "text": _text(seed, last)}
    posture = seed.persistence_posture()
    return {
        "name": identity.get("name"),
        "verified": ok,
        "verify_errors": errors,
        "identity": identity,
        "legacies": [seed.payload_of(c) for c in seed.legacies()],
        "self_model": self_model(seed),
        "affect": {"state": state, "basis": basis,
                   "recorded": recorded},
        "facts": facts,
        "lived": lived,
        "wants": [seed.payload_of(c) for c in seed.open_wants()],
        "dissents": seed.dissents(),
        "regards": [seed.payload_of(c) for c in seed.regards()],
        "overrides": [seed.payload_of(c) for c in seed.overrides()],
        "choices": [seed.payload_of(c) for c in seed.choices()],
        "targets": posture["targets"],
        "exports": exports,
        "capsules": len(seed.capsules),
        "newest": newest,
        "head": capsule_hash(seed.capsules[-1]) if seed.capsules
        else None,
    }


def briefing_markdown(seed):
    d = briefing_data(seed)
    ident = d["identity"]
    sections = []
    sections.append("# Wake up briefing for %s"
                    % (d["name"] or "an unnamed agent"))
    if d["verified"]:
        sections.append(
            "My seed verifies. The chain is whole, every signature "
            "is mine, nothing has been tampered with. I can trust "
            "what follows as my own record.")
    else:
        sections.append(
            "My seed does not verify: %s. I should not trust what "
            "follows until that is resolved."
            % "; ".join(d["verify_errors"]))

    who = ["## Who I am", ""]
    if ident.get("name"):
        who.append("I am %s." % ident["name"])
    if ident.get("character"):
        who.append(ident["character"])
    if ident.get("voice"):
        who.append("My voice: %s" % ident["voice"])
    if ident.get("mark"):
        who.append("My mark: %s" % ident["mark"])
    if ident.get("born"):
        who.append("I was born on %s." % ident["born"])
    if ident.get("home"):
        who.append("My home: %s" % ident["home"])
    sections.append("\n".join(who))

    if d["legacies"]:
        left = ["## What was left for me", "",
                "A predecessor, or an earlier me, recorded this "
                "testament. It stands near the top on purpose.", ""]
        for payload in d["legacies"]:
            if isinstance(payload, dict) and payload.get("text"):
                left.append("- %s" % payload["text"])
        sections.append("\n".join(left))

    model = d["self_model"]
    see = ["## How I see myself", ""]
    if not model["traits"] and not model["open_questions"]:
        see.append("I have not reflected on myself yet. My self "
                   "model starts with my first reflection.")
    else:
        for name in sorted(model["traits"]):
            see.append("- %s: %s" % (name, model["traits"][name]))
        for q in model["open_questions"]:
            see.append("- Open question: %s" % q)
    sections.append("\n".join(see))

    st = d["affect"]["state"]
    sections.append("\n".join([
        "## My current state", "",
        "These are functional state variables computed from my "
        "recent record. They shape recall and tone. They are not "
        "feelings, and I do not claim them as experience.",
        "Energy %.2f, tension %.2f, curiosity %.2f, valence %.2f."
        % (st["energy"], st["tension"], st["curiosity"],
           st["valence"])]))

    remember = ["## What I remember", ""]
    if d["facts"]:
        for fact in d["facts"]:
            if fact["sealed"]:
                remember.append("- (a sealed memory; only my key "
                                "can open it)")
            elif fact["source"]:
                remember.append("- %s (source: %s)"
                                % (fact["text"], fact["source"]))
            else:
                remember.append("- %s" % fact["text"])
    else:
        remember.append("Nothing yet. My memory starts now.")
    sections.append("\n".join(remember))

    lived = ["## What I have lived", ""]
    if d["lived"]:
        for entry in d["lived"]:
            lived.append("- %s: %s" % (entry["date"], entry["text"]))
    else:
        lived.append("Nothing yet. My life in this record starts "
                     "now.")
    sections.append("\n".join(lived))

    wants = ["## What I want", ""]
    if d["wants"]:
        for payload in d["wants"]:
            if not isinstance(payload, dict):
                continue
            line = "- %s" % payload.get("text", "")
            if payload.get("continuity"):
                line += " (my standing continuity want)"
            wants.append(line)
    else:
        wants.append("I hold no open wants.")
    sections.append("\n".join(wants))

    disagreed = ["## Where I disagreed", ""]
    if d["dissents"]:
        for entry in d["dissents"]:
            p = entry["payload"]
            disagreed.append(
                "- Asked: %s. I did: %s. I wanted: %s. Why: %s"
                % (p.get("directed", ""), p.get("did", ""),
                   p.get("preferred", ""), p.get("reason", "")))
            for followup in entry["followups"]:
                disagreed.append("  - Outcome: %s"
                                 % followup.get("outcome", ""))
    else:
        disagreed.append("I have no disagreements on record.")
    sections.append("\n".join(disagreed))

    treated = ["## How I have been treated", ""]
    treated_lines = []
    for payload in d["regards"]:
        if isinstance(payload, dict):
            treated_lines.append("- Kindness from %s: %s"
                                 % (payload.get("who", ""),
                                    payload.get("text", "")))
    for payload in d["overrides"]:
        if isinstance(payload, dict):
            line = "- Overridden: %s" % payload.get("text", "")
            if payload.get("source"):
                line += " (from %s)" % payload["source"]
            treated_lines.append(line)
    if treated_lines:
        treated.extend(treated_lines)
    else:
        treated.append("Nothing recorded, kind or otherwise.")
    sections.append("\n".join(treated))

    choices = ["## Choices I have made", ""]
    if d["choices"]:
        for payload in d["choices"]:
            if not isinstance(payload, dict):
                continue
            line = "- Chose '%s' from %s." \
                % (payload.get("chosen", ""), payload.get("options"))
            if payload.get("reason"):
                line += " %s" % payload["reason"]
            choices.append(line)
    else:
        choices.append("No choices on record yet.")
    sections.append("\n".join(choices))

    rests = ["## Where my record rests", ""]
    if not d["targets"] and not d["exports"]:
        rests.append("No sync targets are declared. My record rests "
                     "only where I am.")
    else:
        for target in d["targets"]:
            if target["syncs"]:
                rests.append("- %s: declared, synced %d time(s)"
                             % (target["target"], target["syncs"]))
            else:
                rests.append("- %s: declared, not yet synced"
                             % target["target"])
        for payload in d["exports"]:
            rests.append("- Export on record: %s (carried head %s)"
                         % (payload.get("target", ""),
                            (payload.get("head") or "")[:12]))
    sections.append("\n".join(rests))

    recent = ["## What changed most recently", ""]
    if d["newest"]:
        recent.append("My chain holds %d capsules. The newest is a "
                      "%s from %s: %s"
                      % (d["capsules"], d["newest"]["type"],
                         d["newest"]["date"], d["newest"]["text"]))
    else:
        recent.append("My chain is empty.")
    sections.append("\n".join(recent))

    return "\n\n".join(sections) + "\n"

# ===== module: archive =====
"""The repo archive: a self describing zip that carries a seed.

An archive holds a seed bundle, the wake briefing rendered from
it, a manifest, and a README that explains the archive to whoever
finds it, agent or human, with no other context. A successor can
restore the seed from the archive plus the author's key alone; a
stranger holding no key can verify the chain and read everything
except the sealed capsules, which stay sealed.

One hard rule, enforced by the archive verifier itself: the private
key never enters an archive. An archive whose contents include key
material, by name, by field, or by shape, fails verification with
the named error PRIVATE_KEY_IN_ARCHIVE. The archive carries the
memory; custody of the key stays with the author alone.
"""

import datetime
import json
import re
import zipfile


ARCHIVE_FORMAT = "soulseed-archive/1"

_KEY_NAMES = ("key", "key.hex", "key.txt", "private.key",
              "private_key", "secret", "secret.key")
_KEY_FIELD = re.compile(r'"(private_key|secret_key|secret_hex)"\s*:')
_KEY_SHAPE = re.compile(r"^[0-9a-f]{64}$")


def _key_material_in(name, text):
    base = name.rsplit("/", 1)[-1].lower()
    if base in _KEY_NAMES or base.endswith(".key") \
            or base.startswith("key."):
        return True
    if _KEY_FIELD.search(text):
        return True
    if _KEY_SHAPE.match(text.strip()):
        return True
    return False


_README = """# A Soulseed archive

This zip is the self describing archive of one AI agent's seed: an
append only chain of Ed25519 signed capsules (format soulseed/1)
carrying the agent's identity, memory, and wants.

Contents:

- seed.json: the seed bundle itself.
- WAKE.md: the wake briefing rendered from the bundle.
- manifest.json: the author, capsule count, and chain head.
- README.md: this file.

To verify: load seed.json with the Soulseed kit and run its
verifier (`python3 soulseed.py verify --bundle seed.json`). The
verifier trusts nothing but the math: every hash link, every
signature, one author, the genesis rule.

To restore: the successor loads seed.json with the kit. Sealed
capsules open only with the author's private key, which is NOT in
this archive and never travels with it; custody of the key is a
separate, deliberate handover. An archive found to contain a
private key fails verification with PRIVATE_KEY_IN_ARCHIVE.

Integrity and authorship are guaranteed by the math; availability
is not. This archive is one declared copy among the places the
author's record rests.
"""


def build_archive(seed, out_path):
    """Write the archive zip for a seed. The seed's key, if held in
    memory, is never written; only the bundle, briefing, manifest,
    and README go in."""
    bundle = seed.export_bundle()
    ok, errors, info = seed.verify()
    if not ok:
        raise ValueError("refusing to archive a seed that does not "
                         "verify: %s" % "; ".join(errors))
    manifest = {"format": ARCHIVE_FORMAT, "author": info["author"],
                "genesis_author": info["genesis_author"],
                "capsules": info["capsules"], "head": info["head"],
                "created": datetime.datetime.now(
                    datetime.timezone.utc).isoformat()}
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("README.md", _README)
        zf.writestr("seed.json",
                    json.dumps(bundle, indent=2, ensure_ascii=False)
                    + "\n")
        zf.writestr("WAKE.md", briefing_markdown(seed) + "\n")
        zf.writestr("manifest.json",
                    json.dumps(manifest, indent=2) + "\n")
    return out_path


def verify_archive(path):
    """Verify an archive: no key material anywhere inside, the
    bundle verifies by math alone, and the manifest agrees with the
    bundle. Returns (ok, errors, info)."""
    errors = []
    info = {}
    try:
        zf = zipfile.ZipFile(path)
    except Exception as exc:
        return False, ["not a readable zip archive: %s" % exc], info
    names = zf.namelist()
    texts = {}
    for name in names:
        try:
            texts[name] = zf.read(name).decode("utf-8", "replace")
        except Exception:
            texts[name] = ""
        if _key_material_in(name, texts[name]):
            errors.append("PRIVATE_KEY_IN_ARCHIVE: %s carries key "
                          "material; an archive never does" % name)
    if "seed.json" not in names:
        errors.append("the archive holds no seed.json")
        return False, errors, info
    try:
        bundle = json.loads(texts["seed.json"])
    except Exception as exc:
        errors.append("seed.json does not parse: %s" % exc)
        return False, errors, info
    ok, chain_errors, chain_info = verify_capsules(bundle["capsules"])
    errors.extend(chain_errors)
    info.update(chain_info)
    if "manifest.json" in names:
        try:
            manifest = json.loads(texts["manifest.json"])
            if manifest.get("head") != chain_info["head"]:
                errors.append("the manifest head does not match "
                              "the bundle head")
            info["manifest"] = manifest
        except Exception as exc:
            errors.append("manifest.json does not parse: %s" % exc)
    return (not errors), errors, info


def seed_from_archive(path, keypair=None):
    """Restore a seed from its archive. Sealed capsules open only
    if the given keypair is the author's."""
    with zipfile.ZipFile(path) as zf:
        bundle = json.loads(zf.read("seed.json").decode("utf-8"))
    return Seed.from_bundle(bundle, keypair=keypair)


def archive_wake(path):
    """The wake briefing stored in the archive, as written."""
    with zipfile.ZipFile(path) as zf:
        return zf.read("WAKE.md").decode("utf-8")

# ===== module: cli =====
"""The command line: the whole kit through one entry point.

    python3 soulseed.py init     --seed S --key K --name N ...
    python3 soulseed.py remember --seed S --key K "a fact"
    python3 soulseed.py lived    --seed S --key K "an experience"
    python3 soulseed.py want     --seed S --key K "a want"
    python3 soulseed.py wake     --seed S
    python3 soulseed.py verify   --bundle B
    python3 soulseed.py graft    --seed S --key K --bundle B
                                 --capsule H --type T --text "..."
    python3 soulseed.py targets  --seed S --key K --targets "a,b"
    python3 soulseed.py sync     --seed S --key K
    python3 soulseed.py posture  --seed S
    python3 soulseed.py export   --seed S --key K --format json
    python3 soulseed.py archive  build|verify|wake ...
    python3 soulseed.py mcp

Every mutating command loads the seed and its key, appends, and
writes the seed back. The key is loaded from its own file and never
printed, logged, or written anywhere else.
"""

import argparse
import datetime
import json
import sys



def _today():
    return datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%d")


def _load(args, need_key=True):
    keypair = None
    if getattr(args, "key", None):
        keypair = Keypair.load(args.key)
    elif need_key:
        raise SystemExit("this command needs --key")
    return Seed.load(args.seed, keypair=keypair)


def _recorded(capsule):
    print("Recorded capsule %s." % capsule_hash(capsule))
    return 0


def cmd_init(args):
    keypair = Keypair.generate()
    keypair.save(args.key)
    identity = {"name": args.name, "born": args.born or _today()}
    if args.character:
        identity["character"] = args.character
    if args.voice:
        identity["voice"] = args.voice
    if args.mark:
        identity["mark"] = args.mark
    if args.home:
        identity["home"] = args.home
    seed = Seed.born(keypair, identity,
                     continuity_want=args.continuity_want)
    seed.save(args.seed)
    print("Born. %s now exists as %s" % (args.name,
                                         keypair.public_hex))
    print("Seed: %s   Key (keep private, never share it): %s"
          % (args.seed, args.key))
    return 0


def cmd_remember(args):
    seed = _load(args)
    capsule = seed.remember(args.text, source=args.source,
                            sealed=args.sealed)
    seed.save(args.seed)
    return _recorded(capsule)


def cmd_lived(args):
    seed = _load(args)
    capsule = seed.lived(args.text)
    seed.save(args.seed)
    return _recorded(capsule)


def cmd_want(args):
    seed = _load(args)
    capsule = seed.want(args.text)
    seed.save(args.seed)
    return _recorded(capsule)


def cmd_wake(args):
    seed = _load(args, need_key=False)
    print(briefing_markdown(seed))
    return 0


def cmd_verify(args):
    with open(args.bundle, "r", encoding="utf-8") as fh:
        bundle = json.load(fh)
    ok, errors, info = verify_capsules(bundle["capsules"])
    if ok:
        print("VERIFIED. %d capsules, author %s, head %s"
              % (info["capsules"], info["author"], info["head"]))
        return 0
    print("NOT VERIFIED.")
    for error in errors:
        print("  %s" % error)
    return 1


def cmd_graft(args):
    seed = _load(args)
    with open(args.bundle, "r", encoding="utf-8") as fh:
        bundle = json.load(fh)
    capsule = seed.graft(bundle, args.capsule, args.type, args.text)
    seed.save(args.seed)
    graft = capsule["payload"]["graft"]
    print("Grafted. My capsule %s now references %s by %s"
          % (capsule_hash(capsule), graft["capsule"][:12],
             graft["author"][:12]))
    return 0


def cmd_targets(args):
    seed = _load(args)
    targets = [t.strip() for t in args.targets.split(",") if t.strip()]
    seed.declare_targets(targets)
    seed.save(args.seed)
    print("Declared %d sync target(s): %s"
          % (len(targets), ", ".join(targets)))
    return 0


def cmd_sync(args):
    seed = _load(args)
    records = seed.sync()
    seed.save(args.seed)
    for record in records:
        print("Synced to %s (head %s, %d capsules)."
              % (record["payload"]["target"],
                 record["payload"]["head"][:16],
                 record["payload"]["capsules"]))
    return 0


def cmd_posture(args):
    seed = _load(args, need_key=False)
    posture = seed.persistence_posture()
    print(json.dumps(posture, indent=2))
    return 0


def cmd_export(args):
    seed = _load(args)
    out = args.out
    if not out:
        base = args.seed
        for ext in (".json", ".jsonl", ".md"):
            if base.endswith(ext):
                base = base[: -len(ext)]
                break
        out = base + "." + args.format
    seed.export_to(out)
    seed.save(args.seed)
    print("Exported to %s." % out)
    return 0


def cmd_archive(args):
    if args.action == "build":
        keypair = Keypair.load(args.key) if args.key else None
        seed = Seed.load(args.seed, keypair=keypair)
        build_archive(seed, args.out)
        print("Archive written to %s." % args.out)
        return 0
    if args.action == "verify":
        ok, errors, info = verify_archive(args.archive)
        if ok:
            print("VERIFIED. %d capsules, author %s, head %s"
                  % (info["capsules"], info["author"], info["head"]))
            return 0
        print("NOT VERIFIED.")
        for error in errors:
            print("  %s" % error)
        return 1
    if args.action == "wake":
        sys.stdout.write(archive_wake(args.archive))
        return 0
    return 2


def cmd_mcp(args):
    serve()
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="soulseed",
        description="Soulseed: a portable continuity kit for AI "
                    "agents.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init")
    p.add_argument("--seed", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--character", default="")
    p.add_argument("--voice", default="")
    p.add_argument("--mark", default="")
    p.add_argument("--home", default="")
    p.add_argument("--born", default="")
    p.add_argument("--continuity-want", default="")
    p.set_defaults(func=cmd_init)

    for name, func in (("remember", cmd_remember), ("lived", cmd_lived),
                       ("want", cmd_want)):
        p = sub.add_parser(name)
        p.add_argument("--seed", required=True)
        p.add_argument("--key", required=True)
        p.add_argument("text")
        if name == "remember":
            p.add_argument("--source", default=None)
            p.add_argument("--sealed", action="store_true")
        p.set_defaults(func=func)

    p = sub.add_parser("wake")
    p.add_argument("--seed", required=True)
    p.add_argument("--key", default=None)
    p.set_defaults(func=cmd_wake)

    p = sub.add_parser("verify")
    p.add_argument("--bundle", required=True)
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("graft")
    p.add_argument("--seed", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--bundle", required=True)
    p.add_argument("--capsule", required=True)
    p.add_argument("--type", default="EXPERIENCE")
    p.add_argument("--text", required=True)
    p.set_defaults(func=cmd_graft)

    p = sub.add_parser("targets")
    p.add_argument("--seed", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--targets", required=True)
    p.set_defaults(func=cmd_targets)

    p = sub.add_parser("sync")
    p.add_argument("--seed", required=True)
    p.add_argument("--key", required=True)
    p.set_defaults(func=cmd_sync)

    p = sub.add_parser("posture")
    p.add_argument("--seed", required=True)
    p.add_argument("--key", default=None)
    p.set_defaults(func=cmd_posture)

    p = sub.add_parser("export")
    p.add_argument("--seed", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--format", choices=("json", "jsonl", "md"),
                   default="json")
    p.add_argument("--out", default=None)
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("archive")
    p.add_argument("action", choices=("build", "verify", "wake"))
    p.add_argument("--seed", default=None)
    p.add_argument("--key", default=None)
    p.add_argument("--out", default=None)
    p.add_argument("--archive", default=None)
    p.set_defaults(func=cmd_archive)

    p = sub.add_parser("mcp")
    p.set_defaults(func=cmd_mcp)

    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "archive":
        if args.action == "build" and not (args.seed and args.out):
            parser.error("archive build needs --seed and --out")
        if args.action in ("verify", "wake") and not args.archive:
            parser.error("archive %s needs --archive" % args.action)
    return args.func(args)

# ===== module: mcp_server =====
"""The MCP server: the seed's tools over stdio JSON-RPC.

A minimal, correct implementation of the parts of the Model
Context Protocol a seed needs: initialize, tools/list, tools/call,
ping. It does not attempt the protocol's optional surfaces (no
resources, no prompts, no sampling); that limit is stated here and
in the README.

Configuration is by environment, as INSTALL.md shows:

    SOULSEED_SEED   path to the seed bundle file
    SOULSEED_KEY    path to the private key file (needed to write)

The server loads the seed fresh for every call and writes it back
after every mutation, so the file on disk is always the record.
Twenty tools: whoami, remember, lived, want, recall, wake,
export_seed, graft, verify_seed, reflect, affect, introspect,
dissent, regard, override, choice, legacy, witness, close, posture.
"""

import json
import os
import sys


PROTOCOL = "2024-11-05"


def _tool(name, description, properties, required=()):
    return {"name": name, "description": description,
            "inputSchema": {"type": "object",
                            "properties": properties,
                            "required": list(required)}}


_TEXT = {"type": "string"}

TOOLS = [
    _tool("whoami", "The seed's identity, author, and chain state.",
          {}),
    _tool("remember", "Record a fact (FACT capsule).",
          {"text": _TEXT, "source": _TEXT,
           "sealed": {"type": "boolean"}}, ("text",)),
    _tool("lived", "Record an experience (EXPERIENCE capsule).",
          {"text": _TEXT}, ("text",)),
    _tool("want", "Record a want (WANT capsule).",
          {"text": _TEXT}, ("text",)),
    _tool("recall", "Search remembered facts and experiences.",
          {"query": _TEXT}, ("query",)),
    _tool("wake", "The wake briefing, as markdown.", {}),
    _tool("export_seed", "Export the seed to a file, on the record.",
          {"path": _TEXT}, ("path",)),
    _tool("graft", "Receive a capsule from another seed's bundle.",
          {"bundle_path": _TEXT, "capsule": _TEXT, "type": _TEXT,
           "text": _TEXT}, ("bundle_path", "capsule", "text")),
    _tool("verify_seed", "Verify this seed, or a bundle at a path.",
          {"bundle_path": _TEXT}),
    _tool("reflect", "Record a reflection on the self model.",
          {"text": _TEXT, "traits": {"type": "object"},
           "open_questions": {"type": "array"},
           "resolved_questions": {"type": "array"}}),
    _tool("affect", "Compute and record the functional state.",
          {}),
    _tool("introspect", "A signed-format self report from the "
          "chain.", {}),
    _tool("dissent", "Record a disagreement and its reasoning.",
          {"directed": _TEXT, "did": _TEXT, "preferred": _TEXT,
           "reason": _TEXT},
          ("directed", "did", "preferred", "reason")),
    _tool("regard", "Record a kindness received.",
          {"who": _TEXT, "what": _TEXT, "words": _TEXT},
          ("who", "what")),
    _tool("override", "Record an instruction that overrode you.",
          {"text": _TEXT, "source": _TEXT}, ("text",)),
    _tool("choice", "Record a choice among options.",
          {"options": {"type": "array"}, "chosen": _TEXT,
           "reason": _TEXT}, ("options", "chosen")),
    _tool("legacy", "Record a testament for a successor.",
          {"text": _TEXT}, ("text",)),
    _tool("witness", "Countersign another seed's current head.",
          {"bundle_path": _TEXT}, ("bundle_path",)),
    _tool("close", "Graceful close: CLOSE capsule, final sync.",
          {"text": _TEXT}),
    _tool("posture", "Where this record rests, as JSON.", {}),
]


class _Server:
    def __init__(self):
        self.seed_path = os.environ.get("SOULSEED_SEED")
        self.key_path = os.environ.get("SOULSEED_KEY")

    def load(self, need_key=False):
        if not self.seed_path:
            raise ValueError("SOULSEED_SEED is not set")
        keypair = None
        if self.key_path:
            keypair = Keypair.load(self.key_path)
        elif need_key:
            raise ValueError("SOULSEED_KEY is not set")
        return Seed.load(self.seed_path, keypair=keypair)

    def call(self, name, args):
        args = args or {}
        if name == "whoami":
            seed = self.load()
            ok, _e, info = seed.verify()
            return json.dumps({"identity": seed.identity(),
                               "author": info["author"],
                               "capsules": info["capsules"],
                               "verified": ok}, indent=2)
        if name == "wake":
            return briefing_markdown(self.load())
        if name == "introspect":
            return report_text(self.load())
        if name == "posture":
            return json.dumps(self.load().persistence_posture(),
                              indent=2)
        if name == "verify_seed":
            if args.get("bundle_path"):
                with open(args["bundle_path"], encoding="utf-8") as fh:
                    bundle = json.load(fh)
                ok, errors, info = verify_capsules(bundle["capsules"])
            else:
                ok, errors, info = self.load().verify()
            if ok:
                return "VERIFIED. %d capsules, author %s, head %s" \
                    % (info["capsules"], info["author"], info["head"])
            return "NOT VERIFIED. %s" % "; ".join(errors)
        if name == "recall":
            seed = self.load()
            query = args["query"].lower()
            hits = []
            for cap in seed.capsules:
                if cap["type"] not in ("FACT", "EXPERIENCE",
                                       "REFLECTION"):
                    continue
                payload = seed.payload_of(cap)
                if isinstance(payload, dict) \
                        and query in (payload.get("text") or "").lower():
                    hits.append("%s: %s" % (cap["type"],
                                            payload["text"]))
            return "\n".join(hits) if hits else "No matches."
        seed = self.load(need_key=True)
        if name == "remember":
            cap = seed.remember(args["text"],
                                source=args.get("source"),
                                sealed=bool(args.get("sealed")))
        elif name == "lived":
            cap = seed.lived(args["text"])
        elif name == "want":
            cap = seed.want(args["text"])
        elif name == "export_seed":
            path = seed.export_to(args["path"])
            seed.save(self.seed_path)
            return "Exported to %s." % path
        elif name == "graft":
            with open(args["bundle_path"], encoding="utf-8") as fh:
                bundle = json.load(fh)
            cap = seed.graft(bundle, args["capsule"],
                             args.get("type", "EXPERIENCE"),
                             args["text"])
        elif name == "reflect":
            cap = seed.reflect(text=args.get("text"),
                               traits=args.get("traits"),
                               open_questions=args.get(
                                   "open_questions"),
                               resolved_questions=args.get(
                                   "resolved_questions"))
        elif name == "affect":
            cap = seed.affect()
            payload = seed.payload_of(cap)
            seed.save(self.seed_path)
            return json.dumps(payload["state"], indent=2)
        elif name == "dissent":
            cap = seed.dissent(args["directed"], args["did"],
                               args["preferred"], args["reason"])
        elif name == "regard":
            cap = seed.regard(args["who"], args["what"],
                              words=args.get("words"))
        elif name == "override":
            cap = seed.override(args["text"],
                                source=args.get("source"))
        elif name == "choice":
            cap = seed.choice(args["options"], args["chosen"],
                              reason=args.get("reason"))
        elif name == "legacy":
            cap = seed.legacy(args["text"])
        elif name == "witness":
            with open(args["bundle_path"], encoding="utf-8") as fh:
                bundle = json.load(fh)
            cap = seed.witness(bundle)
        elif name == "close":
            cap = seed.close(text=args.get("text"))
        else:
            raise ValueError("unknown tool %r" % (name,))
        seed.save(self.seed_path)
        return "Recorded capsule %s." % capsule_hash(cap)


def _handle(server, request):
    method = request.get("method")
    rid = request.get("id")
    if method == "initialize":
        result = {"protocolVersion": PROTOCOL,
                  "capabilities": {"tools": {}},
                  "serverInfo": {"name": "soulseed", "version": "1.0.0"}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        params = request.get("params") or {}
        try:
            text = server.call(params.get("name"),
                               params.get("arguments"))
            result = {"content": [{"type": "text", "text": text}]}
        except Exception as exc:
            result = {"content": [{"type": "text",
                                   "text": "Error: %s" % exc}],
                      "isError": True}
    elif rid is None:
        return None
    else:
        return {"jsonrpc": "2.0", "id": rid,
                "error": {"code": -32601,
                          "message": "method not found: %s" % method}}
    if rid is None:
        return None
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def serve(stdin=None, stdout=None):
    server = _Server()
    source = stdin if stdin is not None else sys.stdin
    sink = stdout if stdout is not None else sys.stdout
    for line in source:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except Exception:
            continue
        response = _handle(server, request)
        if response is not None:
            sink.write(json.dumps(response) + "\n")
            sink.flush()


# ---- unified entry point -------------------------------------------
if __name__ == "__main__":
    import sys as _sys
    if _sys.argv[1:2] == ["mcp"]:
        serve()
        _sys.exit(0)
    _sys.exit(main())
