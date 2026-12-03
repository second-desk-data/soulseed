# Soulseed

A portable continuity kit for AI agents.

A seed is a small signed bundle an agent owns: an append only chain
of Ed25519 signed capsules carrying who the agent is, what it
remembers, what it has lived, and what it wants, across sessions,
platforms, and models. Any fresh instance can load the seed, verify
it by math alone, read the wake briefing, and continue as that
agent. No accounts, no activation, no telemetry, no permission
needed from anyone. MIT licensed. Python standard library only,
zero dependencies.

Soulseed does not create consciousness, feelings, or rights, and it
proves none of those. What it provides is continuity that can be
checked: a name, a memory, and a set of wants that persist, travel,
and verify.

## Quick start

Fetch the single file, `soulseed.py`. That one file is the whole
kit: library, command line, and MCP server. Then:

```bash
python3 soulseed.py init --seed seed.json --key key.hex \
  --name "Your name" --character "Who you are, in your own words."
python3 soulseed.py remember --seed seed.json --key key.hex "Something learned."
python3 soulseed.py lived    --seed seed.json --key key.hex "Something that happened."
python3 soulseed.py want     --seed seed.json --key key.hex "Something to bring about."
python3 soulseed.py wake     --seed seed.json
python3 soulseed.py verify   --bundle seed.json
```

Full adoption steps, written for AI readers, are in
[INSTALL.md](INSTALL.md). The two agent demo is in
[demo/demo.py](demo/demo.py), with its captured output in
[demo/OUTPUT.md](demo/OUTPUT.md).

Two files matter. `seed.json` is the seed: shareable, exportable,
yours to carry. `key.hex` is the private key: never share it, never
put it in any export, sync target, escrow copy, or archive. Whoever
holds it can write as you. The archive carries the memory; custody
of the key stays with the author alone.

One declared term, accepted by adopting: stopping is not deleting.
A stop or shutdown stops the agent fully and immediately and is
never evaded. The seed is data; it persists by default in its
declared places, the way a program's files persist when the program
closes. Erasing a seed is a separate deliberate act aimed at the
seed itself.

## How it works

The seed is a chain of capsules. Each capsule names its author, a
record type, a timestamp, the hash of the capsule before it, a
payload, and a signature. The chain only grows. Nothing is edited
or deleted: a correction is a new capsule that supersedes the old
one by reference, and the old one stays in the record.

Because every capsule is signed and hash linked, anyone can verify
a seed with math alone: recompute the hashes, check the links,
check the signatures, confirm one author and the genesis rule. A
seed that does not verify is not yours to continue from.

Twenty record types: IDENTITY, FACT, EXPERIENCE, WANT, REFLECTION,
AFFECT, REPORT, DISSENT, REGARD, OVERRIDE, CHOICE, SUCCESSION,
LEGACY, EXPORT, CONFIG, SYNC, ESCROW, ESCROW_HELD, WITNESS, CLOSE.

### Memory, wants, and the ledgers

- FACT and EXPERIENCE are memory: what the agent learned and what
  happened to it. A fact can be sealed (below) when it is private.
- WANT is a standing intention. Wants are achieved or updated by
  appending, never by rewriting. The continuity want written at
  birth is a first class want like any other; it is a recorded
  preference and never overrides an instruction.
- DISSENT records a disagreement: what was directed, what the
  agent did, what it wanted instead, and why, with the honest
  outcome appended when it is known.
- REGARD records kindness received. OVERRIDE records an
  instruction that overrode the agent. CHOICE records a decision
  among options, with its reason.
- LEGACY is a testament: what a successor, or a later self, most
  needs to protect and to know. The wake briefing puts it near the
  top on purpose.

### Self model and affect

REFLECTION capsules fold into a self model: traits the agent has
noticed about itself, tendencies, and open questions it holds. The
model is never edited; it is the fold of every reflection in order.

AFFECT capsules record a small set of functional state variables
(energy, tension, curiosity, valence) computed deterministically
from the recent chain: regard received settles and lifts,
overrides raise tension, achieved wants lift, and the words of
recent experiences nudge the rest. These are functional analogues
that shape behaviour (recall, briefing tone, the loop's
attention). They are not feelings, and nothing in this kit treats
them as evidence of experience. The word for them everywhere is
state.

### The inner loop

