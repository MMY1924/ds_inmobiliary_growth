"""Feature engineering (capa Gold) — Fase 3/4/5."""
import numpy as np
import pandas as pd

LEAD_QUALITY_CAT_COLS = [
    "user_type", "company_size", "industry", "search_sector", "search_modality",
    "preferred_state", "preferred_municipality", "preferred_corridor", "source",
]
LEAD_QUALITY_NUM_COLS = [
    "log_target_area_sqm", "log_min_budget_mxn_rent_monthly", "log_max_budget_mxn_rent_monthly",
    "log_min_budget_mxn_sale_total", "log_max_budget_mxn_sale_total",
    "applies_rent", "applies_sale",
    "min_budget_mxn_rent_monthly_was_missing", "min_budget_mxn_sale_total_was_missing",
    "budget_market_ratio_rent", "budget_market_ratio_sale",
    "avg_price_sqm_mxn", "recent_occupancy_rate", "absorption_velocity_days",
    "prior_searches", "prior_inquiries", "has_converted_before", "lead_score_internal",
]

SUCCESS_RESPONSE = "scheduled_visit"

# Columnas de `inquiries` que participan en la definición del target o dependen
# de la respuesta del broker — nunca deben usarse como feature de entrada del
# Lead Quality Model (ver reports/stats_validation_log.md §G/§H).
OUTCOME_LEAKAGE_COLS = ["broker_response", "broker_response_hours"]

# Columnas de `inquiries` propias del lead que, aunque no son el target en sí,
# solo existen una vez que el lead ya generó inquiries — en un escenario de
# scoring "at lead creation" (t=0) no están disponibles todavía. Se excluyen
# del modelo primario por el mismo motivo (leakage funcional, cuantificado en
# reports/stats_validation_log.md §H).
POST_CREATION_INQUIRY_COLS = [
    "channel", "message_length", "requested_area_sqm",
    "requested_budget_mxn_rent_monthly", "requested_budget_mxn_sale_total",
    "urgency_days", "asked_visit",
]


def build_lead_quality_target(
    leads: pd.DataFrame,
    inquiries: pd.DataFrame,
    window_days: int = 90,
) -> pd.DataFrame:
    """Construye el proxy de conversión: 1 si alguna inquiry del lead recibe
    broker_response=='scheduled_visit' dentro de `window_days` desde `created_at`.

    Excluye (censura) los leads cuyo `created_at` no alcanza a completar la
    ventana antes de la última fecha disponible en `inquiries` — sin esto, los
    leads más recientes quedarían sesgados hacia target=0 solo por falta de
    tiempo de observación, no por peor calidad (ver §G).

    Devuelve un DataFrame con lead_id, created_at, target (0/1) — solo para
    los leads NO censurados. Los leads censurados no llevan label pero sí se
    pueden scorear con el modelo ya entrenado.
    """
    leads = leads.copy()
    leads["created_at"] = pd.to_datetime(leads["created_at"])
    inquiries = inquiries.copy()
    inquiries["inquiry_at"] = pd.to_datetime(inquiries["inquiry_at"])

    data_max_date = inquiries["inquiry_at"].max()
    cutoff_created_at = data_max_date - pd.Timedelta(days=window_days)

    observed = leads[leads["created_at"] <= cutoff_created_at].copy()

    inq_lead = inquiries.merge(leads[["lead_id", "created_at"]], on="lead_id")
    inq_lead["delta_days"] = (inq_lead["inquiry_at"] - inq_lead["created_at"]).dt.total_seconds() / 86400
    inq_within_window = inq_lead[inq_lead["delta_days"] <= window_days]

    target = (
        inq_within_window[inq_within_window["lead_id"].isin(observed["lead_id"])]
        .groupby("lead_id")["broker_response"]
        .apply(lambda s: (s == SUCCESS_RESPONSE).any())
    )
    observed["target"] = observed["lead_id"].map(target).fillna(False).astype(int)

    return observed[["lead_id", "created_at", "target"]]


