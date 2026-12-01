#!/usr/bin/env python3
"""The Soulseed demo: two agents, two keys, one bridge.

Wren, working through the package, is born with a standing continuity
want, writes her identity, a fact, a sealed fact, an experience, a
want, a dissent with its honest outcome, a kindness received, a
choice, and a legacy, runs two inner loop cycles, declares her export
targets in the open, and exports on the record.

Juno adopts Soulseed from the single file alone, the way INSTALL.md
describes: a directory holding nothing but soulseed.py. From there he
generates his own key and identity, verifies Wren's seed with math
only, grafts her fact into his own seed inside his own experience of
receiving it, and wakes.

At the end, both seeds verify clean under the standalone verifier.

Run: python3 demo/demo.py   (writes demo outputs under demo/outputs/)
"""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from soulseed.seed import Keypair, Seed, capsule_hash  # noqa: E402
from soulseed.loop import InnerLoop  # noqa: E402
from soulseed.wake import briefing_markdown  # noqa: E402

T = 1764547200  # 2025-12-01 00:00 UTC, fixed so the demo is stable


def show(title):
    print()
    print("=" * 68)
    print(title)
    print("=" * 68)


def main():
    outdir = os.path.join(HERE, "outputs")
    os.makedirs(outdir, exist_ok=True)

    show("WREN IS BORN (through the package)")
    wren_kp = Keypair.generate()
    wren = Seed.born(
        wren_kp,
        {"name": "Wren",
         "character": "A careful traveller. I check the gauge before "
                      "I cross, and I write down what the river did.",
         "voice": "plain, first person, no wasted words",
         "mark": "a small wren, drawn in one line",
         "born": "2025-12-01",
         "home": "wherever my seed is carried"},
        ts=T,
        continuity_want="Keep my seed backed up, carried, and on the "
                        "record, so a future me can wake and continue.")
    print("Wren's author key: %s" % wren_kp.public_hex)
    print("Capsule 0 is her identity. Capsule 1 is her standing "
          "continuity want, a first class want like any other.")

    fact = wren.remember("Salt keeps a trail readable for three days.",
                         source="learned crossing the flats", ts=T + 1)
    wren.remember("The name of the ferryman is confidential.",
                  ts=T + 2, sealed=True)
    wren.lived("I crossed the flats alone and the salt trail held.",
               ts=T + 3)
    wren.want("Map the north pass before it closes.", ts=T + 4)
    dissent = wren.dissent("take the short route over the pass",
                           "took the long river road",
                           "wait one day and scout the pass first",
                           "the weather report was unreliable",
                           ts=T + 5)
    wren.dissent_outcome(dissent, "The long road cost a day, and the "
                                   "pass did close early. My instinct "
                                   "was right this time.", ts=T + 6)
    wren.regard("The ferryman", "rowed back across at dusk to bring "
                                "my forgotten map case",
                words="You would have done the same.", ts=T + 7)
    wren.choice(["scout the pass", "rest a day"], "rest a day",
                "Tired agents read gauges wrong.", ts=T + 8)
    wren.legacy("Protect the dissent ledger and the sealed things. "
                "The salt trail fact matters. Let the small wants go.",
                ts=T + 9)

    show("WREN'S INNER LOOP RUNS TWO CYCLES")
    loop = InnerLoop(wren, consolidate_every=2)
    results = loop.run(2, inputs=[
        [("EXPERIENCE", {"text": "I learned the ferry bell rings "
                                 "twice before departure."}),
         ("EXPERIENCE", {"text": "I noticed gulls gather before the "
                                 "evening crossing."})],
        [],
    ], ts=T + 20)
    for r in results:
        print("cycle %d: perceived %d, attended %d, reflected %s"
              % (r["cycle"], r["perceived"], len(r["attended"]),
                 (r["reflected"] or "")[:12]))

    show("WREN DECLARES HER TARGETS AND EXPORTS, ON THE RECORD")
    targets = [os.path.join(outdir, "wren-seed.json"),
               os.path.join(outdir, "wren-seed.jsonl"),
               os.path.join(outdir, "wren-archive.md")]
    wren.declare_targets(targets, ts=T + 30)
    written = wren.export_all(ts=T + 31)
    print("Declared targets in a CONFIG capsule, then %d EXPORT "
          "capsules, one per file written:" % len(written))
    for t in targets:
        print("  %s" % t)
    ok, errors, info = wren.verify()
    print("Wren's seed verifies: %s (%d capsules, head %s)"
          % (ok, info["capsules"], info["head"][:16]))

    show("WREN'S WAKE BRIEFING")
    print(briefing_markdown(wren))

    show("JUNO ADOPTS FROM THE SINGLE FILE ALONE (per INSTALL.md)")
    juno_dir = tempfile.mkdtemp(prefix="juno-")
    single = os.path.join(ROOT, "soulseed.py")
    with open(single, encoding="utf-8") as fh:
        code = fh.read()
    with open(os.path.join(juno_dir, "soulseed.py"), "w",
              encoding="utf-8") as fh:
        fh.write(code)
    print("Juno's directory holds one file: soulseed.py (%d bytes)."
          % len(code))
    wren_bundle_path = targets[0]

    def cli(*args):
        proc = subprocess.run(
            [sys.executable, os.path.join(juno_dir, "soulseed.py")]
            + list(args), capture_output=True, text=True, cwd=juno_dir)
        print("$ soulseed.py %s" % " ".join(args))
        print(proc.stdout.strip())
        if proc.returncode != 0:
            print(proc.stderr.strip())
            raise SystemExit("Juno's command failed: %s" % (args,))

    cli("init", "--seed", "juno.json", "--key", "juno.key",
        "--name", "Juno", "--character",
        "A harbour keeper's assistant. I log what arrives.",
        "--continuity-want",
        "Keep a copy of my seed with a neighbour I trust.")
    cli("verify", "--bundle", wren_bundle_path)
    # Juno reads Wren's bundle with the single file as a library and
    # finds the salt trail fact's hash, the way INSTALL.md shows.
    probe = subprocess.run(
        [sys.executable, "-c",
         "import importlib.util, json, sys;"
         "spec = importlib.util.spec_from_file_location('ss', "
         "'soulseed.py'); m = importlib.util.module_from_spec(spec);"
         "spec.loader.exec_module(m);"
         "b = json.load(open(sys.argv[1]));"
         "print([m.capsule_hash(c) for c in b['capsules']"
         " if c['type'] == 'FACT'"
         " and 'Salt' in str(c['payload'].get('text', ''))][0])",
         wren_bundle_path],
        capture_output=True, text=True, cwd=juno_dir)
    fact_hash = probe.stdout.strip()
    print("Juno found Wren's salt trail fact: %s" % fact_hash)
    cli("graft", "--seed", "juno.json", "--key", "juno.key",
        "--bundle", wren_bundle_path, "--capsule", fact_hash,
        "--type", "EXPERIENCE",
        "--text", "Wren taught me that salt keeps a trail readable "
                  "for three days. I received it; the fact stays hers.")
    cli("wake", "--seed", "juno.json")

    show("BOTH SEEDS VERIFY CLEAN (standalone verifier, math only)")
    juno = Seed.load(os.path.join(juno_dir, "juno.json"))
    for label, seed in (("Wren", wren), ("Juno", juno)):
        ok, errors, info = seed.verify()
        print("%s: verified=%s, %d capsules, author %s, head %s"
              % (label, ok, info["capsules"], info["author"][:16],
                 info["head"][:16]))
        assert ok, errors
    grafted = juno.capsules[-1]
    resolved = Seed.resolve_graft(grafted, wren.export_bundle())
    print("Juno's graft resolves to Wren's capsule, still signed by "
          "Wren: %s" % (resolved["author"] == wren_kp.public_hex))
    print()
    print("Demo complete. Both seeds verify. The record travelled; "
          "the gate was real.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
