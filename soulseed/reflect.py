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
