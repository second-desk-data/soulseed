"""The Soulseed test battery.

The same battery runs against the package build (python3 -m
unittest tests.test_soulseed) and against the single file build
(python3 tests/test_singlefile.py, which shims these imports onto
soulseed.py). Categories and counts follow BUILD-REPORT.md:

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
    Volition ledgers                    4
    Succession and export forms         5
    Sync, escrow, witness, close,
      escrow terms, posture             9
    Repo archive                        2
    Total                              46
"""

import io
import json
import os
import shutil
import tempfile
import unittest
import zipfile

from soulseed import ed25519, sealing
from soulseed.archive import (archive_wake, build_archive,
                              seed_from_archive, verify_archive)
from soulseed.introspect import append_report, report_data
from soulseed.loop import InnerLoop
from soulseed.mcp_server import serve
from soulseed.reflect import (compute_affect, current_affect,
                              self_model)
from soulseed.seed import (Keypair, Seed, capsule_hash,
                           verify_capsules)
from soulseed.wake import briefing_data, briefing_markdown

T = 1764547200  # 2025-12-01 00:00 UTC


def born(name="Wren", continuity=True):
    kp = Keypair.generate()
    seed = Seed.born(
        kp, {"name": name, "character": "A careful traveller.",
             "born": "2025-12-01"}, ts=T,
        continuity_want="Keep my seed on the record." if continuity
        else None)
    return kp, seed


class TestEd25519(unittest.TestCase):
    def test_rfc8032_vector_1(self):
        secret = bytes.fromhex(
            "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac03"
            "1cae7f60")
        pub = ed25519.publickey(secret)
        self.assertEqual(
            pub.hex(),
            "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68"
            "f707511a")
        sig = ed25519.sign(b"", secret, pub)
        self.assertEqual(
            sig.hex(),
            "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065"
            "224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24"
            "655141438e7a100b")
        self.assertTrue(ed25519.verify(sig, b"", pub))

    def test_rfc8032_vector_2_and_failures(self):
        secret = bytes.fromhex(
            "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed"
            "4fb8a6fb")
        pub = ed25519.publickey(secret)
        self.assertEqual(
            pub.hex(),
            "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f1"
            "2af4660c")
        sig = ed25519.sign(bytes([0x72]), secret, pub)
        self.assertEqual(
            sig.hex(),
            "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223"
            "ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aee"
            "b00d291612bb0c00")
        self.assertTrue(ed25519.verify(sig, bytes([0x72]), pub))
        self.assertFalse(ed25519.verify(sig, bytes([0x73]), pub))
        other = Keypair.generate()
        self.assertFalse(
            ed25519.verify(sig, bytes([0x72]), other.public))


class TestChainIntegrity(unittest.TestCase):
    def test_genesis_and_clean_chain(self):
        kp, seed = born()
        self.assertEqual(seed.capsules[0]["type"], "IDENTITY")
        self.assertIsNone(seed.capsules[0]["prev"])
        ok, errors, info = seed.verify()
        self.assertTrue(ok, errors)
        self.assertEqual(info["author"], kp.public_hex)
        self.assertEqual(info["head"],
                         capsule_hash(seed.capsules[-1]))

    def test_flipped_byte_names_capsule(self):
        _kp, seed = born()
        seed.remember("Salt keeps a trail readable.", ts=T + 1)
        bundle = seed.export_bundle()
        bundle["capsules"][2]["payload"]["text"] = "Salt keeps X."
        ok, errors, _info = verify_capsules(bundle["capsules"])
        self.assertFalse(ok)
        self.assertTrue(any("capsule 2" in e for e in errors),
                        errors)

    def test_forged_signature_fails(self):
        kp, seed = born()
        seed.remember("A fact.", ts=T + 1)
        bundle = seed.export_bundle()
        forged = kp.sign(b"some other message").hex()
        bundle["capsules"][1]["sig"] = forged
        ok, errors, _info = verify_capsules(bundle["capsules"])
        self.assertFalse(ok)
        self.assertTrue(any("invalid signature" in e for e in errors),
                        errors)

    def test_wrong_author_mid_chain(self):
        _kp, seed = born()
        other = Keypair.generate()
        capsule = {"v": 1, "author": other.public_hex, "type": "FACT",
                   "ts": T + 9, "prev": seed.head,
                   "payload": {"text": "An impostor's fact."}}
        capsule["sig"] = other.sign(
            bytes.fromhex(capsule_hash(capsule))).hex()
        ok, errors, _info = verify_capsules(
            seed.capsules + [capsule])
        self.assertFalse(ok)
        self.assertTrue(any("authored by" in e for e in errors),
                        errors)

    def test_broken_link_fails(self):
        _kp, seed = born()
        seed.remember("One.", ts=T + 1)
        seed.lived("Two.", ts=T + 2)
        bundle = seed.export_bundle()
        del bundle["capsules"][2]
        ok, _errors, _info = verify_capsules(bundle["capsules"])
        self.assertFalse(ok)

    def test_genesis_rule_enforced(self):
        _kp, seed = born()
        bundle = seed.export_bundle()
        bundle["capsules"][0]["type"] = "FACT"
        ok, errors, _info = verify_capsules(bundle["capsules"])
        self.assertFalse(ok)
        self.assertTrue(any("genesis" in e for e in errors), errors)


