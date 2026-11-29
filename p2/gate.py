"""Single-use records for a trusted-host offline verifier. No hardware output."""
import copy
import hmac
import math
import secrets
import sqlite3
import time
from contextlib import contextmanager

from .model import INPUT_ERRORS, scores, verify_model
from .study import qualified_decision
from .schema import Invalid, canonical, digest, identity, number


def mac(key, tag, value):
    if not isinstance(key, bytes) or len(key) < 32:
        raise Invalid("use a provisioned key of at least 32 bytes")
    return hmac.new(key, canonical([tag, value]), "sha256").hexdigest()


def _valid_capture(e, model):
    allowed = {"session", "id", "seq", "clock_id", "t_s", "quality", "E", "X",
               "source_kind", "context_id", "split"}
    if not isinstance(e, dict) or set(e) - allowed:
        raise Invalid("capture accepts only current, context and acquisition metadata")
    if e["source_kind"] != model["config"]["source_kind"] or e["clock_id"] != model["config"]["clock_id"]:
        raise Invalid("capture source or clock")
    return identity(e)


class Ledger:
    """SQLite serializes transitions. A separate owner token makes old pending rows unusable."""
    fields = ("token", "session", "trial", "seq", "owner", "model", "opened", "expires",
              "state", "bound")

    def __init__(self, db, key, model, expected, clock=time.monotonic):
        self.model = copy.deepcopy(verify_model(model, expected))
        self.pin, self.db, self.key, self.clock = expected, str(db), key, clock
        if self.db == ":memory:":
            raise Invalid("a persistent ledger path is required")
        self.owner = secrets.token_hex(16)
        mac(key, "key-check", [])
        with self.transaction() as con:
            con.execute("""CREATE TABLE IF NOT EXISTS rounds (
                token TEXT PRIMARY KEY, session TEXT NOT NULL, trial TEXT NOT NULL,
                seq INTEGER NOT NULL, owner TEXT NOT NULL, model TEXT NOT NULL,
                opened REAL NOT NULL, expires REAL NOT NULL, state TEXT NOT NULL,
                bound TEXT NOT NULL, tag TEXT NOT NULL,
                UNIQUE(session,trial), UNIQUE(session,seq))""")
            con.execute("CREATE TABLE IF NOT EXISTS ledger_key (tag TEXT PRIMARY KEY)")
            expected_tag = mac(key, "ledger-key", [])
            con.execute("INSERT INTO ledger_key SELECT ? WHERE NOT EXISTS (SELECT 1 FROM ledger_key)",
                        (expected_tag,))
            if con.execute("SELECT tag FROM ledger_key").fetchall()[0][0] != expected_tag:
                raise Invalid("ledger key mismatch")

    @contextmanager
    def transaction(self):
        con = sqlite3.connect(self.db, timeout=10, isolation_level=None)
        con.row_factory = sqlite3.Row
        try:
            con.execute("PRAGMA synchronous=FULL")
            con.execute("BEGIN IMMEDIATE")
            yield con
            con.commit()
        except BaseException:
            con.rollback()
            raise
        finally:
            con.close()

    def tag(self, rec):
        return mac(self.key, "round", [rec[k] for k in self.fields])

    def reserve(self, ident):
        session, trial, seq = ident
        now = number(self.clock(), "clock")
        rec = dict(token=secrets.token_hex(24), session=session, trial=trial, seq=seq,
                   owner=self.owner, model=self.pin, opened=now,
                   expires=now + self.model["config"]["deadline_s"], state="WAIT", bound="")
        if not math.isfinite(rec["expires"]):
            raise Invalid("deadline")
        with self.transaction() as con:
            top = con.execute("SELECT max(seq) FROM rounds WHERE session=?", (session,)).fetchone()[0]
            if top is not None and seq <= top:
                raise Invalid("duplicate or out-of-order acquisition")
            try:
                con.execute("INSERT INTO rounds VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                            tuple(rec[k] for k in self.fields) + (self.tag(rec),))
            except sqlite3.IntegrityError as err:
                raise Invalid("duplicate identity") from err
        return rec["token"]

    def read(self, con, token):
        row = con.execute("SELECT * FROM rounds WHERE token=?", (token,)).fetchone()
        if row is None or not hmac.compare_digest(row["tag"], self.tag(row)):
            raise Invalid("unknown or damaged record")
        if row["owner"] != self.owner or row["model"] != self.pin:
            raise Invalid("unavailable owner or model")
        return dict(row)

    def write(self, con, row, state, bound=None):
        row["state"] = state
        if bound is not None:
            row["bound"] = bound
        con.execute("UPDATE rounds SET state=?,bound=?,tag=? WHERE token=?",
                    (state, row["bound"], self.tag(row), row["token"]))

    def on_time(self, row):
        now = self.clock()
        return isinstance(now, (int, float)) and math.isfinite(now) and row["opened"] <= now <= row["expires"]

    def bind(self, token, commitment):
        with self.transaction() as con:
            row = self.read(con, token)
            valid = isinstance(commitment, str) and len(commitment) == 64
            valid = valid and all(ch in "0123456789abcdef" for ch in commitment)
            if row["state"] == "WAIT" and valid and self.on_time(row):
                self.write(con, row, "BOUND", commitment)
                return True
            if row["state"] in ("WAIT", "BOUND"):
                self.write(con, row, "CLOSED")
            return False

    def finish(self, token, assess):
        result = "UNVERIFIABLE"
        with self.transaction() as con:
            row = self.read(con, token)
            if row["state"] == "BOUND" and self.on_time(row):
                try:
                    result = assess(row)
                    if result not in ("ACCEPT", "REJECT", "UNVERIFIABLE") or not self.on_time(row):
                        result = "UNVERIFIABLE"
                except INPUT_ERRORS:
                    result = "UNVERIFIABLE"
            if row["state"] in ("WAIT", "BOUND"):
                self.write(con, row, "FINAL_" + result)
            else:
                result = "CLOSED"
        return {"decision": result, "allow_next": result == "ACCEPT"}


class LocalGate:
    """Keep E inside the logical acquisition role. Call in capture/bind/finalize order."""
    def __init__(self, model, expected_sha256, db, ledger_key, clock=time.monotonic):
        self._ledger = Ledger(db, ledger_key, model, expected_sha256, clock)
        self._private = {}

    def capture(self, e):
        snapshot = copy.deepcopy(e)
        ident = _valid_capture(snapshot, self._ledger.model)
        token = self._ledger.reserve(ident)
        self._private[token] = [snapshot, None]
        return token

    def bind(self, token, w):
        snapshot = copy.deepcopy(w)
        try:
            bound = digest(snapshot)
        except INPUT_ERRORS:
            bound = None
        # Store under the transaction lock so finalize cannot see a partial binding.
        with self._ledger.transaction() as con:
            row = self._ledger.read(con, token)
            record = self._private.get(token)
            if row["state"] == "WAIT" and record is not None and bound and self._ledger.on_time(row):
                record[1] = snapshot
                self._ledger.write(con, row, "BOUND", bound)
                return True
            if row["state"] in ("WAIT", "BOUND"):
                self._ledger.write(con, row, "CLOSED")
            self._private.pop(token, None)
            return False

    def finalize(self, token):
        def assess(row):
            e, w = self._private[token]
            if digest(w) != row["bound"]:
                return "UNVERIFIABLE"
            model = self._ledger.model
            return qualified_decision(model, e, scores(model, e, w)["p2"])
        result = self._ledger.finish(token, assess)
        self._private.pop(token, None)
        return result
