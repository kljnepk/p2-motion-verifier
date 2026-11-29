"""Deterministic software fixtures. Coupling is chosen, never measured."""
import numpy as np
from .schema import VERSION


def synthetic(coupling=.7, seed=2718, channels=1):
    names = ["load_speed", "load_accel"][:channels]
    if len(names) != channels or channels not in (1, 2):
        raise ValueError("one or two example channels")
    c = dict(schema=VERSION, source_kind="SYNTHETIC", clock_id="fixture-clock",
             features=["bias", "u", "planned_time", "preload_class"],
             feature_provenance="predetermined command, time and preload class",
             channels=names, units_E="A", units_W=["rad/s", "m/s^2"][:channels],
             n_samples=64, dt_s=.001, first_sample_s=.001, grid_tol_s=1e-7, sync_tol_s=.0001,
             lags=[1, 2, 3], band_hz=[16, 180], min_band_rms=.025,
             alpha=.05, ridge=.01, deadline_s=1.,
             qualification_policy=dict(min_gain=.05, family_alpha=.05, min_coverage=.8,
                                       min_sessions=3, min_pairs=24, draws=999))
    rng = np.random.default_rng(seed)
    groups = {}
    for split, sessions in [("train", 4), ("cal", 4), ("test", 6), ("qual", 6)]:
        out = []
        for sess in range(sessions):
            for i in range(12):
                n = c["n_samples"]
                grid = np.arange(1, n+1) * c["dt_s"]
                k = np.arange(n) / (n-1)
                X = np.column_stack([np.ones(n), np.sin(k*np.pi), k, np.full(n, i%2)])
                residual = rng.normal(0, .24, n)
                E = X @ [.2, .6, .1, .03] + residual
                lagged = np.r_[0, residual[:-1]]
                base = X @ [.3, 1.1, -.2, .08]
                W = [base + coupling*lagged + rng.normal(0, .045, n)]
                if channels == 2:
                    W.append(.4*base - .5*coupling*lagged + rng.normal(0, .035, n))
                meta = dict(session=f"{split}-{sess}", id=f"trial-{i}", seq=i,
                            clock_id=c["clock_id"], t_s=grid.tolist(),
                            quality=dict(complete=True, saturated=False, time_error_s=0.))
                e = dict(meta, E=E.tolist(), X=X.tolist(), context_id=f"move-A/load-{i%2}",
                         split=split, source_kind=c["source_kind"])
                w = dict(meta, W=np.column_stack(W).tolist(), channels=names.copy(), mask=[True]*channels)
                out.append({"capture": e, "motion": w, "label": "reference"})
        groups[split] = out
    return c, groups