def build_lead_quality_gold(
    target_df: pd.DataFrame,
    leads: pd.DataFrame,
    market_context: pd.DataFrame,
    spots: pd.DataFrame,
) -> pd.DataFrame:
    """Ensambla la tabla Gold del Lead Quality Model: solo features conocidas
    en t=0 (creación del lead) — ver reports/stats_validation_log.md §H para
    por qué se excluyen los campos propios de `inquiries`.
    """
    leads = leads.copy()
    leads["created_at"] = pd.to_datetime(leads["created_at"])
    market_context = market_context.copy()
    market_context["month"] = pd.to_datetime(market_context["month"])

    df = target_df.merge(leads, on=["lead_id", "created_at"])
    df["lead_month"] = df["created_at"].dt.to_period("M").dt.to_timestamp()

    # Contexto de mercado: as-of join (nunca futuro respecto a lead_month),
    # mismo principio que evitó el leakage de disponibilidad en Fase 1 §13.
    mc = market_context.rename(columns={"sector": "search_sector", "corridor": "preferred_corridor"})
    mc_join = mc[["preferred_corridor", "search_sector", "month",
                  "avg_price_sqm_mxn", "recent_occupancy_rate", "absorption_velocity_days"]]
    df = pd.merge_asof(
        df.sort_values("lead_month"), mc_join.sort_values("month"),
        left_on="lead_month", right_on="month",
        by=["preferred_corridor", "search_sector"], direction="backward",
    ).sort_index()

    # Benchmark de venta: mediana ACUMULADA por sector, as-of `lead_month` — nunca
    # incluye spots creados después del lead (mismo principio as-of que market_context
    # arriba y que availability_snapshot en Fase 1 §13). Corrige un leakage real
    # detectado en auditoría (reports/validation_audit.md C3): la versión anterior
    # promediaba TODA la tabla spots, incluyendo spots del futuro del lead.
    spots = spots.copy()
    spots["created_at"] = pd.to_datetime(spots["created_at"])
    sale_spots = (
        spots[spots["price_sqm_mxn_sale"].notna()][["sector_name", "created_at", "price_sqm_mxn_sale"]]
        .sort_values(["sector_name", "created_at"])
        .rename(columns={"sector_name": "search_sector", "created_at": "spot_created_at"})
    )
    sale_spots["sector_median_price_sqm_sale"] = (
        sale_spots.groupby("search_sector")["price_sqm_mxn_sale"]
        .apply(lambda s: s.expanding().median())
        .reset_index(level=0, drop=True)
    )
    df = pd.merge_asof(
        df.sort_values("created_at"),
        sale_spots[["search_sector", "spot_created_at", "sector_median_price_sqm_sale"]].sort_values("spot_created_at"),
        left_on="created_at", right_on="spot_created_at", by="search_sector", direction="backward",
    ).sort_index().drop(columns="spot_created_at")

    df["applies_rent"] = df["search_modality"].isin(["rent", "both"])
    df["applies_sale"] = df["search_modality"].isin(["sale", "both"])

    df["implied_rent_price_sqm"] = df["max_budget_mxn_rent_monthly"] / df["target_area_sqm"]
    df["budget_market_ratio_rent"] = df["implied_rent_price_sqm"] / df["avg_price_sqm_mxn"]
    df["implied_sale_price_sqm"] = df["max_budget_mxn_sale_total"] / df["target_area_sqm"]
    df["budget_market_ratio_sale"] = df["implied_sale_price_sqm"] / df["sector_median_price_sqm_sale"]

    # Nulos reales de min_budget (Fase 1 §3): imputar con mediana condicional
    # por sector + flag de "fue imputado". Los nulos estructurales (no aplica
    # la modalidad) se dejan en NaN a propósito — LightGBM los maneja nativamente.
    for col, applies_col in [("min_budget_mxn_rent_monthly", "applies_rent"),
                              ("min_budget_mxn_sale_total", "applies_sale")]:
        df[f"{col}_was_missing"] = df[applies_col] & df[col].isna()
        med = df.loc[df[applies_col]].groupby("search_sector")[col].transform("median")
        fill_mask = df[applies_col] & df[col].isna()
        df.loc[fill_mask, col] = med[fill_mask]

    for col in ["company_size", "industry", "preferred_corridor"]:
        df[col] = df[col].astype("object").where(df[col].notna(), "Unknown")

    for col in ["target_area_sqm", "min_budget_mxn_rent_monthly", "max_budget_mxn_rent_monthly",
                "min_budget_mxn_sale_total", "max_budget_mxn_sale_total"]:
        df[f"log_{col}"] = np.log1p(df[col].clip(lower=0))

    df["has_converted_before"] = df["has_converted_before"].astype(int)
    df["applies_rent"] = df["applies_rent"].astype(int)
    df["applies_sale"] = df["applies_sale"].astype(int)

    return df


