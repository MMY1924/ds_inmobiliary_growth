"""Configuración central: rutas, semilla, cortes temporales."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_CSV = ROOT / "data" / "candidate" / "csv"
DATA_PARQUET = ROOT / "data" / "candidate" / "parquet"
REPORTS = ROOT / "reports"
OUTPUTS = ROOT / "outputs"

SEED = 42

TABLES = [
    "leads",
    "spots",
    "spot_attributes",
    "inquiries",
    "market_context",
    "availability_snapshot",
]

# Cortes temporales de train/val/test: se fijan en Fase 1/3 con evidencia
# sobre el rango de fechas real de cada tabla. Placeholders hasta entonces.
TRAIN_END = None
VAL_END = None
TEST_END = None


def load_table(name: str, fmt: str = "parquet"):
    """Carga una tabla del paquete de datos del candidato por nombre."""
    import pandas as pd

    if name not in TABLES:
        raise ValueError(f"Tabla desconocida: {name}. Esperadas: {TABLES}")
    if fmt == "parquet":
        return pd.read_parquet(DATA_PARQUET / f"{name}.parquet")
    if fmt == "csv":
        return pd.read_csv(DATA_CSV / f"{name}.csv")
    raise ValueError("fmt debe ser 'parquet' o 'csv'")
