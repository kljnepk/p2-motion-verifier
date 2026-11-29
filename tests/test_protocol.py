import copy
import tempfile
import unittest
from pathlib import Path

from p2.example import synthetic
from p2.gate import LocalGate
from p2.model import fit
from p2.schema import Invalid
from p2.study import evaluate, qualify
from tools.evidence import from_tables
from tools.import_csv import convert
from tools.import_r006_fixture import adapt


class QualificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c, cls.g = synthetic()
        cls.m = fit(cls.g["train"], cls.g["cal"], cls.c)
        cls.approved = qualify(cls.m, cls.g["qual"], cls.m["sha256"])

    def test_candidate_cannot_give_permission(self):
        r = self.g["test"][0]
        with tempfile.TemporaryDirectory() as td:
            gate = LocalGate(self.m, self.m["sha256"], Path(td)/"rounds.db", bytes(range(32)))
            t = gate.capture(r["capture"])
            gate.bind(t, r["motion"])
            self.assertFalse(gate.finalize(t)["allow_next"])

    def test_independent_pass_and_negative_control(self):
        self.assertTrue(all(x["pass"] for x in self.approved["qualification"]["contexts"].values()))
        c, g = synthetic(0)
        m = fit(g["train"], g["cal"], c)
        q = qualify(m, g["qual"], m["sha256"])
        self.assertFalse(any(x["pass"] for x in q["qualification"]["contexts"].values()))
        r = evaluate(q, g["test"], q["sha256"], draws=5)
        self.assertEqual(r["qualified_decisions"]["UNVERIFIABLE"], 72)
        self.assertEqual(r["by_label"]["reference"]["qualified"]["UNVERIFIABLE"], 72)

    def test_unseen_context_never_gets_qualification_by_inheritance(self):
        one = [r for r in self.g["qual"] if r["capture"]["context_id"].endswith("0")]
        m = qualify(self.m, one, self.m["sha256"])
        flag = m["qualification"]["contexts"]["move-A/load-1"]["pass"]
        self.assertFalse(flag)
        group = [r for r in self.g["test"] if r["capture"]["context_id"].endswith("1")]
        self.assertEqual(evaluate(m, group, m["sha256"], draws=3)["qualified_decisions"]["ACCEPT"], 0)

    def test_insufficient_independent_sessions(self):
        g = self.g["qual"][:12]
        q = qualify(self.m, g, self.m["sha256"])
        self.assertFalse(any(x["pass"] for x in q["qualification"]["contexts"].values()))

    def test_refit_requires_new_study_and_split(self):
        with self.assertRaises(Invalid):
            qualify(self.approved, self.g["qual"], self.approved["sha256"])
        with self.assertRaises(Invalid):
            qualify(self.m, self.g["test"], self.m["sha256"])
        row = copy.deepcopy(self.g["test"][0])
        row["capture"]["session"] = self.approved["qualification"]["sessions"][0]
        with self.assertRaises(Invalid):
            evaluate(self.approved, [row], self.approved["sha256"])

    def test_qualification_labels_need_reference(self):
        wrong = copy.deepcopy(self.g["qual"][:1])
        wrong[0]["label"] = "documented_mismatch"
        with self.assertRaises(Invalid):
            qualify(self.m, wrong, self.m["sha256"])

    def test_new_qualified_pin_required(self):
        with self.assertRaises(Invalid):
            evaluate(self.approved, self.g["test"], self.m["sha256"])

    def test_prior_numeric_results(self):
        s = from_tables()
        self.assertEqual(s["UCI"]["as_good_or_better"],847)
        self.assertAlmostEqual(s["K001"]["speed_change"]["relative_gain"],-3.74134712655,places=8)

    def csv_rows(self):
        r = self.g["test"][0]
        e, w = r["capture"], r["motion"]
        out = []
        for i in range(self.c["n_samples"]):
            d = {k:str(e[k]) for k in ("session","id","seq","source_kind","split","context_id")}
            d.update(sample=str(i), label="reference", E=str(e["E"][i]), w_load_speed=str(w["W"][i][0]))
            for f, v in zip(self.c["features"], e["X"][i]):
                d["x_"+f] = str(v)
            for side, packet in (("e",e),("w",w)):
                d.update({f"clock_{side}":packet["clock_id"], f"t_{side}_s":str(packet["t_s"][i]),
                          f"err_{side}_s":"0",f"complete_{side}":"1",f"saturated_{side}":"0"})
            out.append(d)
        return out

    def test_csv_lossless_roundtrip_and_missing_slot(self):
        rows = self.csv_rows()
        self.assertEqual(convert(self.c, rows)[0], self.g["test"][0])
        converted = convert(self.c, rows[:-1])[0]
        self.assertFalse(converted["motion"]["quality"]["complete"])
        self.assertEqual(len(converted["motion"]["W"]), self.c["n_samples"]-1)

    def test_csv_negative_error_and_duplicate_slot(self):
        rows = self.csv_rows()
        rows[1]["err_e_s"] = "-0.001"
        with self.assertRaises(Invalid):
            convert(self.c, rows)
        rows[1] = rows[0]
        with self.assertRaises(Invalid):
            convert(self.c, rows)

    def test_r006_fixture_adapter_never_fills_physical_clock(self):
        with self.assertRaises(ValueError):
            list(adapt([{"source_kind":"PHYSICAL"}], self.c))
        old = dict(self.g["test"][0]["capture"], W=[0.5]*64, t_s=[i*.001 for i in range(64)],
                   quality=dict(complete=True, saturated=False, sync_error_s=0.))
        row = list(adapt([old], self.c))[0]
        self.assertEqual(row["motion"]["t_s"][0], self.c["first_sample_s"])
        self.assertNotIn("W", row["capture"])