# ---------------------------------------------------------------------------
# Fase 5 — Inventory Availability
# ---------------------------------------------------------------------------

def _modality_compatible(lead_mod: str, spot_mod: str) -> bool:
    if lead_mod == "both":
        return True
    return lead_mod == spot_mod or spot_mod == "both"


def _build_snapshot_lookup(availability_snapshot: pd.DataFrame) -> dict:
    """Índice spot_id -> (fechas ordenadas, is_available) para búsqueda as-of O(log n)."""
    availability_snapshot = availability_snapshot.copy()
    availability_snapshot["snapshot_date"] = pd.to_datetime(availability_snapshot["snapshot_date"])
    avail_sorted = availability_snapshot.sort_values(["spot_id", "snapshot_date"])
    lookup = {}
    for spot_id, g in avail_sorted.groupby("spot_id"):
        lookup[spot_id] = (g["snapshot_date"].to_numpy(), g["is_available"].to_numpy())
    return lookup


def _is_available_asof(lookup: dict, spot_id: int, ref_date) -> bool | None:
    """Disponibilidad del spot en el snapshot más reciente <= ref_date.
    None si no hay ningún snapshot pasado (mismo caso límite de Fase 1 §13)."""
    entry = lookup.get(spot_id)
    if entry is None:
        return None
    dates, avails = entry
    idx = np.searchsorted(dates, np.datetime64(ref_date), side="right") - 1
    if idx < 0:
        return None
    return bool(avails[idx])


def _match_candidates(lead_row, sector_pool, geo_col, geo_val, price_tol, area_band, ref_date=None):
    if sector_pool is None or len(sector_pool) == 0 or pd.isna(geo_val):
        return sector_pool.iloc[0:0] if sector_pool is not None else sector_pool
    pool = sector_pool[sector_pool[geo_col] == geo_val]
    if len(pool) == 0:
        return pool
    if ref_date is not None:
        # El spot debe existir al momento de scoring del lead — corrige leakage
        # detectado en auditoría (reports/validation_audit.md C2): antes se
        # emparejaban leads con spots creados después de ellos.
        pool = pool[pool["created_at"] <= np.datetime64(ref_date)]
        if len(pool) == 0:
            return pool
    pool = pool[pool["modality"].apply(lambda m: _modality_compatible(lead_row["search_modality"], m))]
    if len(pool) == 0:
        return pool
    target_area = lead_row["target_area_sqm"]
    if pd.notna(target_area):
        pool = pool[(pool["area_sqm"] >= area_band[0] * target_area) & (pool["area_sqm"] <= area_band[1] * target_area)]
    if len(pool) == 0:
        return pool

    def price_ok(row):
        checks = []
        if lead_row["search_modality"] in ("rent", "both") and row["modality"] in ("rent", "both") \
                and pd.notna(row["price_total_mxn_rent"]) and pd.notna(lead_row["max_budget_mxn_rent_monthly"]):
            checks.append(row["price_total_mxn_rent"] <= lead_row["max_budget_mxn_rent_monthly"] * price_tol)
        if lead_row["search_modality"] in ("sale", "both") and row["modality"] in ("sale", "both") \
                and pd.notna(row["price_total_mxn_sale"]) and pd.notna(lead_row["max_budget_mxn_sale_total"]):
            checks.append(row["price_total_mxn_sale"] <= lead_row["max_budget_mxn_sale_total"] * price_tol)
        return any(checks) if checks else True  # sin presupuesto declarado -> no filtra por precio

    return pool[pool.apply(price_ok, axis=1)]