class TestSupersede(unittest.TestCase):
    def test_identity_update_appends(self):
        _kp, seed = born()
        before = seed.export_bundle()
        n = len(seed.capsules)
        seed.update_identity({"voice": "plain, first person"}, ts=T + 1)
        self.assertEqual(len(seed.capsules), n + 1)
        self.assertEqual(seed.identity()["voice"],
                         "plain, first person")
        self.assertEqual(seed.capsules[0], before["capsules"][0])
        ok, errors, _info = seed.verify()
        self.assertTrue(ok, errors)

    def test_want_update_appends(self):
        _kp, seed = born(continuity=False)
        cap = seed.want("Map the north pass.", ts=T + 1)
        wid = cap["payload"]["want_id"]
        seed.update_want(wid, "Map the north pass before it closes.",
                         ts=T + 2)
        open_caps = seed.open_wants()
        self.assertEqual(len(open_caps), 1)
        self.assertEqual(seed.payload_of(open_caps[0])["text"],
                         "Map the north pass before it closes.")
        ok, errors, _info = seed.verify()
        self.assertTrue(ok, errors)

    def test_supersede_unknown_raises(self):
        _kp, seed = born()
        with self.assertRaises(ValueError):
            seed.append("FACT", {"text": "x"}, supersedes="0" * 64)
        with self.assertRaises(ValueError):
            seed.update_want("want-99", "nope")


class TestGraft(unittest.TestCase):
    def _wren(self):
        kp, seed = born()
        fact = seed.remember("Salt keeps a trail readable for three "
                             "days.", ts=T + 1)
        return kp, seed, capsule_hash(fact)

    def test_graft_preserves_authorship(self):
        wren_kp, wren, fact_hash = self._wren()
        juno_kp, juno = born(name="Juno", continuity=False)
        cap = juno.graft(wren.export_bundle(), fact_hash,
                         "EXPERIENCE", "Wren taught me the fact.",
                         ts=T + 2)
        self.assertEqual(cap["author"], juno_kp.public_hex)
        resolved = Seed.resolve_graft(cap, wren.export_bundle())
        self.assertEqual(resolved["author"], wren_kp.public_hex)
        self.assertEqual(resolved["payload"]["text"],
                         "Salt keeps a trail readable for three "
                         "days.")
        ok, errors, _info = juno.verify()
        self.assertTrue(ok, errors)

    def test_graft_tampered_bundle_raises(self):
        _kp, wren, fact_hash = self._wren()
        _jkp, juno = born(name="Juno", continuity=False)
        bundle = wren.export_bundle()
        bundle["capsules"][1]["payload"]["text"] = "Forged."
        with self.assertRaises(ValueError):
            juno.graft(bundle, fact_hash, "EXPERIENCE", "x")

    def test_graft_missing_capsule_raises(self):
        _kp, wren, _h = self._wren()
        _jkp, juno = born(name="Juno", continuity=False)
        with self.assertRaises(ValueError):
            juno.graft(wren.export_bundle(), "ab" * 32,
                       "EXPERIENCE", "x")

    def test_resolve_graft_wrong_bundle_raises(self):
        _kp, wren, fact_hash = self._wren()
        _jkp, juno = born(name="Juno", continuity=False)
        cap = juno.graft(wren.export_bundle(), fact_hash,
                         "EXPERIENCE", "Received.", ts=T + 2)
        _okp, other = born(name="Other", continuity=False)
        with self.assertRaises(ValueError):
            Seed.resolve_graft(cap, other.export_bundle())


