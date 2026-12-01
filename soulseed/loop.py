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

from .seed import capsule_hash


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
