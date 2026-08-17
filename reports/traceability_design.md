# Traceability Design — Fase 7

Distingue explícitamente: **evidencia calculada hoy** (con los datos disponibles, en `notebooks/00_hallazgos_traza_completa.ipynb`) vs. **diseño para producción futura** (sin implementar, sin datos para validarlo todavía).

---

## A. Evidencia calculada hoy

### A.1 Overfitting/underfitting (gap train→val)

Umbral fijado: **gap de AUC > 0.20 se considera alarmante** (`src.traceability.OVERFITTING_GAP_THRESHOLD`). Justificación: en Fase 4, Logistic Regression tuvo gap=0.13 y se aceptó (dado n_train=3,025 y ausencia de señal fuerte, algo de gap es esperable); LightGBM con gap=0.47 se rechazó explícitamente por sobreajuste. El umbral 0.20 separa ambos casos con margen.

| modelo | train | val | test | gap train→val | alarma |
|---|---:|---:|---:|---:|---|
| Logistic Regression | 0.5976 | 0.4681 | 0.4915 | 0.1295 | No |
| LightGBM | 0.9423 | 0.4693 | 0.4932 | 0.4730 | **Sí** |

### A.2 Drift de la tasa base (concept drift del target)

Comparación primer tercio vs. último tercio del rango de fechas de la cohorte etiquetada (test de dos proporciones):

| periodo | fechas | n | tasa positiva |
|---|---|---:|---:|
| primer tercio | 2025-01-01 → 2025-06-09 | 1,437 | 35.91% |
| último tercio | 2025-11-11 → 2026-04-14 | 1,437 | 53.93% |

z=-9.71, p≈0, IC95 de la diferencia = [-21.6pp, -14.4pp]. **Drift real y grande de la tasa base** — confirma cuantitativamente el hallazgo de Fase 4 §J (tendencia temporal de plataforma, no señal explotable de lead).

### A.3 Drift de features (train vs. test, PSI + KS)

| feature | PSI | KS stat | KS p | alerta |
|---|---:|---:|---:|---|
| `recent_occupancy_rate` | 0.167 | 0.138 | <0.001 | **moderada** |
| `budget_market_ratio_rent` | 0.045 | 0.076 | 0.041 | estable |
| `avg_price_sqm_mxn` | 0.029 | 0.072 | 0.013 | estable |
| `lead_score_internal` | 0.026 | 0.035 | 0.513 | estable |
| `prior_inquiries` | 0.008 | 0.033 | 0.594 | estable |
| `log_target_area_sqm` | 0.007 | 0.040 | 0.358 | estable |

Convención de lectura de PSI: <0.10 estable, 0.10-0.25 alerta moderada, >0.25 drift relevante. Solo `recent_occupancy_rate` cruza el umbral moderado — consistente con que el contexto de mercado (`market_context`) cambia genuinamente mes a mes, a diferencia de atributos declarativos del lead que son más estables en el tiempo.

---

## B. Diseño para producción futura (no calculado — sin datos para validarlo)

### B.1 Cadencia de reentrenamiento

Dado el drift de tasa base confirmado en A.2 (~18pp entre tercios), **reentrenar mensualmente** con una ventana móvil de los últimos 6-9 meses de leads etiquetados (no todo el histórico — el drift sugiere que datos muy antiguos pueden ser menos representativos de la tasa base actual). Trigger adicional fuera de cadencia: si el PSI de `recent_occupancy_rate` (o de cualquier feature de mercado) supera 0.25 entre el mes actual y el mes de referencia del último entrenamiento.

### B.2 Umbral de alerta PSI/KS

- PSI > 0.10 en cualquier feature de entrada: revisar, no necesariamente reentrenar.
- PSI > 0.25 en cualquier feature, o KS con p<0.01 en 3+ features simultáneamente: reentrenar fuera de cadencia.
- Drift de la tasa base del target (test de dos proporciones mes actual vs. mes de referencia) con p<0.01: recalibrar el modelo (o al menos su threshold de negocio) incluso sin reentrenar features.

### B.3 Métrica de negocio a vigilar (además de la técnica)

Dado que el proxy `scheduled_visit` es una aproximación (Fase 3, limitación documentada) y que Inventory Availability no correlaciona con él (Fase 5 §L), la métrica técnica (AUC del proxy) **no es suficiente** para monitorear en producción. Se debe vigilar, una vez exista feedback loop real:
- Tasa de conversión real (cierre, no solo `scheduled_visit`) de los leads con Lead Opportunity Score en el top-N contactado — comparar contra la tasa base histórica.
- % de leads del top-N que caen en "inventario insuficiente" en el momento real de contacto (debería ser ≈0% por diseño; un valor >0% indica que el inventario cambió entre el momento del scoring y el del contacto — problema de latencia, no de modelo).
- Tasa de "rescate por fallback" aceptado por el broker/lead (¿las alternativas sugeridas realmente se usan?).

### B.4 Latencia y volumen (consideraciones, no medidas)

Con ~5,000 leads/18 meses (~280/mes) y ~3,000 spots activos, el heurístico de disponibilidad de Fase 5 (matching por sector+geografía+precio+área, luego lookup as-of) es O(leads × spots_del_sector) — trivial en este volumen. A escala 10-100x mayor, se recomendaría precomputar un índice espacial/por-segmento de spots activos-disponibles (refrescado con cada snapshot de disponibilidad) en vez de recalcular el matching por lead en cada scoring.
