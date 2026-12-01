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

from .seed import Seed, verify_capsules
from .wake import briefing_markdown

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
