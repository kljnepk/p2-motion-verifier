"""Convert an aligned two-clock export with explicit sample slots to paired JSONL."""
import argparse
import csv
import json
import math
import sys
from itertools import groupby
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from p2.schema import Invalid, validate_config


def finite(value):
    value = float(value)
    if not math.isfinite(value):
        raise Invalid("nonfinite CSV field")
    return value


def flag(value):
    if value not in ("0", "1"):
        raise Invalid("CSV flag must be 0 or 1")
    return value == "1"


def convert(c, reader):
    validate_config(c)
    out, seen = [], set()
    for key, items in groupby(reader, key=lambda r: (r["session"], r["id"])):
        group = list(items)
        if key in seen:
            raise Invalid("non-contiguous execution in CSV")
        seen.add(key)
        def constant(k):
            values = {r[k] for r in group}
            if len(values) != 1:
                raise Invalid("changing metadata: " + k)
            return values.pop()
        ix = [int(r["sample"]) for r in group]
        if ix != sorted(set(ix)) or min(ix) < 0 or max(ix) >= c["n_samples"]:
            raise Invalid("sample slot order or bounds")
        full = len(ix) == c["n_samples"]
        meta = {"session": key[0], "id": key[1], "seq": int(constant("seq"))}
        def packet(side):
            err = [finite(r["err_"+side+"_s"]) for r in group]
            if min(err) < 0:
                raise Invalid("negative timing uncertainty")
            complete = [flag(r["complete_"+side]) for r in group]
            saturated = [flag(r["saturated_"+side]) for r in group]
            return dict(meta, clock_id=constant("clock_"+side),
                        t_s=[finite(r["t_"+side+"_s"]) for r in group],
                        quality={"complete": full and all(complete),
                                 "saturated": any(saturated),
                                 "time_error_s": max(err)})
        e = dict(packet("e"), source_kind=constant("source_kind"), split=constant("split"),
                 context_id=constant("context_id"), E=[finite(r["E"]) for r in group],
                 X=[[finite(r["x_"+f]) for f in c["features"]] for r in group])
        w = dict(packet("w"), channels=c["channels"], mask=[True]*len(c["channels"]),
                 W=[[finite(r["w_"+name]) for name in c["channels"]] for r in group])
        trial = dict(capture=e, motion=w, label=constant("label"))
        if "partner_decision" in group[0] and constant("partner_decision"):
            trial["partner_decision"] = constant("partner_decision")
        out.append(trial)
    if not out:
        raise Invalid("empty CSV")
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("config", "input", "out"):
        p.add_argument("--"+k, type=Path, required=True)
    args = p.parse_args()
    with args.input.open(newline="", encoding="utf-8-sig") as f:
        rows = convert(json.loads(args.config.read_text()), csv.DictReader(f))
    with args.out.open("x", encoding="utf-8") as dest:
        for row in rows:
            dest.write(json.dumps(row, allow_nan=False, separators=(",", ":")) + "\n")
