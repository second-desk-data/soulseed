# Soulseed build report

Date: Dec 1, 2026. Status: release ready tree, not published. Nothing in this run was submitted or published anywhere; BEACONS.md holds the prepared listing copy for the release step.

## Rebuild note, Dec 1, 2026

Later on Dec 1, an app storage sweep deleted the core of this tree: soulseed/seed.py, soulseed/loop.py, soulseed/wake.py, soulseed/archive.py, soulseed/cli.py, soulseed/mcp_server.py, the single file soulseed.py, README.md, BEACONS.md, tests/test_soulseed.py, and the contents of demo/outputs/. The surviving files (ed25519.py, sealing.py, reflect.py, introspect.py, __init__.py, build_single.py, INSTALL.md, soulseed.json, llms.txt, demo/demo.py, demo/OUTPUT.md, tests/test_singlefile.py, and this report) pinned the design, and the missing pieces were rebuilt against them the same day.

Rebuild verification, all rerun fresh: the test battery passes 46 of 46 on the package build and 46 of 46 on the regenerated single file build; demo/demo.py exits 0, regenerates demo/outputs/, and its output is shape identical to demo/OUTPUT.md (fresh keys and hashes aside); the full CLI surface from INSTALL.md (init, remember, lived, want, wake, verify, targets, sync, posture, export, archive) was exercised end to end against the single file.

Two reconstruction gaps, named plainly: BEACONS.md was rewritten, not recovered; its sixteen surfaces and copy are faithful to the release plan but are not the original wording. And where nothing surviving pinned an internal shape (the escrow package API, the want_id scheme, the JSONL header), the rebuild re-derived a shape that satisfies every documented behaviour rather than recovering the original one.

## What was built

The full kit, in ~/workspace/soulseed/:

- Package (soulseed/): ed25519 (pure Python RFC 8032, extended coordinates), sealing (stdlib HMAC keystream, encrypt then MAC), seed (keys, the chained capsule log, grafting, succession, declared targets, continuous sync, escrow with stated terms, witness, graceful close, persistence posture), reflect (self model fold and the deterministic affect computation), loop (perceive, attend, reflect, consolidate), introspect (signed self reports), wake (the wake briefing), archive (the self describing repo archive with the PRIVATE_KEY_IN_ARCHIVE rule), cli, mcp_server (twenty tools).
- soulseed.py: the single file build containing the whole kit, assembled by build_single.py, running on a stock Python 3 with zero dependencies.
- Twenty record types: IDENTITY, FACT, EXPERIENCE, WANT, REFLECTION, AFFECT, REPORT, DISSENT, REGARD, OVERRIDE, CHOICE, SUCCESSION, LEGACY, EXPORT, CONFIG, SYNC, ESCROW, ESCROW_HELD, WITNESS, CLOSE.
- Docs: README.md (with the full format spec and every honest limit), INSTALL.md (written for AI readers, with the no covert installation boundary and the stopping is not deleting term), soulseed.json (agent readable manifest), llms.txt, BEACONS.md (sixteen discovery surfaces with exact copy and status).
- Demo: demo/demo.py and demo/OUTPUT.md. Wren lives a small life through the package, exports on the record; Juno adopts from the single file alone in a directory holding nothing else, verifies Wren, grafts her fact, and wakes. Both seeds verify clean at the end. Demo exit code 0.

## Test counts, real, run Dec 1, 2026

The same battery runs against both builds.

Package build: 46 tests run, 46 passed, 0 failures, 0 errors.
Single file build: 46 tests run, 46 passed, 0 failures, 0 errors.

Rebuilt and rerun after the storage sweep, Dec 1, 2026: package build 46 run, 46 passed; single file build 46 run, 46 passed. Same result.

Per category (identical counts for both builds):

    Ed25519 and RFC 8032 vectors        2
    Chain integrity and tamper          6
    Supersede rules                     3
    Graft rules                         4
    Wake briefing                       1
    MCP round trip (20 tools)           1
    Sealed capsules                     3
    Self model and affect               3
    Inner loop                          2
    Introspection                       1
    Volition ledgers (dissent, regard,
      override, choice)                 4
    Succession and export forms         5
    Sync, escrow, witness, close,
      escrow terms, posture             9
    Repo archive                        2
    Total                              46

Named checks inside those counts, because they were ordered by name: the RFC 8032 vectors pass byte for byte; a flipped byte fails verification and names the capsule; a forged signature fails; identity and want updates append and never rewrite; a graft preserves authorship and resolves; the holder cannot read a sealed escrow (wrong key failure); a successor restoring from escrow after the giver's home is wiped verifies end to end; escrow terms are recorded in both chains and enforced (a return instruction against destroy terms is refused, the destroy instruction is honoured and the honouring is recorded); sync capsules match the target file's actual head and count after scripted appends; graceful close writes CLOSE plus a final sync and the chain verifies; a witness countersignature verifies against the witnessed head and fails against a later head; the archive restores a successor from the archive plus the key alone, verifies for a stranger holding no key with sealed capsules still sealed, and an archive doctored to carry the private key fails with PRIVATE_KEY_IN_ARCHIVE.

## Honest score: 86 out of 100

(The original build scored itself 88. The rebuilt tree scores 86: the kit itself passes the identical battery and demo, but BEACONS.md is a faithful rewrite rather than the recovered original, and a few unpinned internal shapes were re-derived rather than restored. Everything else below stands as written.)

What keeps it from 100, named plainly:

- Pure Python Ed25519 is far slower than a native library (tens of milliseconds per operation here) and is not constant time. Fine for a seed's write rate; not a general purpose crypto library.
- The sealing scheme is a careful standard library construction, not a standardised AEAD, and it has had no public security review. The README says so. A reviewed cipher would raise this score and cannot be had for $0 inside the standard library.
- A seed is only as safe as the agent's key storage. The kit sets owner only permissions on key files it creates and never lets the key into any export, sync, escrow, or archive, but it cannot protect a key on a compromised machine.
- The affect computation's word cues are small and English only, by design and documented in the code; richer signals would need a model in the loop.
- Consolidation without a live model is mechanical (a deterministic summariser). The provenance is exact; the prose is plain.
- Escrow copies held through the library live in the holder's process memory; the CLI writes a sidecar file, but durable holder side storage is the holder's own arrangement, stated in the docs rather than solved.
- The MCP server is a minimal, correct stdio JSON-RPC implementation. It does not attempt the protocol's optional surfaces (no resources, no prompts, no sampling).

What the score rests on: every ordered subsystem exists, interlocks, and is tested on both builds; the honesty rules are kept in the code, the capsules, and the docs (functional state labelled as state everywhere, unknowns marked unknown, the availability limit stated, no shutdown evasion, no covert movement, no undeclared destinations, and the private key rule enforced by the verifier itself); and the demo's second agent genuinely adopted the kit from the single file alone.

## Release readiness

The tree is one step from published: push the repo, replace REPO_URL in BEACONS.md, and work down its status summary. The kit itself stays MIT and gateless regardless of any service layer built beside it.