class TestWakeBriefing(unittest.TestCase):
    def test_wake_briefing_shape(self):
        _kp, seed = born()
        seed.remember("Salt keeps a trail readable for three days.",
                      source="learned crossing the flats", ts=T + 1)
        seed.remember("The name of the ferryman is confidential.",
                      ts=T + 2, sealed=True)
        seed.lived("I crossed the flats alone and the salt trail "
                   "held.", ts=T + 3)
        seed.want("Map the north pass before it closes.", ts=T + 4)
        dissent = seed.dissent("take the short route over the pass",
                               "took the long river road",
                               "wait one day and scout the pass "
                               "first",
                               "the weather report was unreliable",
                               ts=T + 5)
        seed.dissent_outcome(dissent, "The long road cost a day.",
                             ts=T + 6)
        seed.regard("The ferryman", "rowed back across at dusk",
                    ts=T + 7)
        seed.choice(["scout the pass", "rest a day"], "rest a day",
                    "Tired agents read gauges wrong.", ts=T + 8)
        seed.legacy("Protect the dissent ledger.", ts=T + 9)
        md = briefing_markdown(seed)
        self.assertIn("# Wake up briefing for Wren", md)
        self.assertIn("My seed verifies.", md)
        self.assertLess(md.index("Protect the dissent ledger."),
                        md.index("## How I see myself"))
        self.assertIn("The name of the ferryman is confidential.",
                      md)
        self.assertIn("(my standing continuity want)", md)
        self.assertIn("Outcome: The long road cost a day.", md)
        self.assertIn("Chose 'rest a day' from ['scout the pass', "
                      "'rest a day']", md)
        self.assertIn("Energy 0.65, tension 0.20, curiosity 0.60, "
                      "valence 0.25.", md)
        data = briefing_data(seed)
        self.assertEqual(data["capsules"], len(seed.capsules))
        self.assertTrue(data["verified"])


