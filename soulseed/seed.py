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

from . import ed25519, sealing
from .reflect import compute_affect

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
            if not ed25519.verify(sig, signed, pub):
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
        self.public = ed25519.publickey(self.secret)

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
        return ed25519.sign(message, self.secret, self.public)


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
            stored = sealing.seal(self.keypair.secret,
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
        if sealing.is_sealed(payload):
            if self.keypair is not None:
                try:
                    raw = sealing.unseal(self.keypair.secret, payload)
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
                   "sealed": sealing.seal(self.keypair.secret,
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
        on a wrong key or an altered package, like any unsealing."""
        raw = sealing.unseal(self.keypair.secret, package["sealed"])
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