def build_inventory_availability(
    leads: pd.DataFrame,
    spots: pd.DataFrame,
    availability_snapshot: pd.DataFrame,
    ref_dates: pd.Series | None = None,
    price_tolerance_tight: float = 1.10,
    price_tolerance_broad: float = 1.25,
    area_band_tight: tuple = (0.5, 2.0),
    area_band_broad: tuple = (0.4, 2.5),
    k_tight: float = 2.0,
    k_broad: float = 3.0,
    fallback_discount: float = 0.6,
) -> pd.DataFrame:
    """Heurística de disponibilidad de inventario por lead (no por spot puntual,
    porque el Lead Quality Model score al lead en t=0, antes de cualquier inquiry).

    Dos niveles de match sobre el inventario activo, evaluados as-of `ref_dates`
    (por defecto `leads.created_at` — nunca el futuro, mismo principio de Fase 1 §13):
      - tight: mismo corredor + sector + modalidad compatible + precio <= presupuesto*1.10
               + área en [0.5x, 2.0x] del área objetivo.
      - broad (fallback): mismo municipio (en vez de corredor) + tolerancias más laxas.

    Score = n/(n+k) (saturante, k = mediana de matches positivos observados en los
    datos — ver reports/stats_validation_log.md §L) sobre n_tight; si n_tight==0 se
    usa n_broad con un descuento de negocio (`fallback_discount`) porque una
    alternativa no es tan buena como el match exacto.
    """
    leads = leads.copy()
    leads["created_at"] = pd.to_datetime(leads["created_at"])
    if ref_dates is None:
        ref_dates = leads["created_at"]

    spots_active = spots[spots["is_active"]].copy()
    spots_active["created_at"] = pd.to_datetime(spots_active["created_at"])
    availability_snapshot = availability_snapshot.copy()
    availability_snapshot["snapshot_date"] = pd.to_datetime(availability_snapshot["snapshot_date"])
    lookup = _build_snapshot_lookup(availability_snapshot)
    spots_by_sector = {s: g for s, g in spots_active.groupby("sector_name")}

    n_tight_list, n_broad_list = [], []
    for (_, lead_row), ref_date in zip(leads.iterrows(), ref_dates):
        pool = spots_by_sector.get(lead_row["search_sector"])
        tight = _match_candidates(lead_row, pool, "corridor", lead_row["preferred_corridor"],
                                   price_tolerance_tight, area_band_tight, ref_date=ref_date)
        broad = _match_candidates(lead_row, pool, "municipality", lead_row["preferred_municipality"],
                                   price_tolerance_broad, area_band_broad, ref_date=ref_date)
        n_tight = sum(1 for sid in tight["spot_id"] if _is_available_asof(lookup, sid, ref_date))
        n_broad = sum(1 for sid in broad["spot_id"] if _is_available_asof(lookup, sid, ref_date))
        n_tight_list.append(n_tight)
        n_broad_list.append(n_broad)

    out = leads[["lead_id"]].copy()
    out["n_tight_matches"] = n_tight_list
    out["n_broad_matches"] = n_broad_list

    def score_row(n_tight, n_broad):
        if n_tight > 0:
            return n_tight / (n_tight + k_tight)
        if n_broad > 0:
            return fallback_discount * (n_broad / (n_broad + k_broad))
        return 0.0

    out["availability_score"] = [score_row(nt, nb) for nt, nb in zip(out["n_tight_matches"], out["n_broad_matches"])]
    out["used_fallback"] = (out["n_tight_matches"] == 0) & (out["n_broad_matches"] > 0)
    out["inventory_insufficient"] = (out["n_tight_matches"] == 0) & (out["n_broad_matches"] == 0)
    return out


def recommend_fallback_spots(
    lead_row,
    spots: pd.DataFrame,
    availability_snapshot: pd.DataFrame,
    ref_date,
    top_k: int = 3,
    price_tolerance: float = 1.25,
    area_band: tuple = (0.4, 2.5),
) -> pd.DataFrame:
    """Alternativas concretas para un lead sin match exacto: mismo sector + municipio
    (nivel broad de `build_inventory_availability`), disponibles as-of `ref_date`,
    ordenadas por cercanía de área al objetivo del lead (el criterio de similitud
    más directo con lo que el lead pidió).
    """
    spots_active = spots[spots["is_active"]].copy()
    spots_active["created_at"] = pd.to_datetime(spots_active["created_at"])
    pool = spots_active[spots_active["sector_name"] == lead_row["search_sector"]]
    candidates = _match_candidates(lead_row, pool, "municipality", lead_row["preferred_municipality"],
                                    price_tolerance, area_band, ref_date=ref_date)
    if candidates is None or len(candidates) == 0:
        return candidates

    lookup = _build_snapshot_lookup(availability_snapshot)
    avail_mask = candidates["spot_id"].apply(lambda sid: bool(_is_available_asof(lookup, sid, ref_date)))
    candidates = candidates[avail_mask].copy()
    if len(candidates) == 0:
        return candidates

    candidates["area_diff"] = (candidates["area_sqm"] - lead_row["target_area_sqm"]).abs()
    cols = ["spot_id", "title", "corridor", "municipality", "area_sqm", "modality",
            "price_total_mxn_rent", "price_total_mxn_sale", "area_diff"]
    return candidates.sort_values("area_diff")[cols].head(top_k)
