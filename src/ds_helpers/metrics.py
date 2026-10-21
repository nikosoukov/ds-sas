"""Model evaluation and drift metrics for the credit-risk demo."""

from __future__ import annotations

import numpy as np
from sklearn.metrics import average_precision_score, log_loss, roc_auc_score, roc_curve


def ks_statistic(y_true, y_score) -> float:
    """Kolmogorov-Smirnov statistic: the maximum gap between the cumulative score distributions
    of positives and negatives. Perfect separation gives 1.0.
    """
    fpr, tpr, _ = roc_curve(np.asarray(y_true), np.asarray(y_score))
    return float(np.max(tpr - fpr))


def evaluate_binary(y_true, y_score) -> dict:
    """AUC, PR-AUC, log loss, KS and sizes for a binary classifier on a held-out set."""
    y = np.asarray(y_true).astype(int)
    p = np.clip(np.asarray(y_score, dtype=float), 1e-15, 1 - 1e-15)
    return {
        "auc": float(roc_auc_score(y, p)),
        "pr_auc": float(average_precision_score(y, p)),
        "log_loss": float(log_loss(y, p)),
        "ks": ks_statistic(y, p),
        "n": int(len(y)),
        "base_rate": float(y.mean()),
    }


def population_stability_index(expected, actual, bins: int = 10) -> float:
    """PSI between a reference score distribution and a new one.

    Bin edges come from the reference quantiles. Empty bins get a small floor so the log stays finite.
    """
    exp_arr = np.asarray(expected, dtype=float)
    act_arr = np.asarray(actual, dtype=float)
    edges = np.unique(np.quantile(exp_arr, np.linspace(0, 1, bins + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    exp_pct = np.histogram(exp_arr, bins=edges)[0] / len(exp_arr)
    act_pct = np.histogram(act_arr, bins=edges)[0] / len(act_arr)
    floor = 1e-6
    exp_pct = np.clip(exp_pct, floor, None)
    act_pct = np.clip(act_pct, floor, None)
    return float(np.sum((act_pct - exp_pct) * np.log(act_pct / exp_pct)))


def drift_status(psi: float, warn: float = 0.1, fail: float = 0.25) -> str:
    """Map a PSI value to ok / warn / fail. Defaults follow the usual 0.1 and 0.25 cut-offs."""
    if psi >= fail:
        return "fail"
    if psi >= warn:
        return "warn"
    return "ok"
