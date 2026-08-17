"""Pruebas estadísticas reutilizables para el gate 'evidencia antes de decisión'.

Cada función regresa un dict con: pregunta implícita resuelta por statistic,
p-value (cuando aplica), intervalo de confianza (cuando aplica) y n.
"""
from dataclasses import dataclass, field
from typing import Callable, Sequence

import numpy as np
from scipy import stats


@dataclass
class TestResult:
    test_name: str
    statistic: float
    p_value: float | None = None
    ci: tuple[float, float] | None = None
    n: dict = field(default_factory=dict)
    extra: dict = field(default_factory=dict)

    def __repr__(self):
        ci_s = f", ci95={self.ci}" if self.ci else ""
        p_s = f", p={self.p_value:.4g}" if self.p_value is not None else ""
        return f"<{self.test_name} stat={self.statistic:.4g}{p_s}{ci_s} n={self.n}>"


def proportion_ci(count: int, nobs: int, alpha: float = 0.05) -> tuple[float, float]:
    """Intervalo de Wilson para una proporción (más estable que Wald con n chico o p extremo)."""
    if nobs == 0:
        return (np.nan, np.nan)
    z = stats.norm.ppf(1 - alpha / 2)
    p = count / nobs
    denom = 1 + z**2 / nobs
    center = p + z**2 / (2 * nobs)
    half = z * np.sqrt(p * (1 - p) / nobs + z**2 / (4 * nobs**2))
    return ((center - half) / denom, (center + half) / denom)


def two_proportion_ztest(count1: int, nobs1: int, count2: int, nobs2: int) -> TestResult:
    """Compara dos tasas (p.ej. tasa de respuesta sector A vs. B). H0: p1 == p2."""
    p1, p2 = count1 / nobs1, count2 / nobs2
    p_pool = (count1 + count2) / (nobs1 + nobs2)
    se = np.sqrt(p_pool * (1 - p_pool) * (1 / nobs1 + 1 / nobs2))
    z = (p1 - p2) / se if se > 0 else 0.0
    p_value = 2 * (1 - stats.norm.cdf(abs(z)))
    se_diff = np.sqrt(p1 * (1 - p1) / nobs1 + p2 * (1 - p2) / nobs2)
    diff = p1 - p2
    ci = (diff - 1.96 * se_diff, diff + 1.96 * se_diff)
    return TestResult(
        "two_proportion_ztest", statistic=z, p_value=p_value, ci=ci,
        n={"n1": nobs1, "n2": nobs2},
        extra={"p1": p1, "p2": p2, "diff": diff},
    )


def chi2_independence(table: np.ndarray) -> TestResult:
    """Test de independencia chi-cuadrado sobre una tabla de contingencia (p.ej. sector x conversión)."""
    chi2, p, dof, expected = stats.chi2_contingency(table)
    return TestResult(
        "chi2_independence", statistic=chi2, p_value=p,
        n={"n": int(np.sum(table))},
        extra={"dof": dof, "expected_min": float(expected.min())},
    )


def ks_two_sample(x: Sequence[float], y: Sequence[float]) -> TestResult:
    """KS de dos muestras: compara distribuciones numéricas sin asumir normalidad."""
    stat, p = stats.ks_2samp(x, y)
    return TestResult("ks_2samp", statistic=stat, p_value=p, n={"n1": len(x), "n2": len(y)})


def mann_whitney(x: Sequence[float], y: Sequence[float]) -> TestResult:
    """Mann-Whitney U: compara medianas/rangos de dos grupos no normales (precios, áreas)."""
    stat, p = stats.mannwhitneyu(x, y, alternative="two-sided")
    return TestResult("mannwhitneyu", statistic=stat, p_value=p, n={"n1": len(x), "n2": len(y)})


def skew_test(x: Sequence[float]) -> TestResult:
    """Test de asimetría (H0: la muestra viene de una distribución simétrica) — usar antes de decidir log-transform."""
    stat, p = stats.skewtest(x)
    return TestResult("skewtest", statistic=stat, p_value=p, n={"n": len(x)}, extra={"skewness": float(stats.skew(x))})


def bootstrap_ci(
    data: Sequence[float],
    statistic_fn: Callable[[np.ndarray], float] = np.mean,
    n_boot: int = 5000,
    alpha: float = 0.05,
    seed: int = 42,
) -> TestResult:
    """CI por bootstrap percentil de cualquier estadístico (media, AUC, log-loss, etc.) sobre una sola muestra."""
    rng = np.random.default_rng(seed)
    data = np.asarray(data)
    n = len(data)
    boots = np.empty(n_boot)
    for i in range(n_boot):
        sample = data[rng.integers(0, n, n)]
        boots[i] = statistic_fn(sample)
    lo, hi = np.percentile(boots, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return TestResult(
        "bootstrap_ci", statistic=float(statistic_fn(data)), ci=(float(lo), float(hi)),
        n={"n": n, "n_boot": n_boot},
    )


def bootstrap_ci_paired_diff(
    y_true: Sequence[int],
    scores_a: Sequence[float],
    scores_b: Sequence[float],
    metric_fn: Callable[[np.ndarray, np.ndarray], float],
    n_boot: int = 5000,
    alpha: float = 0.05,
    seed: int = 42,
) -> TestResult:
    """CI por bootstrap de la diferencia metric(scores_b) - metric(scores_a) sobre el mismo test set
    (p.ej. AUC modelo candidato vs. baseline) — para decidir si la mejora es real, no ruido de muestreo."""
    rng = np.random.default_rng(seed)
    y_true = np.asarray(y_true)
    scores_a = np.asarray(scores_a)
    scores_b = np.asarray(scores_b)
    n = len(y_true)
    diffs = np.empty(n_boot)
    for i in range(n_boot):
        idx = rng.integers(0, n, n)
        diffs[i] = metric_fn(y_true[idx], scores_b[idx]) - metric_fn(y_true[idx], scores_a[idx])
    lo, hi = np.percentile(diffs, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    point = metric_fn(y_true, scores_b) - metric_fn(y_true, scores_a)
    return TestResult(
        "bootstrap_ci_paired_diff", statistic=float(point), ci=(float(lo), float(hi)),
        n={"n": n, "n_boot": n_boot},
    )


def population_stability_index(expected: Sequence[float], actual: Sequence[float], bins: int = 10) -> TestResult:
    """PSI entre dos distribuciones de la misma variable (p.ej. train vs. test, o ventana temporal 1 vs. 2).
    Reglas de lectura convencionales: <0.1 estable, 0.1-0.25 alerta moderada, >0.25 drift relevante."""
    expected, actual = np.asarray(expected), np.asarray(actual)
    edges = np.quantile(expected, np.linspace(0, 1, bins + 1))
    edges[0], edges[-1] = -np.inf, np.inf
    edges = np.unique(edges)
    exp_counts, _ = np.histogram(expected, bins=edges)
    act_counts, _ = np.histogram(actual, bins=edges)
    exp_pct = np.clip(exp_counts / len(expected), 1e-6, None)
    act_pct = np.clip(act_counts / len(actual), 1e-6, None)
    psi = float(np.sum((act_pct - exp_pct) * np.log(act_pct / exp_pct)))
    return TestResult(
        "psi", statistic=psi, n={"n_expected": len(expected), "n_actual": len(actual)},
        extra={"bins": len(edges) - 1},
    )
