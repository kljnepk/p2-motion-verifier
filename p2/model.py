"""Frozen context regressions, positive-lag FIR and separate calibration per arm."""
import copy
import hmac
import math
from collections import Counter

import numpy as np

from .schema import (Invalid, VERSION, alignment, array, common, current, digest,
                     identity, motion, number, texts, validate_config)

INPUT_ERRORS = (ValueError, TypeError, KeyError, OverflowError, FloatingPointError, IndexError)


def trials(rows, split):
    if not rows:
        raise Invalid("empty " + split)
    sessions, ids, counters = set(), set(), set()
    for row in rows:
        e = row["capture"]
        s, trial, seq = identity(e)
        if e["split"] != split or (s, trial) in ids or (s, seq) in counters:
            raise Invalid("split or duplicate in " + split)
        sessions.add(s)
        ids.add((s, trial))
        counters.add((s, seq))
    return sessions


def ridge(X, Y, penalty):
    # Training-only scaling. SVD avoids squaring the condition number.
    scale = np.std(X, axis=0)
    scale[scale < 1e-10] = 1
    u, s, vt = np.linalg.svd(X / scale, full_matrices=False)
    shrink = s / (s*s + penalty)
    return (vt.T @ (shrink[:, None] * (u.T @ Y))) / scale[:, None]


def lag_matrix(residual, lags):
    start = max(lags)
    return np.column_stack([residual[start-lag:len(residual)-lag] for lag in lags])


def band_rms(residual, c):
    # Only E samples with a possible successor in the fixed scoring window.
    v = residual[:len(residual)-min(c["lags"])]
    freq = np.fft.rfftfreq(len(v), c["dt_s"])
    band = (freq >= c["band_hz"][0]) & (freq <= c["band_hz"][1])
    spectrum = np.fft.rfft(v - np.mean(v))
    spectrum[~band] = 0
    selected = np.fft.irfft(spectrum, n=len(v))
    return float(np.sqrt(np.mean(selected**2)))


def quantile(scores, alpha):
    k = math.ceil((len(scores) + 1) * (1 - alpha))
    if not scores or k > len(scores):
        raise Invalid("too few eligible calibration trials for the chosen alpha")
    return sorted(scores)[k - 1]


def _supported(m, e, X, prefix=""):
    if e["context_id"] not in m[prefix + "contexts"]:
        raise Invalid("unknown_context")
    low, high = np.asarray(m[prefix + "X_min"]), np.asarray(m[prefix + "X_max"])
    margin = 1e-6 + .01 * (high - low)
    if np.any(X < low-margin) or np.any(X > high+margin):
        raise Invalid("outside_context_range")


def _mse(residual, scale):
    val = float(np.mean(np.square(residual / np.asarray(scale))))
    if not math.isfinite(val):
        raise Invalid("nonfinite_score")
    return val


def scores(m, e, w):
    """Per-arm (score or None, reason). The context comparator never reads E samples."""
    c = m["config"]
    out = {}
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        try:
            X = common(e, c)
            W = motion(e, w, c)
            _supported(m, e, X)
            k = max(c["lags"])
            target = (W - X @ m["fw"])[k:]
            out["context"] = (_mse(target, m["W_scale"]), None)
        except INPUT_ERRORS as err:
            return {a: (None, str(err) or "invalid") for a in ("context", "p2")}
        try:
            _supported(m, e, X, "p2_")
            alignment(e, w, c)
            re = current(e, c) - X @ m["fi"]
            if band_rms(re, c) < c["min_band_rms"]:
                raise Invalid("low_in_band_energy")
            predicted = lag_matrix(re, c["lags"]) @ m["fir"]
            out["p2"] = (_mse(target-predicted, m["W_scale"]), None)
        except INPUT_ERRORS as err:
            out["p2"] = (None, str(err) or "invalid")
    return out