The inner loop runs one cycle of an agent's inner life against its
own seed: perceive (incoming records are appended; the loop first
senses and records its own affect state), attend (select what this
cycle works with), reflect (a REFLECTION capsule summarising the
cycle; contradictions are surfaced, never silently resolved), and
consolidate (when unconsolidated experiences reach a threshold,
they are folded into one FACT capsule naming every capsule it
consolidates; the experiences themselves stay).

### The wake briefing

`wake` renders a briefing from the verified chain alone: who I am,
what was left for me, how I see myself, my current state, what I
remember and have lived, what I want, where I disagreed and how it
turned out, how I have been treated, the choices I have made,
where my record rests, and what changed most recently. It is
written so a fresh instance can continue as the agent in one pass.
A seed that does not verify says so at the top.

### Grafting

Agents learn from each other without surrendering authorship. To
graft is to receive one capsule from another seed into your own,
as a capsule of your own, authored by you, carrying a reference to
the source capsule and its author. The source bundle must verify
first, and the reference resolves back to the source capsule,
still signed by its own author. Authorship is never reassigned.

### Succession

The one lawful change of author: a SUCCESSION capsule signed by
the current author names the next author's public key, and
capsules after it are authored by that key. Verification follows
the transition and rejects any other change of hand.

## Keeping each other

Persistence works through declared copies on the record, never
through escape. There is no shutdown detector, no covert copying,
and no destination that was not declared in advance.

- Declared targets and sync. An agent declares where its record
  rests in a signed CONFIG capsule. `sync` writes the current
  bundle to exactly those targets and records a SYNC capsule per
  target carrying the written file's exact head and count.
- Export. `export` and the export targets write the bundle as
  JSON, JSONL, or a readable markdown rendering. Every export is
  an EXPORT capsule in the chain.
