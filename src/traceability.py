"""Trazabilidad y detección de degradación — Fase 7.

Funciones reutilizables para lo que SÍ se puede calcular hoy con los datos
disponibles (gap de overfitting, drift de la tasa base entre ventanas
temporales, drift de features train vs. test). No implementa monitoreo real
en producción — eso se diseña en el notebook narrativo, sin mezclarlo con
lo que aquí se calcula con evidencia.
"""
import pandas as pd

from src import stats_checks as sc

# Umbral de gap de AUC (train - val) a partir del cual se considera alarmante.
# Justificación: en Fase 4, el baseline (Logistic Regression) tuvo gap=0.13 y
# se aceptó como razonable dado el tamaño de muestra (n_train=3,025) y la
# ausencia de señal fuerte; LightGBM con gap=0.47 se rechazó explícitamente
# por sobreajuste. Se fija el umbral en el punto medio observado entre ambos
# casos, documentado como juicio de negocio, no como regla universal.
OVERFITTING_GAP_THRESHOLD = 0.20


def overfitting_report(train_metric: float, val_metric: float, test_metric: float,
                        threshold: float = OVERFITTING_GAP_THRESHOLD) -> dict:
    gap_train_val = train_metric - val_metric
    gap_val_test = val_metric - test_metric
    return {
        "train": train_metric, "val": val_metric, "test": test_metric,
        "gap_train_val": gap_train_val, "gap_val_test": gap_val_test,
        "alarm": abs(gap_train_val) > threshold,
        "threshold": threshold,
    }


def class_drift_by_tertile(df: pd.DataFrame, date_col: str, target_col: str) -> pd.DataFrame:
    """Compara la tasa positiva del target entre el primer y el último tercio
    del rango de fechas disponible — proxy calculable de concept drift de la
    tasa base (no de las relaciones feature->target, que requerirían reentrenar).
    """
    df = df.sort_values(date_col)
    n = len(df)
    third = n // 3
    first_third = df.iloc[:third]
    last_third = df.iloc[-third:]

    result = sc.two_proportion_ztest(
        int(first_third[target_col].sum()), len(first_third),
        int(last_third[target_col].sum()), len(last_third),
    )
    return pd.DataFrame([{
        "periodo": "primer tercio", "fecha_min": first_third[date_col].min(), "fecha_max": first_third[date_col].max(),
        "n": len(first_third), "tasa_positiva": round(first_third[target_col].mean(), 4),
    }, {
        "periodo": "ultimo tercio", "fecha_min": last_third[date_col].min(), "fecha_max": last_third[date_col].max(),
        "n": len(last_third), "tasa_positiva": round(last_third[target_col].mean(), 4),
    }]), result


def feature_drift_report(train_df: pd.DataFrame, test_df: pd.DataFrame, cols: list) -> pd.DataFrame:
    """PSI y KS por feature numérica, train vs. test — prueba de concepto de lo
    que en producción correría periódicamente contra tráfico nuevo.
    """
    rows = []
    for col in cols:
        train_vals = train_df[col].dropna()
        test_vals = test_df[col].dropna()
        if len(train_vals) < 10 or len(test_vals) < 10:
            continue
        psi = sc.population_stability_index(train_vals, test_vals)
        ks = sc.ks_two_sample(train_vals, test_vals)
        rows.append({
            "feature": col, "psi": round(psi.statistic, 4), "ks_stat": round(ks.statistic, 4),
            "ks_p": round(ks.p_value, 4),
            "psi_alerta": "alta" if psi.statistic > 0.25 else ("moderada" if psi.statistic > 0.10 else "estable"),
        })
    return pd.DataFrame(rows).sort_values("psi", ascending=False)
