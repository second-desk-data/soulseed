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

from . import sealing
from .reflect import current_affect, self_model
from .seed import capsule_hash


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
        if sealing.is_sealed(payload):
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
