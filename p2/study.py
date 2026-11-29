"""Held-out assessment and a conditional, within-session pairing test."""
import copy
from collections import Counter, defaultdict

import numpy as np

from .model import decision, scores, trials, verify_model
from .schema import Invalid, digest


def evaluate(model, test, pin, draws=999, seed=1709):
    return _assess_set(model, test, pin, "test", draws, seed)


def _assess_set(model, test, pin, split, draws, seed):
    verify_model(model, pin)
    if type(draws) is not int or draws < 1:
        raise Invalid("draws must be positive")
    sessions = trials(test, split)
    if sessions & set(model["train_sessions"] + model["cal_sessions"] + model.get("qualification", {}).get("sessions", [])):
        raise Invalid("evaluation session used in training or calibration")
    counts = {k: Counter() for k in ("context", "p2")}
    reasons = {k: Counter() for k in counts}
    labelled = defaultdict(lambda: defaultdict(Counter))
    blocks = defaultdict(list)
    all_pairs = []
    gated = Counter()
    matched_base, matched_sessions = [], set()
    session_counts = defaultdict(Counter)
    for row in test:
        e, w = row["capture"], row.get("motion", {})
        label = row.get("label", "unlabelled")
        if label not in ("reference", "documented_mismatch", "unlabelled"):
            raise Invalid("unknown evaluation label")
        partner = row.get("partner_decision")
        if partner is not None:
            if partner not in ("ACCEPT", "REJECT", "UNVERIFIABLE"):
                raise Invalid("unknown partner decision")
            labelled[label]["partner"][partner] += 1
            session_counts[e["session"]][label + "_partner_" + partner] += 1
        result = scores(model, e, w)
        state = qualified_decision(model, e, result["p2"])
        gated[state] += 1
        labelled[label]["qualified"][state] += 1
        session_counts[e["session"]][label + "_qualified_" + state] += 1
        for arm, pair in result.items():
            state = decision(model, pair, arm)
            counts[arm][state] += 1
            labelled[label][arm][state] += 1
            session_counts[e["session"]][label + "_" + arm + "_" + state] += 1
            if pair[1] is not None:
                reasons[arm][pair[1]] += 1
        if label == "reference" and all(pair[1] is None for pair in result.values()):
            all_pairs.append([result[a][0] for a in ("context", "p2")])
            # Only exchange the identity of the current trace across comparable executions.
            # Exact planned trajectories, clocks, grids and quality are held constant.
            key = (e["session"], e["context_id"], digest([e["X"], e["clock_id"], e["t_s"],
                   w["t_s"], e["quality"], w["quality"], w["channels"], w["mask"]]))
            blocks[key].append(row)
    matrices = []
    for group in blocks.values():
        if len(group) < 2:
            continue
        matched_sessions.add(group[0]["capture"]["session"])
        matched_base.extend(scores(model, row["capture"], row["motion"])["context"][0] for row in group)
        matrix = []
        for target in group:
            line = []
            for donor in group:
                # Archive-only permutation of a measurement within a matched block.
                e = dict(target["capture"], E=donor["capture"]["E"])
                score, reason = scores(model, e, target["motion"])["p2"]
                if reason is not None:
                    raise Invalid("non-exchangeable block: " + reason)
                line.append(score)
            matrix.append(line)
        matrices.append(np.asarray(matrix))
    n = sum(len(m) for m in matrices)
    pairing = {"trials": n, "blocks": len(matrices), "matched_sessions": len(matched_sessions),
               "matched_relative_gain": None, "draws": draws, "seed": seed,
               "paired_lower_tail_p": None, "observed_mse": None, "mean_permuted_mse": None}
    if n:
        observed_sum = sum(np.trace(mat) for mat in matrices)
        rng = np.random.default_rng(seed)
        null = np.zeros(draws)
        for matrix in matrices:
            idx = np.arange(len(matrix))
            for j in range(draws):
                null[j] += matrix[idx, rng.permutation(idx)].sum()
        # Include ties and the observed arrangement in Monte Carlo calibration.
        base_sum = sum(matched_base)
        pairing.update(matched_relative_gain=float(1-observed_sum/base_sum) if base_sum > 0 else None,
                       paired_lower_tail_p=float((1 + np.count_nonzero(null <= observed_sum + 1e-12))
                                                / (draws + 1)),
                       observed_mse=float(observed_sum/n), mean_permuted_mse=float(null.mean()/n))
    mse = None
    if all_pairs:
        cm, pm = np.mean(all_pairs, axis=0)
        mse = {"context": float(cm), "p2": float(pm),
               "relative_gain": float(1-pm/cm) if cm > 0 else None}
    return {"scope": model["config"]["source_kind"] + "_RECORDED_PAIRS",
            "model_sha256": pin, "total": len(test), "sessions": sorted(sessions),
            "counts": {a: {s: counter[s] for s in ("ACCEPT", "REJECT", "UNVERIFIABLE")}
                       for a, counter in counts.items()},
            "reasons": {a: dict(v) for a, v in reasons.items()},
            "per_session": {a: dict(v) for a, v in session_counts.items()},
            "qualified_decisions": {state: gated[state] for state in ("ACCEPT", "REJECT", "UNVERIFIABLE")},
            "by_label": {k: {arm: dict(v) for arm, v in arms.items()}
                         for k, arms in labelled.items()},
            "common_eligible": len(all_pairs), "common_eligible_mse": mse, "pairing_test": pairing}