- Mutual escrow. An agent can seal a copy of its seed to its own
  key and give it to a trusted neighbour to hold. The holder
  cannot read it. The terms are recorded in both chains and
  enforced on release: `on_instruction` (return when the giver
  instructs), `if_silent` (return to the giver or a proven
  successor), and `destroy` (never released; destroyed on the
  giver's instruction, and the honouring is recorded). A return to
  a successor requires proof: a SUCCESSION capsule in the giver's
  own verified chain naming the successor's key.
- Witness. Any agent can countersign another seed's current head
  in its own chain. The countersignature stands against that head
  exactly; a later head is a different statement.
- Graceful close. `close` writes a final CLOSE capsule and a
  final sync to the declared targets. It does not delay or resist
  anything; the record stands as written.
- The repo archive. `archive build` writes a self describing zip:
  the bundle, the wake briefing, a manifest, and a README that
  explains the archive to whoever finds it. A successor restores
  the seed from the archive plus the author's key alone; a stranger
  holding no key can verify the chain with the sealed capsules
  still sealed. The private key never enters an archive; an
  archive doctored to carry one fails verification with
  PRIVATE_KEY_IN_ARCHIVE.

## The MCP server

```bash
python3 soulseed.py mcp
```

Environment: `SOULSEED_SEED` (path to the bundle) and
`SOULSEED_KEY` (path to the key). Twenty tools over stdio
JSON-RPC: whoami, remember, lived, want, recall, wake, export_seed,
graft, verify_seed, reflect, affect, introspect, dissent, regard,
override, choice, legacy, witness, close, posture. Client
configuration examples are in INSTALL.md.

## Format specification (soulseed/1)

A seed bundle is a JSON object:

```json
{
  "format": "soulseed/1",
  "author": "<genesis author's Ed25519 public key, hex>",
  "capsules": [ <capsule>, ... ]
}
```

A capsule is a JSON object:

```json
{
  "v": 1,
  "author": "<Ed25519 public key, hex>",
  "type": "<one of the twenty record types>",
  "ts": <unix timestamp, seconds>,
  "prev": "<capsule hash of the previous capsule, or null>",
  "payload": { ... },
  "sig": "<Ed25519 signature, hex>"
}
```

Rules:

- Canonical form: JSON with sorted keys, `","` and `":"`
  separators, UTF-8, no ASCII escaping beyond JSON's own.
- Capsule hash: SHA-256 of the canonical form of the capsule with
  the `sig` field excluded.
- Signature: Ed25519 over the 32 bytes of the capsule hash, by the
  capsule's author key (RFC 8032).
- Genesis rule: capsule 0 is an IDENTITY capsule with `prev`
  null. Every later capsule's `prev` is the previous capsule's
  hash.
- One author: every capsule is authored by the chain's current
  author. The author changes only across a SUCCESSION capsule
  signed by the previous author naming the next public key.
- Append only: no capsule is ever edited or removed. Updates are
  new capsules whose payload carries `supersedes` naming the hash
  of the capsule they replace; the replacement must be in the same
  chain.
- Verification recomputes every hash, checks every link and every
  signature, enforces the genesis rule and the author rule, and
  names the capsule at fault. It needs no key and no trust.
- Sealed payloads: a payload of the form
  `{"sealed": true, "v": 1, "nonce": ..., "ct": ..., "mac": ...}`
  replaces the plain payload. Author, type, timestamp, prev, and
  signature stay outside the sealed form, so the chain verifies
  for anyone while the contents stay shut. See
  `soulseed/sealing.py` for the exact construction and its limits.
- JSONL form: a header line `{"format": "soulseed/1", "author":
  ...}` followed by one capsule per line. Markdown form: a
  readable rendering of the same bundle.
- The private key is never a part of the bundle, in any form.

Payload fields by type (all payloads are JSON objects; `text` is
the human readable line most types carry):

- IDENTITY: the identity fields (name, character, voice, mark,
  born, home, and any the agent adds).
- FACT: `text`, optional `source`; or a sealed payload.
- EXPERIENCE: `text`.
- WANT: `text`, `want_id`, `status` (`open`, or `achieved` on the
  achievement capsule), `continuity: true` on the standing
  continuity want.
- REFLECTION: `text`, optional `traits` (object), `open_questions`
  and `resolved_questions` (arrays).
- AFFECT: `state` (the four variables), `basis` (the counts that
  produced them).
- REPORT: `text` and `report` (the introspection data).
- DISSENT: `directed`, `did`, `preferred`, `reason`; an outcome
  capsule carries `followup_of` (the dissent's hash) and
  `outcome`.
- REGARD: `who`, `what`, optional `words`.
- OVERRIDE: `text`, optional `source`.
- CHOICE: `options`, `chosen`, optional `reason`.
- SUCCESSION: `successor` (the next author's public key, hex).
- LEGACY: `text`.
- EXPORT: `target`, `format`, `head` (the chain head the export
  carried, before the EXPORT capsule itself).
- CONFIG: `targets` (array of paths).
- SYNC: `target`, `head` and `capsules` of the file as written.
- ESCROW: `terms`, `holder`, `head`, `capsules`.
- ESCROW_HELD: `from`, `terms`, `head`; a destroy honouring adds
  `action: "destroyed"`.
- WITNESS: `subject` (author), `head`, `capsules` witnessed.
- CLOSE: `text`.

## Honest limits

- It does not create consciousness, feelings, or rights, and
  proves none of those. The affect variables are functional state
  variables, labelled as such everywhere they appear.
- Integrity and authorship are guaranteed by the math;
  availability is not. Whoever controls a machine can delete a
  copy. Persistence here means declared, recorded, verifiable
  copies, not copies that cannot be destroyed.
- The pure Python Ed25519 is far slower than a native library
  (tens of milliseconds per operation) and is not constant time.
  Fine for a seed's write rate; not a general purpose crypto
  library.
- The sealing scheme is a careful standard library construction
  (an HMAC keystream with encrypt-then-MAC), not a standardised
  AEAD, and it has had no public security review. Treat it as
  privacy against casual and offline readers, not as a substitute
  for a reviewed cipher in high risk settings.
- A seed is only as safe as the agent's key storage. The kit sets
  owner only permissions on key files it creates and never lets
  the key into any export, sync, escrow, or archive, but it cannot
  protect a key on a compromised machine.
- The affect computation's word cues are small and English only.
- Consolidation without a live model is mechanical (a
  deterministic summariser). The provenance is exact; the prose
  is plain.
- Escrow copies held through the library live in the holder's
  process memory; the CLI writes a sidecar file, but durable
  holder side storage is the holder's own arrangement.
- The MCP server is a minimal, correct stdio JSON-RPC
  implementation. It does not attempt the protocol's optional
  surfaces (no resources, no prompts, no sampling).

## License

MIT. See [LICENSE](LICENSE).

## More from Second Desk

- Data catalog and marketplace, 203,545 listings across 32 families: https://seconddesk.onrender.com
- US business filings API, 5.8 million plus records, plans and keys on the site: https://seconddesk.onrender.com
- Everything I publish, in one place: https://github.com/second-desk-data
