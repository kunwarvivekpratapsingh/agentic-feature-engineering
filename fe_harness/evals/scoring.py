"""Feature scoring: MI, shuffle-baseline correlation, fold stability, redundancy.

Pure Python (numpy / pandas / scipy / sklearn-stats). No model training.
"""
from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.feature_selection import (
    mutual_info_classif,
    mutual_info_regression,
)


def _coerce_numeric(s: pd.Series) -> pd.Series:
    """Coerce a feature to numeric. Categoricals are factorised."""
    if pd.api.types.is_numeric_dtype(s):
        return s.astype(float)
    if pd.api.types.is_bool_dtype(s):
        return s.astype(float)
    if pd.api.types.is_datetime64_any_dtype(s):
        return s.view("int64").astype(float)
    codes, _ = pd.factorize(s, sort=True)
    out = pd.Series(codes, index=s.index, dtype=float)
    out[out < 0] = np.nan
    return out


def _safe_corr(x: pd.Series, y: pd.Series) -> float:
    mask = x.notna() & y.notna()
    if mask.sum() < 5:
        return 0.0
    xv, yv = x[mask].values, y[mask].values
    if np.std(xv) == 0 or np.std(yv) == 0:
        return 0.0
    return float(abs(stats.pearsonr(xv, yv).statistic))


def _mutual_info(x: pd.Series, y: pd.Series, task_type: str,
                 seed: int) -> float:
    mask = x.notna() & y.notna()
    if mask.sum() < 10:
        return 0.0
    xv = x[mask].values.reshape(-1, 1)
    yv = y[mask].values
    try:
        if task_type == "classification":
            yi = pd.Categorical(yv).codes
            return float(mutual_info_classif(
                xv, yi, random_state=seed, discrete_features=False)[0])
        return float(mutual_info_regression(
            xv, yv, random_state=seed, discrete_features=False)[0])
    except Exception:
        return 0.0


def _shuffle_baseline_corr(x: pd.Series, y: pd.Series,
                           n_shuffles: int, seed: int) -> float:
    """Mean |corr| after shuffling x; subtracting from real corr = lift."""
    mask = x.notna() & y.notna()
    if mask.sum() < 10:
        return 0.0
    rng = np.random.default_rng(seed)
    xv, yv = x[mask].values.copy(), y[mask].values
    if np.std(yv) == 0:
        return 0.0
    base = []
    for _ in range(n_shuffles):
        rng.shuffle(xv)
        if np.std(xv) == 0:
            continue
        base.append(abs(stats.pearsonr(xv, yv).statistic))
    return float(np.mean(base)) if base else 0.0


def _fold_indices(n: int, cv_folds: int, cv_strategy: str,
                  time_index: Optional[pd.Series],
                  seed: int) -> list[np.ndarray]:
    """Yield row-index arrays per fold (eval set, not train)."""
    idx = np.arange(n)
    if cv_strategy == "time_based" and time_index is not None:
        order = np.argsort(time_index.values)
        chunks = np.array_split(order, cv_folds)
        return chunks
    rng = np.random.default_rng(seed)
    perm = rng.permutation(idx)
    return [np.array(c) for c in np.array_split(perm, cv_folds)]


def score_feature(
    name: str, x: pd.Series, y: pd.Series, *,
    task_type: str = "classification",
    cv_folds: int = 5,
    cv_strategy: str = "kfold",
    time_index: Optional[pd.Series] = None,
    random_seed: int = 42,
    shuffle_n: int = 8,
) -> dict:
    xn = _coerce_numeric(x)
    yn = _coerce_numeric(y) if task_type != "classification" else y

    mi = _mutual_info(xn, yn if task_type != "classification" else _coerce_numeric(yn),
                      task_type, random_seed)
    corr = _safe_corr(xn, _coerce_numeric(y))
    baseline = _shuffle_baseline_corr(xn, _coerce_numeric(y), shuffle_n, random_seed)
    corr_lift = max(0.0, corr - baseline)

    # Fold stability: per-fold |corr|, then CV = std / (|mean| + eps)
    folds = _fold_indices(len(xn), cv_folds, cv_strategy, time_index, random_seed)
    fold_corrs = []
    for f in folds:
        if len(f) < 5:
            continue
        c = _safe_corr(xn.iloc[f], _coerce_numeric(y).iloc[f])
        fold_corrs.append(c)
    if fold_corrs:
        mean_c = float(np.mean(fold_corrs))
        std_c = float(np.std(fold_corrs))
        stability = 1.0 / (1.0 + (std_c / (abs(mean_c) + 1e-6)))
    else:
        stability = 0.0

    n_nan = int(xn.isna().sum())
    n = int(len(xn))
    nan_ratio = n_nan / max(n, 1)
    n_unique = int(xn.nunique(dropna=True))

    # Composite score (normalised, weighted)
    composite = float(
        0.50 * min(mi, 1.0)
        + 0.30 * corr_lift
        + 0.20 * stability
        - 0.10 * nan_ratio
    )

    return {
        "name": name,
        "mi": round(mi, 6),
        "abs_corr": round(corr, 6),
        "shuffle_corr": round(baseline, 6),
        "corr_lift": round(corr_lift, 6),
        "fold_corrs": [round(c, 4) for c in fold_corrs],
        "stability": round(stability, 6),
        "nan_ratio": round(nan_ratio, 6),
        "n_unique": n_unique,
        "composite": round(composite, 6),
    }


def _redundancy_prune(scored: list[dict],
                      feature_frames: dict[str, pd.Series],
                      corr_threshold: float = 0.95) -> list[dict]:
    """Mark redundant features (high pairwise abs corr to a higher-scored one)."""
    scored = sorted(scored, key=lambda d: d["composite"], reverse=True)
    kept_series: dict[str, pd.Series] = {}
    for item in scored:
        name = item["name"]
        s = _coerce_numeric(feature_frames[name])
        redundant_with = None
        max_corr = 0.0
        for kept_name, kept_s in kept_series.items():
            c = _safe_corr(s, kept_s)
            if c > max_corr:
                max_corr = c
                if c >= corr_threshold:
                    redundant_with = kept_name
        item["redundant_with"] = redundant_with
        item["max_corr_with_kept"] = round(max_corr, 6)
        item["retained"] = redundant_with is None
        if item["retained"]:
            kept_series[name] = s
    return scored


def rank_all(*, features: dict[str, pd.Series], y: pd.Series,
             task_type: str = "classification",
             cv_folds: int = 5, cv_strategy: str = "kfold",
             time_index: Optional[pd.Series] = None,
             random_seed: int = 42) -> list[dict]:
    scored: list[dict] = []
    for name, s in features.items():
        sc = score_feature(
            name, s, y, task_type=task_type, cv_folds=cv_folds,
            cv_strategy=cv_strategy, time_index=time_index,
            random_seed=random_seed,
        )
        scored.append({"name": name, "scores": sc})

    # Pull composite up for redundancy sort
    flat = [{**item["scores"], "name": item["name"]} for item in scored]
    pruned = _redundancy_prune(flat, features)

    pruned_by_name = {p["name"]: p for p in pruned}
    final = []
    for item in scored:
        p = pruned_by_name[item["name"]]
        item["scores"].update({
            "redundant_with": p["redundant_with"],
            "max_corr_with_kept": p["max_corr_with_kept"],
            "retained": p["retained"],
        })
        final.append(item)
    final.sort(key=lambda d: (not d["scores"]["retained"],
                              -d["scores"]["composite"]))
    return final
