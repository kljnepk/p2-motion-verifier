"""Run a local and a two-role verification on the same generated measurement."""
import secrets
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from p2.commitment import RemoteGate, Source, commitment
from p2.example import synthetic
from p2.gate import LocalGate
from p2.model import fit
from p2.schema import identity
from p2.study import qualify


def main():
    cfg, g = synthetic()
    candidate = fit(g["train"], g["cal"], cfg)
    model = qualify(candidate, g["qual"], candidate["sha256"])
    pin = model["sha256"]
    e, w = g["test"][0]["capture"], g["test"][0]["motion"]
    with tempfile.TemporaryDirectory() as td:
        # Independent demo ledgers represent two alternative architectures.
        local = LocalGate(model, pin, Path(td)/"local.sqlite", secrets.token_bytes(32))
        token = local.capture(e)
        if not local.bind(token, w):
            raise RuntimeError("local binding failed")
        first = local.finalize(token)
        key_a, key_b, key_db = [secrets.token_bytes(32) for _ in range(3)]
        source = Source(model, pin, key_a, key_b)
        verifier = RemoteGate(model, pin, Path(td)/"remote.sqlite", key_db, key_a, key_b)
        token = verifier.register(source.prepare(e))
        w_salt = secrets.token_hex(32)
        receipt = verifier.bind(token, commitment("W", identity(w), w, w_salt))
        if receipt is None:
            raise RuntimeError("remote binding failed")
        second = verifier.finalize(token, source.open(receipt), w, w_salt)
        if first != second:
            raise RuntimeError("role decisions disagree")
        print({"local": first, "two_role": second})


if __name__ == "__main__":
    main()
