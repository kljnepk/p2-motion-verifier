import copy
import unittest

import numpy as np

from p2.acquisition import torque_current
from p2.example import synthetic
from p2.model import band_rms, fit, lag_matrix, quantile, ridge, scores, verify_model
from p2.schema import Invalid, digest, validate_config
from p2.study import evaluate


class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c, cls.g = synthetic()
        cls.m = fit(cls.g["train"], cls.g["cal"], cls.c)

    def setUp(self):
        self.r = copy.deepcopy(self.g["test"][0])
        self.e, self.w = self.r["capture"], self.r["motion"]

    def test_ridge_solution(self):
        x = np.arange(8.).reshape(4, 2)
        y = np.array([[1.], [3.], [0.], [4.]])
        scale = np.std(x, axis=0)
        z = x / scale
        reference = np.linalg.solve(z.T @ z + .01*np.eye(2), z.T @ y) / scale[:, None]
        np.testing.assert_allclose(ridge(x, y, .01), reference)

    def test_vary_terminal_E_does_not_change_prediction(self):
        before = scores(self.m, self.e, self.w)
        self.e["E"][-1] += 15
        self.assertEqual(before, scores(self.m, self.e, self.w))

    def test_strict_lag_indices(self):
        e = np.arange(15.)
        np.testing.assert_array_equal(lag_matrix(e, [1, 3])[0], [2., 0.])
        for lags in ([0], [-1], [True], [3, 1], [1, 1]):
            with self.subTest(lags=lags), self.assertRaises(Invalid):
                validate_config(dict(self.c, lags=lags))

    def test_band_only_not_total_rms(self):
        n = self.c["n_samples"]
        for k, present in [(4, True), (28, False)]:
            re = np.r_[np.sin(2*np.pi*k*np.arange(n-1)/(n-1)), 10.]
            self.assertEqual(band_rms(re, self.c) > .1, present)

    def test_in_band_threshold_independent_comparator(self):
        self.e["E"] = (np.asarray(self.e["X"]) @ self.m["fi"]).tolist()
        s = scores(self.m, self.e, self.w)
        self.assertEqual(s["p2"][1], "low_in_band_energy")
        self.assertIsNone(s["context"][1])

    def test_calibration_without_private_signal(self):
        rows = copy.deepcopy(self.g["cal"])
        for r in rows[:8]:
            r["capture"]["quality"] = dict(r["capture"]["quality"], complete=False)
        m = fit(self.g["train"], rows, self.c)
        self.assertEqual(m["thresholds"]["context"], self.m["thresholds"]["context"])
        self.assertEqual(m["calibration"]["eligible"], {"context": 48, "p2": 40})
        self.assertEqual(m["fir"], self.m["fir"])

    def test_context_needs_paired_training_support(self):
        rows = copy.deepcopy(self.g["train"])
        for r in rows:
            if r["capture"]["context_id"] == self.e["context_id"]:
                r["capture"]["quality"] = dict(r["capture"]["quality"], saturated=True)
        m = fit(rows, self.g["cal"], self.c)
        s = scores(m, self.e, self.w)
        self.assertIsNone(s["context"][1])
        self.assertEqual(s["p2"][1], "unknown_context")

    def test_unknown_context_stays_in_total(self):
        self.e["context_id"] = "other"
        r = evaluate(self.m, [self.r], self.m["sha256"], draws=3)
        self.assertEqual(r["counts"]["p2"]["UNVERIFIABLE"], 1)
        self.assertEqual(r["total"], 1)
        self.assertIsNone(r["pairing_test"]["paired_lower_tail_p"])

    def test_relative_clock_and_cumulative_uncertainty(self):
        self.w["t_s"] = [t + .00005 for t in self.w["t_s"]]
        self.e["quality"] = dict(self.e["quality"], time_error_s=.00004)
        self.w["quality"] = dict(self.w["quality"], time_error_s=.00004)
        self.assertEqual(scores(self.m, self.e, self.w)["p2"][1], "misaligned")

    def test_shifted_complete_window_and_sample_loss(self):
        self.w["t_s"] = [v + .002 for v in self.w["t_s"]]
        self.assertEqual(scores(self.m, self.e, self.w)["p2"][1], "outside_frozen_window")
        self.w["t_s"] = self.e["t_s"][:-1]
        self.assertEqual(scores(self.m, self.e, self.w)["p2"][1], "timestamps")

    def test_zero_start_and_other_clock(self):
        self.e["t_s"] = [x-self.c["first_sample_s"] for x in self.e["t_s"]]
        self.assertEqual(scores(self.m, self.e, self.w)["p2"][1], "start_or_grid")
        self.w["clock_id"] = "unapproved"
        self.assertEqual(scores(self.m, self.e, self.w)["context"][1], "clock")

    def test_nonfinite_missing_and_extreme_numbers(self):
        for W in ([float("nan")]*64, [1e308]*64, None, [True]*64, [0.]*63):
            with self.subTest(kind=str(W)[:10]):
                self.assertIsNone(scores(self.m, self.e, dict(self.w, W=W))["p2"][0])

    def test_unknown_shape_and_model_pin(self):
        corrupt = copy.deepcopy(self.m)
        corrupt["fw"] = []
        corrupt["sha256"] = digest({k:v for k,v in corrupt.items() if k != "sha256"})
        for pin in (self.m["sha256"], corrupt["sha256"]):
            with self.assertRaises(Invalid):
                verify_model(corrupt, pin)

    def test_schema_numeric_flags_and_range(self):
        for c in (dict(self.c, dt_s=True), dict(self.c, band_hz=[0, 5]),
                  dict(self.c, sync_tol_s=.002), dict(self.c, n_samples=64.0)):
            with self.assertRaises(Invalid):
                validate_config(c)
        self.e["X"][0][3] = 33.
        self.assertEqual(scores(self.m, self.e, self.w)["p2"][1], "outside_context_range")

    def test_session_leakage_and_repeated_identity(self):
        with self.assertRaises(Invalid):
            evaluate(self.m, [self.r, self.r], self.m["sha256"])
        self.e["session"] = self.m["train_sessions"][0]
        with self.assertRaises(Invalid):
            evaluate(self.m, [self.r], self.m["sha256"])
        cal = copy.deepcopy(self.g["cal"])
        cal[0]["capture"]["session"] = self.m["train_sessions"][0]
        with self.assertRaises(Invalid):
            fit(self.g["train"], cal, self.c)

    def test_order_statistic_insufficient(self):
        with self.assertRaises(Invalid):
            quantile([1, 2], .05)
        self.assertEqual(quantile(list(range(19)), .05), 18)

    def test_two_channels_order_mask_and_shape(self):
        c, g = synthetic(channels=2)
        m = fit(g["train"], g["cal"], c)
        e, w = g["test"][0]["capture"], g["test"][0]["motion"]
        self.assertIsNone(scores(m, e, w)["p2"][1])
        for change in (dict(mask=[True,False]), dict(channels=c["channels"][::-1]), dict(W=w["W"][:-1])):
            self.assertIsNone(scores(m, e, dict(w, **change))["p2"][0])

    def test_all_labels_and_partner_counts(self):
        self.r.update(label="documented_mismatch", partner_decision="UNVERIFIABLE")
        report = evaluate(self.m, [self.r], self.m["sha256"], draws=3)
        self.assertEqual(report["by_label"]["documented_mismatch"]["partner"]["UNVERIFIABLE"], 1)
        self.assertEqual(report["common_eligible"], 0)

    def test_pairing_excludes_missing_motion_and_singleton(self):
        rows = copy.deepcopy(self.g["test"][:2])
        del rows[0]["motion"]
        report = evaluate(self.m, rows, self.m["sha256"], draws=5)
        self.assertEqual(report["total"], 2)
        self.assertEqual(report["pairing_test"]["trials"], 0)
        self.assertEqual(report["counts"]["p2"]["UNVERIFIABLE"], 1)

    def test_coupled_and_null_reference(self):
        for coupling in (.7, 0):
            c, g = synthetic(coupling)
            m = fit(g["train"], g["cal"], c)
            out = evaluate(m, g["test"], m["sha256"], draws=99)
            gain = out["common_eligible_mse"]["relative_gain"]
            self.assertEqual(out["pairing_test"]["trials"], 72)
            if coupling:
                self.assertGreater(gain, .90)
                self.assertLessEqual(out["pairing_test"]["paired_lower_tail_p"], .02)
            else:
                self.assertLess(abs(gain), .02)
                self.assertGreater(out["pairing_test"]["paired_lower_tail_p"], .05)

    def test_measured_phase_transform(self):
        theta = np.linspace(-2, 2, 33)
        abc = -4*np.sin(theta[:, None] + np.array([0, -2*np.pi/3, 2*np.pi/3]))
        np.testing.assert_allclose(torque_current(abc, theta), 4., atol=1e-12)
        with self.assertRaises(Invalid):
            torque_current(abc[:, :2], theta)
