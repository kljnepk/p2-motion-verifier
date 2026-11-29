import copy
import secrets
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from p2.commitment import RemoteGate, Source, commitment
from p2.example import synthetic
from p2.gate import LocalGate
from p2.model import fit, scores, decision
from p2.study import qualify
from p2.schema import Invalid, identity


class GateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        c, g = synthetic()
        candidate = fit(g["train"], g["cal"], c)
        cls.m = qualify(candidate, g["qual"], candidate["sha256"])
        cls.r = next(row for row in g["test"] if decision(cls.m, scores(cls.m, row["capture"],
                          row["motion"])["p2"], "p2") == "ACCEPT")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p = Path(self.tmp.name)/"rounds.sqlite"
        self.key, self.sk, self.rk = [secrets.token_bytes(32) for _ in range(3)]
        self.e, self.w = copy.deepcopy(self.r["capture"]), copy.deepcopy(self.r["motion"])
        self.clock = [11.]
        self.pin = self.m["sha256"]
        self.g = self.new_gate()

    def new_gate(self):
        return LocalGate(self.m, self.pin, self.p, self.key, lambda: self.clock[0])

    def prepare_remote(self):
        self.src = Source(self.m, self.pin, self.sk, self.rk)
        self.rem = RemoteGate(self.m, self.pin, self.p, self.key, self.sk, self.rk,
                              lambda: self.clock[0])
        self.msg = self.src.prepare(self.e)
        self.t = self.rem.register(self.msg)
        self.salt = secrets.token_hex(32)
        self.cw = commitment("W", identity(self.w), self.w, self.salt)

    def test_only_final_decision_has_permission(self):
        t = self.g.capture(self.e)
        self.assertIs(self.g.bind(t, self.w), True)
        self.assertEqual(self.g.finalize(t), {"decision":"ACCEPT", "allow_next":True})
        self.assertFalse(self.g.bind(t, self.w))
        self.assertEqual(self.g.finalize(t), {"decision":"CLOSED", "allow_next":False})

    def test_early_final_closes(self):
        t = self.g.capture(self.e)
        self.assertFalse(self.g.finalize(t)["allow_next"])
        self.assertFalse(self.g.bind(t, self.w))

    def test_repeat_before_final_voids_trial(self):
        t = self.g.capture(self.e)
        self.assertTrue(self.g.bind(t, self.w))
        self.assertFalse(self.g.bind(t, self.w))
        self.assertFalse(self.g.finalize(t)["allow_next"])

    def test_snapshot_caller_mutation(self):
        t = self.g.capture(self.e)
        self.e["E"].clear()
        self.g.bind(t, self.w)
        self.w["W"].clear()
        self.assertTrue(self.g.finalize(t)["allow_next"])

    def test_wrong_physical_trial_ends_without_permission(self):
        t = self.g.capture(self.e)
        self.w["seq"] += 1
        self.g.bind(t, self.w)
        self.assertFalse(self.g.finalize(t)["allow_next"])

    def test_restart_and_identity_reuse(self):
        t = self.g.capture(self.e)
        self.g.bind(t, self.w)
        fresh = self.new_gate()
        with self.assertRaises(Invalid):
            fresh.finalize(t)
        with self.assertRaises(Invalid):
            fresh.capture(self.e)
        with self.assertRaises(Invalid):
            fresh.capture(dict(self.e, seq=self.e["seq"]+1))

    def test_duplicate_and_nonmonotone_acquisition(self):
        self.g.capture(dict(self.e, seq=10))
        for e in (dict(self.e, id="other", seq=9), dict(self.e, id="other", seq=10),
                  dict(self.e, seq=11)):
            with self.assertRaises(Invalid):
                self.g.capture(e)

    def test_different_source_clock_and_premature_W(self):
        for obj in (dict(self.e, source_kind="PHYSICAL"), dict(self.e, clock_id="unknown"),
                    dict(self.e, W=self.w["W"])):
            with self.assertRaises(Invalid):
                self.g.capture(obj)

    def test_deadline_before_bind_and_before_final(self):
        t = self.g.capture(self.e)
        self.clock[0] += 2
        self.assertFalse(self.g.bind(t, self.w))
        e = dict(self.e, session="test-next")
        t = self.g.capture(e)
        self.g.bind(t, dict(self.w, session=e["session"]))
        self.clock[0] += 2
        self.assertFalse(self.g.finalize(t)["allow_next"])

    def test_clock_rollback(self):
        t = self.g.capture(self.e)
        self.clock[0] -= 1
        self.assertFalse(self.g.bind(t, self.w))

    def test_saturated_motion_refused_even_if_otherwise_good(self):
        t = self.g.capture(self.e)
        self.w["quality"]["saturated"] = True
        self.g.bind(t, self.w)
        self.assertEqual(self.g.finalize(t)["decision"], "UNVERIFIABLE")

    def test_concurrent_submissions_void_before_final(self):
        t = self.g.capture(self.e)
        with ThreadPoolExecutor(4) as pool:
            outcome = list(pool.map(lambda _: self.g.bind(t, self.w), range(4)))
        self.assertEqual(sum(outcome), 1)
        self.assertFalse(self.g.finalize(t)["allow_next"])

    def test_concurrent_final_returns_permission_once(self):
        t = self.g.capture(self.e)
        self.g.bind(t, self.w)
        with ThreadPoolExecutor(4) as pool:
            states = list(pool.map(lambda _: self.g.finalize(t)["allow_next"], range(4)))
        self.assertEqual(sum(states), 1)

    def test_sibling_process_owners_cannot_reserve_same_identity(self):
        other = self.new_gate()
        def do(gate):
            try:
                gate.capture(self.e)
                return True
            except Invalid:
                return False
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(do, (self.g, other))), 1)

    def test_mac_and_key_check(self):
        t = self.g.capture(self.e)
        with sqlite3.connect(self.p) as db:
            db.execute("UPDATE rounds SET bound=? WHERE token=?", ("x", t))
        with self.assertRaises(Invalid):
            self.g.bind(t, self.w)
        with self.assertRaises(Invalid):
            LocalGate(self.m, self.pin, self.p, self.sk)

    def test_distributed_full_order_and_one_use(self):
        self.prepare_remote()
        receipt = self.rem.bind(self.t, self.cw)
        opening = self.src.open(receipt)
        self.assertTrue(self.rem.finalize(self.t, opening, self.w, self.salt)["allow_next"])
        self.assertFalse(self.rem.finalize(self.t, opening, self.w, self.salt)["allow_next"])
        with self.assertRaises((Invalid, KeyError)):
            self.src.open(receipt)

    def test_remote_invalid_receipt_cannot_open(self):
        self.prepare_remote()
        with self.assertRaises(Invalid):
            self.src.open(self.msg)
        rec = self.rem.bind(self.t, self.cw)
        rec["body"]["id"][2] += 1
        with self.assertRaises(Invalid):
            self.src.open(rec)

    def test_receipt_is_independent_of_bound_record(self):
        self.prepare_remote()
        receipt = self.rem.bind(self.t, self.cw)
        unchanged = copy.deepcopy(receipt)
        receipt["body"]["id"][2] += 1
        opened = self.src.open(unchanged)
        self.assertTrue(self.rem.finalize(self.t, opened, self.w, self.salt)["allow_next"])

    def test_remote_register_authenticated_before_w(self):
        self.prepare_remote()
        with self.assertRaises(Invalid):
            self.rem.register(self.msg)
        bad = copy.deepcopy(self.msg)
        bad["body"]["id"][2] += 1
        with self.assertRaises(Invalid):
            self.rem.register(bad)

    def test_remote_two_bindings_close(self):
        self.prepare_remote()
        receipt = self.rem.bind(self.t, self.cw)
        self.assertIsNone(self.rem.bind(self.t, self.cw))
        opened = self.src.open(receipt)
        self.assertFalse(self.rem.finalize(self.t, opened, self.w, self.salt)["allow_next"])

    def test_altered_e_opening(self):
        self.prepare_remote()
        op = self.src.open(self.rem.bind(self.t, self.cw))
        op["E"]["E"][0] = 0
        self.assertFalse(self.rem.finalize(self.t, op, self.w, self.salt)["allow_next"])

    def test_altered_w_opening(self):
        self.prepare_remote()
        op = self.src.open(self.rem.bind(self.t, self.cw))
        self.w["mask"] = [False]
        self.assertFalse(self.rem.finalize(self.t, op, self.w, self.salt)["allow_next"])

    def test_late_remote_opening(self):
        self.prepare_remote()
        op = self.src.open(self.rem.bind(self.t, self.cw))
        self.clock[0] += 3
        self.assertFalse(self.rem.finalize(self.t, op, self.w, self.salt)["allow_next"])

    def test_public_commitments_hide_repeated_fixture(self):
        s = Source(self.m, self.pin, self.sk, self.rk)
        a, b = s.prepare(self.e), s.prepare(self.e)
        self.assertNotEqual(a["body"]["ce"], b["body"]["ce"])
        self.assertEqual(set(a["body"]), {"id","ce","model"})
