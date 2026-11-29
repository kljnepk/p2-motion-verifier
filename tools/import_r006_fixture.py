"""Adapt old synthetic fixtures only. Physical clock or command metadata must come from acquisition."""
import argparse
import json
from collections import Counter
from pathlib import Path


def adapt(rows, c):
    seq = Counter()
    for r in rows:
        if r["source_kind"] != "SYNTHETIC" or c["source_kind"] != "SYNTHETIC" or len(c["channels"]) != 1:
            raise ValueError("R006 timing reconstruction is defined only for scalar synthetic fixtures")
        if r["clock_id"] != c["clock_id"] or len(r["t_s"]) != c["n_samples"]:
            raise ValueError("use the original fixture clock and width")
        meta = {"id": r["id"], "session": r["session"], "seq": seq[r["session"]],
                "clock_id": r["clock_id"], "t_s": [v+c["first_sample_s"] for v in r["t_s"]],
                "quality": {"complete": r["quality"]["complete"], "saturated": r["quality"]["saturated"],
                            "time_error_s": r["quality"]["sync_error_s"]}}
        seq[r["session"]] += 1
        e = dict(meta, **{k: r[k] for k in ("context_id", "split", "source_kind", "X", "E")})
        w = dict(meta, W=r["W"], mask=[True], channels=c["channels"])
        yield {"capture": e, "motion": w, "label": "reference"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for k in ("input", "config", "out"):
        parser.add_argument("--"+k, type=Path, required=True)
    args = parser.parse_args()
    old = [json.loads(line) for line in args.input.read_text().splitlines() if line.strip()]
    converted = list(adapt(old, json.loads(args.config.read_text())))
    with args.out.open("x", encoding="utf-8") as f:
        for row in converted:
            f.write(json.dumps(row, allow_nan=False) + "\n")
