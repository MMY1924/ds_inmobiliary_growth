"""Métricas, calibración y threshold analysis — Fase 4."""
import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score, brier_score_loss, log_loss, precision_score,
    recall_score, roc_auc_score,
)


def evaluate_binary(y_true, y_prob) -> dict:
    return {
        "auc": roc_auc_score(y_true, y_prob),
        "logloss": log_loss(y_true, y_prob, labels=[0, 1]),
        "auc_pr": average_precision_score(y_true, y_prob),
        "brier": brier_score_loss(y_true, y_prob),
    }


def threshold_table(y_true, y_prob, capacities=(0.1, 0.2, 0.3, 0.4, 0.5)) -> pd.DataFrame:
    """Para cada 'capacidad' (fracción de leads que Growth puede atender, tomando
    los de mayor score), reporta el threshold implícito, precision y recall.
    """
    y_true = np.asarray(y_true)
    y_prob = np.asarray(y_prob)
    n = len(y_true)
    rows = []
    for cap in capacities:
        k = max(1, int(round(cap * n)))
        thresh = np.sort(y_prob)[::-1][k - 1]
        y_pred = (y_prob >= thresh).astype(int)
        rows.append({
            "capacidad_pct": round(100 * cap, 0),
            "n_leads_contactados": k,
            "threshold": round(float(thresh), 4),
            "precision": round(precision_score(y_true, y_pred, zero_division=0), 4),
            "recall": round(recall_score(y_true, y_pred, zero_division=0), 4),
        })
    return pd.DataFrame(rows)
