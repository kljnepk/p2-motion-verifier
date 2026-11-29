"""Recompute archived prediction-error summaries. Optionally verify against the private R006 ZIP."""
import argparse
import csv
import hashlib
import io
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean
from zipfile import ZipFile

import numpy as np

DATA = Path(__file__).resolve().parents[1] / "examples" / "evidence"
PARENT = "24ccafe2f5d15c5f6d91978312b028f792e3fba0242e622d78d7170c34341de6"
ARMS = ("baseline", "current", "future", "donor")


def rows(body):
    return list(csv.DictReader(io.StringIO(body)))


def summarize(k, u, null, eligible_gain):
    bench = {}
    for target in sorted({r["endpoint"] for r in k}):
        subset = [r for r in k if r["endpoint"] == target]
        means = {a: mean(float(r[a]) for r in subset) for a in ARMS}
        bench[target] = {"files": len(subset), "mean_nmse": means,
                         "relative_gain": 1 - means["current"]/means["baseline"]}
    base, full = (mean(float(r[key]) for r in u) for key in ("nmse_C", "nmse_C_plus_E"))
    ge = sum(float(r["gain_G_po_przestawieniu"]) >= eligible_gain for r in null)
    return {"K001": bench, "UCI": {"trials": len(u), "nmse_context": base, "nmse_with_E": full,
            "relative_gain": 1-full/base, "eligible_pair_gain": eligible_gain,
            "eligible_trials": sorted({int(r["liczba_kwalifikowanych"]) for r in null}),
            "permutations": len(null), "as_good_or_better": ge, "p": (1+ge)/(1+len(null))}}


def from_tables():
    k, u, null = [rows((DATA/p).read_text()) for p in ("k001.csv", "hydraulic_errors.csv",
                                                         "hydraulic_null.csv")]
    meta = json.loads((DATA/"metadata.json").read_text())
    return summarize(k, u, null, meta["uci_observed_gain_on_permutation_eligible_trials"])


def member(z, suffix):
    matches = [n for n in z.namelist() if n.endswith("/" + suffix)]
    if len(matches) != 1:
        raise ValueError("missing or ambiguous source member " + suffix)
    return z.read(matches[0])


def from_parent(path):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != PARENT:
            raise ValueError("wrong historical package")
    with ZipFile(path) as z:
        k_zip = member(z, "MIC_ABCR_R004_UCZCIWA_PROBA_2026-10-12.zip")
        u_zip = member(z, "MIC_ABCR_1ZIP_OCENA_DLA_WORK4_R001.zip")
    with ZipFile(io.BytesIO(k_zip)) as kzip:
        data = member(kzip, "results/predictions.npz")
    k = []
    with np.load(io.BytesIO(data), allow_pickle=False) as preds:
        for name in sorted(preds.files):
            if not name.endswith("__y"):
                continue
            prefix = name[:-3]
            condition, run, endpoint = prefix.split("__")
            if not 16 <= int(run) <= 20:
                continue
            y, var = preds[name], float(preds[prefix+"__var"])
            row = {"condition": condition, "record": run, "endpoint": endpoint}
            for a in ARMS:
                row[a] = float(np.mean(np.square(preds[prefix+"__"+a]-y))/var)
            k.append(row)
    with ZipFile(io.BytesIO(u_zip)) as uzip:
        u = rows(member(uzip, "błędy_testowe_na_cykl.csv").decode("utf-8-sig"))
        null = rows(member(uzip, "rozkład_null_przestawienia.csv").decode("utf-8-sig"))
        obs = json.loads(member(uzip, "wyniki_zamrozone.json"))["pair_specificity"]["actual_gain_on_eligible"]
    return summarize(k, u, null, obs)


def compare(a, b):
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(compare(v, b[k]) for k, v in a.items())
    if isinstance(a, float):
        return math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-12)
    return a == b


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", type=Path)
    args = parser.parse_args()
    summary = from_tables()
    if args.parent and not compare(summary, from_parent(args.parent)):
        raise SystemExit("archived predictions disagree with the included score tables")
    print(json.dumps(summary, indent=2))
