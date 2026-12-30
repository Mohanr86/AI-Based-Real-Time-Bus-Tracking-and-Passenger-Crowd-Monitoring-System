"""Only train from completed trips. Never mix a trip across partitions."""

from pathlib import Path
from functools import lru_cache
from uuid import uuid4
import os
from backend.app.models import Trip, Arrival, Count, Prediction, Model

ROOT = Path(os.getenv("MODEL_DIR", "artifacts"))
TARGETS = ("eta", "occupancy", "boarded", "alighted")


def samples(s, kind):
    rows = []
    for trip in s.query(Trip).filter(Trip.end.isnot(None)).order_by(Trip.start):
        if kind in ("15min", "30min"):
            horizon = int(kind[:2]) * 60
            seen = set()
            for p in s.query(Prediction).filter_by(trip=trip.id):
                if p.ts in seen or p.features[3] < 0:
                    continue
                seen.add(p.ts)
                counts = (
                    s.query(Count)
                    .filter_by(trip=trip.id)
                    .filter(Count.ts > p.ts, Count.ts <= p.ts + horizon)
                    .order_by(Count.ts)
                    .all()
                )
                if (
                    counts
                    and counts[-1].ts >= p.ts + horizon - 30
                    and all(c.source.startswith("camera") for c in counts)
                ):
                    rows.append(
                        (
                            trip.id,
                            trip.start,
                            trip.end,
                            p.features[1:5] + p.features[6:],
                            [
                                counts[-1].total,
                                sum(c.boarded for c in counts),
                                sum(c.alighted for c in counts),
                            ],
                        )
                    )
            continue
        for a in s.query(Arrival).filter_by(trip=trip.id):
            preds = (
                s.query(Prediction)
                .filter_by(trip=trip.id, stop=a.stop)
                .filter(Prediction.ts < a.ts)
            )
            for p in preds:
                if kind == "eta":
                    rows.append(
                        (trip.id, trip.start, trip.end, p.features, [a.ts - p.ts])
                    )
                    continue
                if p.features[3] < 0:
                    continue
                counts = (
                    s.query(Count)
                    .filter_by(trip=trip.id)
                    .filter(Count.ts > p.ts, Count.ts <= a.ts + 30)
                    .order_by(Count.ts)
                    .all()
                )
                if (
                    counts
                    and counts[-1].ts >= a.ts - 30
                    and all(c.source.startswith("camera") for c in counts)
                ):
                    rows.append(
                        (
                            trip.id,
                            trip.start,
                            trip.end,
                            p.features,
                            [
                                counts[-1].total,
                                sum(c.boarded for c in counts),
                                sum(c.alighted for c in counts),
                            ],
                        )
                    )
    return rows


def fit(s, kind):
    import pandas as pd
    import joblib
    from sklearn.metrics import mean_absolute_error, root_mean_squared_error
    from xgboost import XGBRegressor
    from lightgbm import LGBMRegressor

    rows = samples(s, kind)
    trips = list(dict.fromkeys(r[1] for r in rows))
    if len(trips) < 20 or len(rows) < 200:
        return {"status": "Insufficient data", "rows": len(rows)}
    a, b = [trips[int(len(trips) * f)] for f in (0.7, 0.85)]
    splits = [
        [r for r in rows if lo <= r[1] and r[2] < hi]
        for lo, hi in [(0, a), (a, b), (b, float("inf"))]
    ]
    if min(map(len, splits)) < 20:
        return {"status": "Insufficient chronological coverage"}
    models = []
    metrics = {"sizes": list(map(len, splits))}

    def xy(part, j):
        return pd.DataFrame([r[3] for r in part]), [r[4][j] for r in part]

    for j, key in enumerate(["eta"] if kind == "eta" else TARGETS[1:]):
        X, y = xy(splits[0], j)
        factory = XGBRegressor if kind == "eta" else LGBMRegressor
        candidates = [
            factory(n_estimators=n, n_jobs=1, verbosity=0, random_state=42).fit(X, y)
            for n in (40, 100)
        ]
        V, v = xy(splits[1], j)
        model = min(candidates, key=lambda m: mean_absolute_error(v, m.predict(V)))
        T, t = xy(splits[2], j)
        pred = model.predict(T).clip(min=0)
        metrics[key] = dict(
            mae=float(mean_absolute_error(t, pred)),
            rmse=float(root_mean_squared_error(t, pred)),
        )
        if key == "eta":
            from statistics import median

            metrics[key]["median_absolute_error"] = float(median(abs(pred - t)))
        if key == "occupancy":
            from .evaluation import capacity_metrics

            metrics["over_capacity"] = capacity_metrics(
                t, pred, T.iloc[:, 2 if kind == "crowd" else 1]
            )
        models.append(model)
    version = uuid4().hex
    ROOT.mkdir(exist_ok=True, parents=True)
    joblib.dump(models, ROOT / (version + ".joblib"))
    s.add(Model(kind=kind, version=version, metrics=metrics, active=False))
    s.commit()
    return dict(status="Review before activation", version=version, metrics=metrics)


@lru_cache(maxsize=6)
def load(version):
    import joblib

    return joblib.load(ROOT / (version + ".joblib"))


def predict(version, features):
    if not version:
        return None
    import pandas as pd

    try:
        return [
            max(0, float(m.predict(pd.DataFrame([features]))[0])) for m in load(version)
        ]
    except Exception:
        import logging

        logging.getLogger(__name__).warning("Unable to infer with model %s", version)
        return None