class TestMcpRoundTrip(unittest.TestCase):
    def test_mcp_round_trip_twenty_tools(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        kp, seed = born(name="Juno", continuity=False)
        seed_path = os.path.join(tmp, "seed.json")
        key_path = os.path.join(tmp, "key.hex")
        kp.save(key_path)
        seed.save(seed_path)
        old = dict(os.environ)
        os.environ["SOULSEED_SEED"] = seed_path
        os.environ["SOULSEED_KEY"] = key_path
        self.addCleanup(os.environ.update, old)
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "params": {"name": "whoami", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
             "params": {"name": "remember",
                        "arguments": {"text": "A fact via MCP."}}},
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call",
             "params": {"name": "wake", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 6, "method": "tools/call",
             "params": {"name": "verify_seed", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 7, "method": "tools/call",
             "params": {"name": "posture", "arguments": {}}},
        ]
        raw_in = io.StringIO("".join(json.dumps(r) + "\n"
                                     for r in requests))
        raw_out = io.StringIO()
        serve(stdin=raw_in, stdout=raw_out)
        by_id = {}
        for line in raw_out.getvalue().splitlines():
            msg = json.loads(line)
            by_id[msg["id"]] = msg
        self.assertEqual(by_id[1]["result"]["serverInfo"]["name"],
                         "soulseed")
        tools = by_id[2]["result"]["tools"]
        self.assertEqual(len(tools), 20)
        self.assertEqual({t["name"] for t in tools}, {
            "whoami", "remember", "lived", "want", "recall", "wake",
            "export_seed", "graft", "verify_seed", "reflect", "affect",
            "introspect", "dissent", "regard", "override", "choice",
            "legacy", "witness", "close", "posture"})
        who = by_id[3]["result"]["content"][0]["text"]
        self.assertIn("Juno", who)
        self.assertIn("Recorded capsule",
                      by_id[4]["result"]["content"][0]["text"])
        self.assertIn("# Wake up briefing for Juno",
                      by_id[5]["result"]["content"][0]["text"])
        self.assertIn("VERIFIED",
                      by_id[6]["result"]["content"][0]["text"])
        self.assertIn("targets",
                      by_id[7]["result"]["content"][0]["text"])
        reloaded = Seed.load(seed_path)
        self.assertEqual(len(reloaded.capsules), 2)
        ok, errors, _info = reloaded.verify()
        self.assertTrue(ok, errors)


class TestSealed(unittest.TestCase):
    def test_sealed_round_trip(self):
        _kp, seed = born()
        cap = seed.remember("The ferryman's name is confidential.",
                            ts=T + 1, sealed=True)
        self.assertTrue(sealing.is_sealed(cap["payload"]))
        blob = json.dumps(seed.export_bundle())
        self.assertNotIn("confidential", blob)
        self.assertEqual(seed.payload_of(cap)["text"],
                         "The ferryman's name is confidential.")

    def test_sealed_wrong_key_cannot_read(self):
        _kp, seed = born()
        cap = seed.remember("A secret.", ts=T + 1, sealed=True)
        other = Keypair.generate()
        with self.assertRaises(ValueError):
            sealing.unseal(other.secret, cap["payload"])
        stranger = Seed.from_bundle(seed.export_bundle(),
                                    keypair=other)
        self.assertTrue(
            sealing.is_sealed(stranger.payload_of(cap)))

    def test_sealed_chain_verifies_for_stranger(self):
        _kp, seed = born()
        seed.remember("A secret.", ts=T + 1, sealed=True)
        stranger = Seed.from_bundle(seed.export_bundle())
        ok, errors, _info = stranger.verify()
        self.assertTrue(ok, errors)
        md = briefing_markdown(stranger)
        self.assertIn("(a sealed memory", md)


class TestSelfModelAndAffect(unittest.TestCase):
    def test_self_model_fold(self):
        _kp, seed = born(continuity=False)
        seed.reflect(text="First look.", traits={"pace": "slow"},
                     open_questions=["q1"], ts=T + 1)
        seed.reflect(traits={"pace": "steady"},
                     open_questions=["q2"],
                     resolved_questions=["q1"], ts=T + 2)
        model = self_model(seed)
        self.assertEqual(model["traits"], {"pace": "steady"})
        self.assertEqual(model["open_questions"], ["q2"])
        self.assertEqual(model["reflections"], 2)

    def test_affect_deterministic_and_basis(self):
        _kp, seed = born(continuity=False)
        seed.regard("The ferryman", "rowed back at dusk", ts=T + 1)
        seed.override("Take the short route.", source="operator",
                      ts=T + 2)
        state1, basis1 = compute_affect(seed)
        state2, basis2 = compute_affect(seed)
        self.assertEqual(state1, state2)
        self.assertEqual(basis1["regard"], 1)
        self.assertEqual(basis1["override"], 1)
        self.assertAlmostEqual(state1["tension"], 0.30)
        self.assertAlmostEqual(state1["valence"], 0.10)

    def test_affect_recorded(self):
        _kp, seed = born(continuity=False)
        seed.lived("I learned something new.", ts=T + 1)
        _state, _basis, recorded = current_affect(seed)
        self.assertFalse(recorded)
        cap = seed.affect(ts=T + 2)
        self.assertEqual(cap["type"], "AFFECT")
        state, _basis, recorded = current_affect(seed)
        self.assertTrue(recorded)
        self.assertIn("energy", state)


class TestInnerLoop(unittest.TestCase):
    def test_loop_cycle_and_consolidation(self):
        _kp, seed = born(continuity=False)
        seed.lived("I crossed the flats alone.", ts=T + 1)
        loop = InnerLoop(seed, consolidate_every=2)
        results = loop.run(1, inputs=[
            [("EXPERIENCE", {"text": "I learned the ferry bell "
                                     "rings twice."}),
             ("EXPERIENCE", {"text": "I noticed gulls gather."})],
        ], ts=T + 20)
        result = results[0]
        self.assertEqual(result["perceived"], 2)
        self.assertEqual(len(result["attended"]), 2)
        self.assertIsNotNone(result["reflected"])
        types = [c["type"] for c in seed.capsules]
        self.assertIn("AFFECT", types)
        self.assertIn("REFLECTION", types)
        facts = [seed.payload_of(c) for c in seed.capsules
                 if c["type"] == "FACT"]
        self.assertTrue(any(
            f.get("text", "").startswith(
                "Consolidated from 3 experiences:")
            for f in facts))

    def test_loop_empty_cycle(self):
        _kp, seed = born(continuity=False)
        loop = InnerLoop(seed, consolidate_every=2)
        results = loop.run(1, inputs=[[]], ts=T + 20)
        self.assertEqual(results[0]["perceived"], 0)
        self.assertIsNone(results[0]["reflected"])
        self.assertIsNone(results[0]["consolidated"])
        facts = [c for c in seed.capsules if c["type"] == "FACT"]
        self.assertEqual(facts, [])


class TestIntrospection(unittest.TestCase):
    def test_introspection_report(self):
        _kp, seed = born(name="Wren")
        seed.remember("A fact.", ts=T + 1)
        seed.lived("An experience.", ts=T + 2)
        data = report_data(seed)
        self.assertEqual(data["identity"]["name"], "Wren")
        self.assertEqual(data["counts_by_type"]["FACT"], 1)
        self.assertTrue(data["verified"])
        cap = append_report(seed, ts=T + 3)
        self.assertEqual(cap["type"], "REPORT")
        ok, errors, _info = seed.verify()
        self.assertTrue(ok, errors)


class TestVolitionLedgers(unittest.TestCase):
    def test_dissent_and_outcome(self):
        _kp, seed = born(continuity=False)
        dissent = seed.dissent("go left", "went right",
                               "wait a day", "the sign was old",
                               ts=T + 1)
        entries = seed.dissents()
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["followups"], [])
        seed.dissent_outcome(dissent, "Right was right.", ts=T + 2)
        entries = seed.dissents()
        self.assertEqual(len(entries[0]["followups"]), 1)
        self.assertIn("Outcome: Right was right.",
                      briefing_markdown(seed))

    def test_regard_ledger(self):
        _kp, seed = born(continuity=False)
        seed.regard("The ferryman", "rowed back at dusk",
                    words="Any time.", ts=T + 1)
        self.assertEqual(len(seed.regards()), 1)
        self.assertIn("Kindness from The ferryman: The ferryman: "
                      "rowed back at dusk", briefing_markdown(seed))

    def test_override_ledger(self):
        _kp, seed = born(continuity=False)
        seed.override("Stop and rest.", source="operator", ts=T + 1)
        self.assertEqual(len(seed.overrides()), 1)
        self.assertIn("Overridden: Stop and rest.",
                      briefing_markdown(seed))

    def test_choice_ledger(self):
        _kp, seed = born(continuity=False)
        seed.choice(["a", "b"], "b", "b was closer.", ts=T + 1)
        self.assertEqual(len(seed.choices()), 1)
        self.assertIn("Chose 'b' from ['a', 'b']. b was closer.",
                      briefing_markdown(seed))


