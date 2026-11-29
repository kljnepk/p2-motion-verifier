"""Run the verifier on JSONL exports or generate the offline demonstration."""
import argparse
import json
import secrets
import tempfile
from pathlib import Path

from .example import synthetic
from .gate import LocalGate
from .model import fit
from .study import evaluate, qualify


def load_rows(path):
    with Path(path).open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def dump(path, obj):
    with Path(path).open("x", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write("\n")


def demo(path, draws):
    path.mkdir(parents=True, exist_ok=False)
    summary = {}
    for label, coupling in [("coupled", .7), ("null", 0.)]:
        d = path / label
        d.mkdir()
        c, groups = synthetic(coupling)
        dump(d / "config.json", c)
        for name, group in groups.items():
            with (d / (name + ".jsonl")).open("x", encoding="utf-8") as f:
                for row in group:
                    f.write(json.dumps(row, allow_nan=False, separators=(",", ":")) + "\n")
        candidate = fit(groups["train"], groups["cal"], c)
        dump(d / "candidate.json", candidate)
        model = qualify(candidate, groups["qual"], candidate["sha256"])
        pin = model["sha256"]
        dump(d / "model.json", model)
        (d / "model.sha256").write_text(pin + "\n", encoding="utf-8")
        report = evaluate(model, groups["test"], pin, draws)
        with tempfile.TemporaryDirectory() as td:
            gate = LocalGate(model, pin, Path(td)/"gate.sqlite", secrets.token_bytes(32))
            gate_counts = {}
            for row in groups["test"]:
                token = gate.capture(row["capture"])
                if not gate.bind(token, row["motion"]):
                    raise RuntimeError("unexpected binding failure")
                outcome = gate.finalize(token)["decision"]
                gate_counts[outcome] = gate_counts.get(outcome, 0) + 1
            for state, count in report["qualified_decisions"].items():
                if count != gate_counts.get(state, 0):
                    raise RuntimeError("gate and offline scorer disagree")
        dump(d / "result.json", report)
        summary[label] = {k: report[k] for k in ("total", "counts", "qualified_decisions", "common_eligible_mse", "pairing_test")}
    dump(path / "summary.json", summary)
    print(json.dumps(summary, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest="cmd", required=True)
    dem = cmds.add_parser("demo")
    dem.add_argument("--out", type=Path, required=True)
    dem.add_argument("--draws", type=int, default=999)
    tr = cmds.add_parser("fit")
    for k in ("train", "cal", "config", "out"):
        tr.add_argument("--" + k, type=Path, required=True)
    q = cmds.add_parser("qualify")
    for k in ("model", "reference", "out"):
        q.add_argument("--"+k, type=Path, required=True)
    q.add_argument("--sha256", required=True)
    ev = cmds.add_parser("evaluate")
    for k in ("test", "model", "out"):
        ev.add_argument("--" + k, type=Path, required=True)
    ev.add_argument("--sha256", required=True, help="digest recorded when accepting the frozen model")
    ev.add_argument("--draws", type=int, default=999)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("choose a new output path")
    if args.cmd == "demo":
        demo(args.out, args.draws)
    elif args.cmd == "fit":
        m = fit(load_rows(args.train), load_rows(args.cal), json.loads(args.config.read_text()))
        dump(args.out, m)
        print(m["sha256"])
    elif args.cmd == "qualify":
        m = qualify(json.loads(args.model.read_text()), load_rows(args.reference), args.sha256)
        dump(args.out, m)
        print(m["sha256"])
    else:
        m = json.loads(args.model.read_text())
        dump(args.out, evaluate(m, load_rows(args.test), args.sha256, args.draws))


if __name__ == "__main__":
    main()
