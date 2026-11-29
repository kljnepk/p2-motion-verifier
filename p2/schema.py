"""Input contract for one ordinary motion on a shared acquisition clock."""
import hashlib
import json
import math
from numbers import Real

import numpy as np


VERSION = "p2-r007/1"


class Invalid(ValueError):
    """The input, model or precondition is invalid."""


def canonical(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def text_field(value, label):
    if not isinstance(value, str) or not value.strip():
        raise Invalid(label)
    return value


def number(value, label):
    if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
        raise Invalid(label)
    return float(value)


def array(value, shape, label):
    try:
        raw = np.asarray(value)
        if raw.dtype.kind not in "ifu" or raw.shape != shape:
            raise Invalid(label)
        result = raw.astype(float, copy=False)
    except (TypeError, ValueError, OverflowError) as err:
        raise Invalid(label) from err
    if not np.isfinite(result).all():
        raise Invalid(label)
    return result


def texts(values, label):
    if not isinstance(values, list) or not values:
        raise Invalid(label)
    for val in values:
        text_field(val, label)
    if len(set(values)) != len(values):
        raise Invalid(label)


def validate_config(c):
    if c["schema"] != VERSION or c["source_kind"] not in ("SYNTHETIC", "PHYSICAL"):
        raise Invalid("schema/source_kind")
    for k in ("clock_id", "feature_provenance", "units_E"):
        text_field(c[k], k)
    for k in ("features", "channels"):
        texts(c[k], k)
    if len(c["units_W"]) != len(c["channels"]) or not isinstance(c["units_W"], list):
        raise Invalid("units_W")
    for unit in c["units_W"]:
        text_field(unit, "units_W")
    lags = c["lags"]
    if (not isinstance(lags, list) or not lags or any(type(j) is not int or j < 1 for j in lags)
            or lags != sorted(set(lags))):
        raise Invalid("lags must be distinct sorted positive integers")
    n = c["n_samples"]
    if type(n) is not int or n < max(lags) + 8:
        raise Invalid("n_samples")
    for k in ("dt_s", "first_sample_s", "deadline_s", "ridge", "min_band_rms", "alpha"):
        if number(c[k], k) <= 0:
            raise Invalid(k)
    if c["alpha"] >= 1:
        raise Invalid("alpha")
    dt = c["dt_s"]
    grid = number(c["grid_tol_s"], "grid_tol_s")
    sync = number(c["sync_tol_s"], "sync_tol_s")
    if not (0 <= grid < dt / 2 and 0 <= sync < min(lags) * (dt - grid)):
        raise Invalid("timing uncertainty can erase positive lag")
    low, high = array(c["band_hz"], (2,), "band_hz")
    bins = np.fft.rfftfreq(n - min(lags), dt)
    if not (0 < low < high <= 0.5/dt and np.any((bins >= low) & (bins <= high))):
        raise Invalid("no usable bins in band")
    q = c["qualification_policy"]
    for name in ("min_gain", "family_alpha", "min_coverage"):
        if not 0 < number(q[name], name) <= 1:
            raise Invalid(name)
    for name, low_bound in (("min_sessions", 2), ("min_pairs", 2), ("draws", 1)):
        if type(q[name]) is not int or q[name] < low_bound:
            raise Invalid(name)
    return c


def identity(rec):
    session = text_field(rec["session"], "session")
    trial = text_field(rec["id"], "id")
    seq = rec["seq"]
    if type(seq) is not int or not 0 <= seq < 2**63:
        raise Invalid("seq")
    return session, trial, seq


def common(e, c):
    identity(e)
    if e["source_kind"] != c["source_kind"] or e["clock_id"] != c["clock_id"]:
        raise Invalid("provenance_or_clock")
    text_field(e["context_id"], "context_id")
    return array(e["X"], (c["n_samples"], len(c["features"])), "X")


def time_grid(packet, c):
    if packet["clock_id"] != c["clock_id"]:
        raise Invalid("clock")
    grid = array(packet["t_s"], (c["n_samples"],), "timestamps")
    if grid[0] <= 0 or np.any(np.abs(np.diff(grid) - c["dt_s"]) > c["grid_tol_s"] + 1e-14):
        raise Invalid("start_or_grid")
    expected = c["first_sample_s"] + c["dt_s"] * np.arange(c["n_samples"])
    if np.max(np.abs(grid - expected)) > c["grid_tol_s"] + c["sync_tol_s"] + 1e-14:
        raise Invalid("outside_frozen_window")
    return grid


def quality(packet, c):
    q = packet["quality"]
    if type(q["complete"]) is not bool or type(q["saturated"]) is not bool:
        raise Invalid("quality_flags")
    if not q["complete"]:
        raise Invalid("incomplete")
    if q["saturated"]:
        raise Invalid("saturated")
    bound = number(q["time_error_s"], "time_error_s")
    if not 0 <= bound <= c["sync_tol_s"]:
        raise Invalid("sync_uncertain")
    return bound


def current(e, c):
    time_grid(e, c)
    quality(e, c)
    return array(e["E"], (c["n_samples"],), "E")


def motion(e, w, c):
    if identity(w) != identity(e):
        raise Invalid("wrong_execution")
    time_grid(w, c)
    quality(w, c)
    d = len(c["channels"])
    mask = w["mask"]
    if not isinstance(mask, list) or len(mask) != d or any(v is not True for v in mask):
        raise Invalid("fixed_full_channel_mask_required")
    if w["channels"] != c["channels"]:
        raise Invalid("channel_order")
    data = np.asarray(w["W"])
    if d == 1 and data.shape == (c["n_samples"],):
        data = data[:, None]
    return array(data, (c["n_samples"], d), "W")


def alignment(e, w, c):
    error = np.max(np.abs(time_grid(e, c) - time_grid(w, c))) + quality(e, c) + quality(w, c)
    if error > c["sync_tol_s"]:
        raise Invalid("misaligned")
