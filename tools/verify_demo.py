"""Compare a seeded demonstration with the included benchmark, allowing numeric roundoff."""
import json
import math
import sys
from pathlib import Path


def equivalent(a, b):
    if isinstance(a, dict):
        return isinstance(b, dict) and a.keys() == b.keys() and all(equivalent(v,b[k]) for k,v in a.items())
    if isinstance(a, float):
        return isinstance(b, (float, int)) and math.isclose(a,b,rel_tol=2e-8,abs_tol=1e-12)
    return a == b


if __name__ == "__main__":
    reference = Path(__file__).resolve().parents[1]/"examples"/"expected_demo.json"
    actual = json.loads(Path(sys.argv[1]).read_text())
    if not equivalent(json.loads(reference.read_text()), actual):
        raise SystemExit("demonstration differs from reference")
    print("Seeded coupled and null controls match the reference.")