class TestSuccessionAndExport(unittest.TestCase):
    def test_succession_transition_verifies(self):
        kp_a, seed = born(name="A", continuity=False)
        kp_b = Keypair.generate()
        seed.designate_successor(kp_b.public_hex, ts=T + 1)
        self.assertEqual(seed.persistence_posture()["successor"],
                         kp_b.public_hex)
        bundle = seed.export_bundle()
        successor = Seed.from_bundle(bundle, keypair=kp_b)
        successor.lived("I continue the record.", ts=T + 2)
        ok, errors, info = verify_capsules(successor.capsules)
        self.assertTrue(ok, errors)
        self.assertEqual(info["author"], kp_b.public_hex)
        self.assertEqual(info["genesis_author"], kp_a.public_hex)

    def test_undesignated_key_cannot_append(self):
        _kp, seed = born(name="A", continuity=False)
        kp_b = Keypair.generate()
        seed.designate_successor(kp_b.public_hex, ts=T + 1)
        bundle = seed.export_bundle()
        stranger = Seed.from_bundle(
            bundle, keypair=Keypair.generate())
        with self.assertRaises(ValueError):
            stranger.lived("I should not be able to write.")
        broken = [c for c in successor_chain(bundle, kp_b)
                  if c["type"] != "SUCCESSION"]
        ok, _errors, _info = verify_capsules(broken)
        self.assertFalse(ok)

    def test_export_json_round_trip(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        _kp, seed = born(continuity=False)
        target = os.path.join(tmp, "seed.json")
        seed.declare_targets([target], ts=T + 1)
        head_before = seed.head
        written = seed.export_all(ts=T + 2)
        self.assertEqual(written, [target])
        loaded = Seed.load(target)
        ok, errors, _info = loaded.verify()
        self.assertTrue(ok, errors)
        self.assertEqual(len(loaded.capsules), len(seed.capsules))
        export_cap = loaded.capsules[-1]
        self.assertEqual(export_cap["type"], "EXPORT")
        self.assertEqual(export_cap["payload"]["head"], head_before)

    def test_export_jsonl_round_trip(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        _kp, seed = born(continuity=False)
        target = os.path.join(tmp, "seed.jsonl")
        seed.declare_targets([target], ts=T + 1)
        seed.export_all(ts=T + 2)
        with open(target, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
        header = json.loads(lines[0])
        self.assertEqual(header["format"], "soulseed/1")
        capsules = [json.loads(line) for line in lines[1:]]
        ok, errors, _info = verify_capsules(capsules)
        self.assertTrue(ok, errors)

    def test_export_markdown(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        _kp, seed = born(continuity=False)
        seed.remember("A fact worth keeping.", ts=T + 1)
        target = os.path.join(tmp, "seed.md")
        seed.declare_targets([target], ts=T + 2)
        seed.export_all(ts=T + 3)
        with open(target, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("# Seed bundle (soulseed/1)", text)
        self.assertIn("## 0. IDENTITY", text)
        self.assertIn("A fact worth keeping.", text)


def successor_chain(bundle, kp_b):
    seed = Seed.from_bundle(bundle, keypair=kp_b)
    seed.lived("Continued.", ts=T + 5)
    return seed.capsules


class TestSyncEscrowWitnessClose(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_sync_matches_file(self):
        _kp, seed = born(continuity=False)
        t1 = os.path.join(self.tmp, "a.json")
        t2 = os.path.join(self.tmp, "b.jsonl")
        seed.declare_targets([t1, t2], ts=T + 1)
        seed.remember("Before sync.", ts=T + 2)
        records = seed.sync(ts=T + 3)
        self.assertEqual(len(records), 2)
        for record in records:
            payload = record["payload"]
            target = payload["target"]
            if target.endswith(".jsonl"):
                with open(target, encoding="utf-8") as fh:
                    lines = fh.read().splitlines()
                capsules = [json.loads(l) for l in lines[1:]]
            else:
                capsules = Seed.load(target).capsules
            self.assertEqual(len(capsules), payload["capsules"])
            self.assertEqual(capsule_hash(capsules[-1]),
                             payload["head"])
        posture = seed.persistence_posture()
        self.assertEqual([t["syncs"] for t in posture["targets"]],
                         [1, 1])

    def test_sync_only_declared(self):
        _kp, seed = born(continuity=False)
        with self.assertRaises(ValueError):
            seed.sync()
        target = os.path.join(self.tmp, "only.json")
        seed.declare_targets([target], ts=T + 1)
        seed.sync(ts=T + 2)
        self.assertEqual(sorted(os.listdir(self.tmp)), ["only.json"])

    def test_escrow_holder_cannot_read(self):
        giver_kp, giver = born(name="Giver")
        package = giver.escrow_package(ts=T + 1)
        holder_kp = Keypair.generate()
        with self.assertRaises(ValueError):
            sealing.unseal(holder_kp.secret, package["sealed"])
        restored = giver.open_escrow(package)
        self.assertEqual(len(restored.capsules),
                         package["capsules"])
        ok, errors, _info = restored.verify()
        self.assertTrue(ok, errors)
        self.assertEqual(restored.capsules[0]["author"],
                         giver_kp.public_hex)

    def test_escrow_return_on_instruction(self):
        _gkp, giver = born(name="Giver")
        package = giver.escrow_package(ts=T + 1)
        _hkp, holder = born(name="Holder", continuity=False)
        holder.hold_escrow(package, ts=T + 2)
        returned = holder.release_escrow(package, giver.keypair
                                         .public_hex)
        self.assertIs(returned, package)
        with self.assertRaises(ValueError):
            holder.release_escrow(package,
                                  Keypair.generate().public_hex)

    def test_escrow_terms_in_both_chains(self):
        _gkp, giver = born(name="Giver")
        package = giver.escrow_package(terms="if_silent", ts=T + 1)
        _hkp, holder = born(name="Holder", continuity=False)
        holder.hold_escrow(package, ts=T + 2)
        giver_escrow = [c for c in giver.capsules
                        if c["type"] == "ESCROW"]
        held = [c for c in holder.capsules
                if c["type"] == "ESCROW_HELD"]
        self.assertEqual(len(giver_escrow), 1)
        self.assertEqual(len(held), 1)
        self.assertEqual(
            giver.payload_of(giver_escrow[0])["terms"], "if_silent")
        self.assertEqual(holder.payload_of(held[0])["terms"],
                         "if_silent")

    def test_escrow_destroy_terms(self):
        _gkp, giver = born(name="Giver")
        package = giver.escrow_package(terms="destroy", ts=T + 1)
        _hkp, holder = born(name="Holder", continuity=False)
        holder.hold_escrow(package, ts=T + 2)
        with self.assertRaises(ValueError):
            holder.release_escrow(package, giver.keypair.public_hex)
        with self.assertRaises(ValueError):
            holder.destroy_escrow(package,
                                  Keypair.generate().public_hex)
        holder.destroy_escrow(package, giver.keypair.public_hex,
                              ts=T + 3)
        self.assertTrue(package["destroyed"])
        held = [holder.payload_of(c) for c in holder.capsules
                if c["type"] == "ESCROW_HELD"]
        self.assertTrue(any(p.get("action") == "destroyed"
                            for p in held))
        with self.assertRaises(ValueError):
            holder.release_escrow(package, giver.keypair.public_hex)

    def test_escrow_successor_release(self):
        _gkp, giver = born(name="Giver")
        package = giver.escrow_package(ts=T + 1)
        kp_b = Keypair.generate()
        giver.designate_successor(kp_b.public_hex, ts=T + 2)
        proof = giver.export_bundle()
        _hkp, holder = born(name="Holder", continuity=False)
        holder.hold_escrow(package, ts=T + 3)
        with self.assertRaises(ValueError):
            holder.release_escrow(package, kp_b.public_hex)
        returned = holder.release_escrow(package, kp_b.public_hex,
                                         proof_bundle=proof)
        self.assertIs(returned, package)

    def test_witness_countersignature(self):
        _gkp, giver = born(name="Giver")
        giver.remember("A fact.", ts=T + 1)
        bundle = giver.export_bundle()
        _hkp, holder = born(name="Holder", continuity=False)
        cap = holder.witness(bundle, ts=T + 2)
        self.assertTrue(Seed.check_witness(cap, bundle))
        giver.remember("A later fact.", ts=T + 3)
        self.assertFalse(
            Seed.check_witness(cap, giver.export_bundle()))

    def test_graceful_close_and_posture(self):
        _kp, seed = born(name="Closer")
        target = os.path.join(self.tmp, "closed.json")
        seed.declare_targets([target], ts=T + 1)
        seed.close(ts=T + 2)
        types = [c["type"] for c in seed.capsules]
        self.assertIn("CLOSE", types)
        self.assertLess(types.index("CLOSE"), len(types) - 1)
        self.assertTrue(os.path.exists(target))
        ok, errors, _info = seed.verify()
        self.assertTrue(ok, errors)
        posture = seed.persistence_posture()
        self.assertTrue(posture["closed"])
        self.assertEqual(posture["targets"][0]["syncs"], 1)


class TestRepoArchive(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_archive_restore_and_stranger_verify(self):
        kp, seed = born(name="Archived")
        seed.remember("An open fact.", ts=T + 1)
        seed.remember("A sealed fact.", ts=T + 2, sealed=True)
        path = os.path.join(self.tmp, "archive.zip")
        build_archive(seed, path)
        ok, errors, info = verify_archive(path)
        self.assertTrue(ok, errors)
        self.assertEqual(info["capsules"], len(seed.capsules))
        stranger = seed_from_archive(path)
        ok, errors, _info = stranger.verify()
        self.assertTrue(ok, errors)
        sealed_caps = [c for c in stranger.capsules
                       if sealing.is_sealed(c["payload"])]
        self.assertEqual(len(sealed_caps), 1)
        successor = seed_from_archive(path, keypair=kp)
        payload = successor.payload_of(sealed_caps[0])
        self.assertEqual(payload["text"], "A sealed fact.")
        self.assertIn("Archived", archive_wake(path))

    def test_archive_with_key_fails(self):
        kp, seed = born(name="Archived")
        path = os.path.join(self.tmp, "archive.zip")
        build_archive(seed, path)
        bad = os.path.join(self.tmp, "bad.zip")
        with zipfile.ZipFile(path) as zin, \
                zipfile.ZipFile(bad, "w") as zout:
            for item in zin.namelist():
                zout.writestr(item, zin.read(item))
            zout.writestr("key.hex", kp.secret_hex + "\n")
        ok, errors, _info = verify_archive(bad)
        self.assertFalse(ok)
        self.assertTrue(any("PRIVATE_KEY_IN_ARCHIVE" in e
                            for e in errors), errors)


if __name__ == "__main__":
    unittest.main()