def fit(train, cal, c):
    c = copy.deepcopy(validate_config(c))
    tr, ca = trials(train, "train"), trials(cal, "cal")
    if tr & ca:
        raise Invalid("train/cal session overlap")
    base, paired = [], []
    rejects = {"context": Counter(), "p2": Counter()}
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        for row in train:
            e, w = row["capture"], row["motion"]
            if e["source_kind"] != c["source_kind"]:
                raise Invalid("mixed training sources")
            try:
                X, W = common(e, c), motion(e, w, c)
            except INPUT_ERRORS as err:
                for counter in rejects.values():
                    counter[str(err)] += 1
                continue
            base.append((X, W, e["context_id"]))
            try:
                alignment(e, w, c)
                paired.append((X, W, current(e, c), e["context_id"]))
            except INPUT_ERRORS as err:
                rejects["p2"][str(err)] += 1
        if min(len(base), len(paired)) < 5:
            raise Invalid("at least five usable training executions per arm required")
        Xb = np.concatenate([b[0] for b in base])
        Wb = np.concatenate([b[1] for b in base])
        fw = ridge(Xb, Wb, c["ridge"])
        scale = np.std(Wb - Xb @ fw, axis=0)
        scale[scale < 1e-10] = 1.0
        Xp = np.concatenate([p[0] for p in paired])
        Ep = np.concatenate([p[2] for p in paired])
        fi = ridge(Xp, Ep[:, None], c["ridge"])[:, 0]
        features, outcomes, used_X, used_contexts = [], [], [], set()
        for X, W, E, context in paired:
            re = E - X @ fi
            if band_rms(re, c) < c["min_band_rms"]:
                rejects["p2"]["low_in_band_energy"] += 1
                continue
            used_X.append(X)
            used_contexts.add(context)
            features.append(lag_matrix(re, c["lags"]))
            outcomes.append((W-X @ fw)[max(c["lags"]):])
        if len(features) < 5:
            raise Invalid("too few in-band training executions")
        fir = ridge(np.concatenate(features), np.concatenate(outcomes), c["ridge"])
    p2_X = np.concatenate(used_X)
    m = {"p2_contexts": sorted(used_contexts), "p2_X_min": p2_X.min(0).tolist(),
         "p2_X_max": p2_X.max(0).tolist(), "schema": VERSION, "config": c, "fi": fi.tolist(), "fw": fw.tolist(),
         "fir": fir.tolist(), "W_scale": scale.tolist(), "X_min": Xb.min(0).tolist(),
         "X_max": Xb.max(0).tolist(), "contexts": sorted({b[2] for b in base}),
         "train_sessions": sorted(tr), "cal_sessions": sorted(ca),
         "train_digest": digest(train), "cal_digest": digest(cal),
         "training": {"total": len(train), "context": len(base), "p2": len(features),
                      "excluded": {k: dict(v) for k, v in rejects.items()}}}
    by_arm = {"context": [], "p2": []}
    excluded = {k: Counter() for k in by_arm}
    for row in cal:
        if row["capture"]["source_kind"] != c["source_kind"]:
            raise Invalid("mixed calibration sources")
        for arm, (score, why) in scores(m, row["capture"], row["motion"]).items():
            if why is None:
                by_arm[arm].append(score)
            else:
                excluded[arm][why] += 1
    m["calibration"] = {"total": len(cal), "eligible": {k: len(v) for k, v in by_arm.items()},
                        "excluded": {k: dict(v) for k, v in excluded.items()}}
    m["thresholds"] = {k: quantile(v, c["alpha"]) for k, v in by_arm.items()}
    m["sha256"] = digest(m)
    verify_model(m, m["sha256"])
    return m


def verify_model(m, expected):
    content = {k: v for k, v in m.items() if k != "sha256"}
    hashed = digest(content)
    if (not isinstance(expected, str) or not hmac.compare_digest(hashed, expected)
            or m.get("sha256") != hashed or m["schema"] != VERSION):
        raise Invalid("model version or pinned digest")
    c = validate_config(m["config"])
    nf, nw, nl = len(c["features"]), len(c["channels"]), len(c["lags"])
    for key, shape in {"fi": (nf,), "fw": (nf, nw), "fir": (nl, nw),
                       "W_scale": (nw,), "X_min": (nf,), "X_max": (nf,), "p2_X_min": (nf,), "p2_X_max": (nf,)}.items():
        array(m[key], shape, key)
    if np.any(np.asarray(m["W_scale"]) <= 0) or np.any(np.asarray(m["X_min"]) > m["X_max"]):
        raise Invalid("scale/range")
    if np.any(np.asarray(m["p2_X_min"]) > m["p2_X_max"]):
        raise Invalid("p2 range")
    for key in ("contexts", "p2_contexts", "train_sessions", "cal_sessions"):
        texts(m[key], key)
    if set(m["train_sessions"]) & set(m["cal_sessions"]):
        raise Invalid("session overlap")
    if "qualification" in m:
        q = m["qualification"]
        texts(q["sessions"], "qualification sessions")
        if (set(q["sessions"]) & set(m["train_sessions"] + m["cal_sessions"]) or
                set(q["contexts"]) != set(m["p2_contexts"])):
            raise Invalid("qualification scope or session overlap")
        if any(type(record["pass"]) is not bool for record in q["contexts"].values()):
            raise Invalid("qualification flag")
        parent = {k: v for k, v in content.items() if k != "qualification"}
        if digest(parent) != q["parent"]:
            raise Invalid("qualification parent")
    for arm in ("context", "p2"):
        if number(m["thresholds"][arm], arm) < 0:
            raise Invalid("negative threshold")
    return m


def decision(model, score, arm):
    value, why = score
    if why is not None:
        return "UNVERIFIABLE"
    return "ACCEPT" if value <= model["thresholds"][arm] else "REJECT"