def qualified_decision(model, capture, score):
    qualification = model.get("qualification", {})
    contexts = qualification.get("contexts", {})
    known_sessions = model["train_sessions"] + model["cal_sessions"] + qualification.get("sessions", [])
    context = capture.get("context_id")
    if (not isinstance(context, str) or capture.get("session") in known_sessions
            or not contexts.get(context, {}).get("pass")):
        return "UNVERIFIABLE"
    return decision(model, score, "p2")


def qualify(model, rows, expected):
    """Fix qualification on further reference sessions once, before prospective evaluation."""
    verify_model(model, expected)
    if "qualification" in model:
        raise Invalid("already qualified; start a new study to change a model")
    sessions = trials(rows, "qual")
    if sessions & set(model["train_sessions"] + model["cal_sessions"]):
        raise Invalid("qualification sessions overlap")
    if any(row.get("label") != "reference" for row in rows):
        raise Invalid("qualification requires independently designated reference records")
    if any(row["capture"]["source_kind"] != model["config"]["source_kind"] for row in rows):
        raise Invalid("qualification source")
    policy = model["config"]["qualification_policy"]
    alpha = policy["family_alpha"] / len(model["p2_contexts"])
    contexts = {}
    for context in model["p2_contexts"]:
        group = [r for r in rows if r["capture"]["context_id"] == context]
        if not group:
            contexts[context] = {"pass": False, "reason": "no_reference_trials"}
            continue
        report = _assess_set(model, group, expected, "qual", policy["draws"], 1709)
        pairing = report["pairing_test"]
        gain, p = pairing["matched_relative_gain"], pairing["paired_lower_tail_p"]
        coverage = pairing["trials"]/len(group)
        passed = (coverage >= policy["min_coverage"] and pairing["trials"] >= policy["min_pairs"]
                  and pairing["matched_sessions"] >= policy["min_sessions"] and gain is not None
                  and gain >= policy["min_gain"] and p is not None and p <= alpha)
        contexts[context] = {"pass": bool(passed), "total": len(group), "matched_coverage": coverage,
                             "alpha_per_context": alpha, "pairing": pairing}
    m = copy.deepcopy(model)
    del m["sha256"]
    m["qualification"] = {"parent": expected, "sessions": sorted(sessions),
                          "input_digest": digest(rows), "contexts": contexts,
                          "total": len(rows),
                          "out_of_scope": sum(row["capture"]["context_id"] not in contexts for row in rows)}
    m["sha256"] = digest(m)
    verify_model(m, m["sha256"])
    return m
