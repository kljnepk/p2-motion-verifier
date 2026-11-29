"""Offline two-role commitment transcript. Keys are provisioned outside messages."""
import copy
import hmac
import secrets
import time

from .gate import Ledger, _valid_capture, mac
from .model import scores, verify_model
from .study import qualified_decision
from .schema import Invalid, digest, identity


def commitment(side, ident, packet, salt):
    if not isinstance(salt, str) or len(salt) != 64 or any(c not in "0123456789abcdef" for c in salt):
        raise Invalid("salt")
    return digest(["P2-R007", side, list(ident), packet, salt])


def _authenticated(key, label, msg):
    snapshot = copy.deepcopy(msg)
    body = snapshot["body"]
    if not hmac.compare_digest(mac(key, label, body), snapshot["tag"]):
        raise Invalid(label + " authentication")
    return body


def _message(key, label, body):
    snapshot = copy.deepcopy(body)
    return {"body": snapshot, "tag": mac(key, label, snapshot)}


class Source:
    def __init__(self, model, pin, source_key, receipt_key):
        self._model = copy.deepcopy(verify_model(model, pin))
        if source_key == receipt_key:
            raise Invalid("provision distinct role keys")
        self._source, self._receipt = source_key, receipt_key
        self._pending = {}

    def prepare(self, e):
        e = copy.deepcopy(e)
        ident = _valid_capture(e, self._model)
        salt = secrets.token_hex(32)
        ce = commitment("E", ident, e, salt)
        body = {"id": list(ident), "model": self._model["sha256"], "ce": ce}
        self._pending[ce] = (body.copy(), e, salt)
        return _message(self._source, "source", copy.deepcopy(body))

    def open(self, receipt):
        body = _authenticated(self._receipt, "receipt", receipt)
        original, e, salt = self._pending[body["ce"]]
        if any(original[k] != body[k] for k in original):
            raise Invalid("receipt belongs to a different execution")
        del self._pending[body["ce"]]
        return {"E": e, "salt": salt}


class RemoteGate:
    def __init__(self, model, pin, db, ledger_key, source_key, receipt_key, clock=time.monotonic):
        if len({ledger_key, source_key, receipt_key}) != 3:
            raise Invalid("provision three distinct keys")
        self._ledger = Ledger(db, ledger_key, model, pin, clock)
        self._source, self._receipt = source_key, receipt_key
        self._intake = {}

    def register(self, source_message):
        body = copy.deepcopy(_authenticated(self._source, "source", source_message))
        session, trial, seq = body["id"]
        ident = identity(dict(session=session, id=trial, seq=seq))
        if body["model"] != self._ledger.pin:
            raise Invalid("remote model pin")
        ce = body["ce"]
        if not isinstance(ce, str) or len(ce) != 64 or any(c not in "0123456789abcdef" for c in ce):
            raise Invalid("source commitment")
        token = self._ledger.reserve(ident)
        self._intake[token] = body
        return token

    def bind(self, token, cw):
        if not self._ledger.bind(token, cw):
            self._intake.pop(token, None)
            return None
        # Only the transaction which committed BOUND can issue a receipt.
        # Decode the original authenticated body retained at registration.
        original = self._intake.get(token)
        if original is None:
            return None
        body = dict(original, token=token, cw=cw)
        return _message(self._receipt, "receipt", body)

    def finalize(self, token, e_opening, w, w_salt):
        def assess(row):
            orig = self._intake[token]
            ident = tuple(orig["id"])
            e = e_opening["E"]
            if identity(e) != ident or identity(w) != ident:
                return "UNVERIFIABLE"
            if (commitment("E", ident, e, e_opening["salt"]) != orig["ce"] or
                    commitment("W", ident, w, w_salt) != row["bound"]):
                return "UNVERIFIABLE"
            model = self._ledger.model
            return qualified_decision(model, e, scores(model, e, w)["p2"])
        # Snapshot once. Both the opening checks and the score use identical bytes.
        e_opening, w = copy.deepcopy(e_opening), copy.deepcopy(w)
        result = self._ledger.finish(token, assess)
        self._intake.pop(token, None)
        return result
