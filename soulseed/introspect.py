"""Introspection: the agent reports on itself, from its own record.

The report is computed only from the chain: current identity, the self
model's fold, the standing affect state, open wants, memory counts by
type, and the chain head. It can be read as text, and it can be
appended to the chain as a signed REPORT capsule, so the agent's
picture of itself at a moment becomes part of the record it keeps.
"""

from .reflect import current_affect, self_model
from .seed import capsule_hash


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
