# Data Quality Log — Fase 1

Formato por entrada: **Problema → Evidencia → Decisión → Impacto**.
Fuente: `notebooks/pipeline/01_data_validation.ipynb`. Todas las cifras son de las 6 tablas completas (sin muestreo).

---

### 1. Integridad de llaves primarias y relación 1:1 spots↔spot_attributes

- **Evidencia:** 0 duplicados en `lead_id` (5,000/5,000 únicos), `spot_id` (3,000/3,000), `inquiry_id` (22,576/22,576), `snapshot_id` (30,000/30,000). `spots`↔`spot_attributes`: 0 spots sin atributos, 0 atributos huérfanos, 0 `spot_id` duplicado.
- **Decisión:** no se requiere deduplicación ni resolución de huérfanos; los joins declarados en `feature_dictionary.md` son seguros tal cual.
- **Impacto:** la capa Silver puede construirse por joins directos, sin riesgo de fan-out.

### 2. Nulos estructurales por modalidad — `spots`

- **Problema:** confirmar que `price_sqm_mxn_rent`, `price_total_mxn_rent`, `maintenance_cost_mxn` son nulos **si y solo si** `modality == 'sale'`, y `price_sqm_mxn_sale`/`price_total_mxn_sale` nulos **si y solo si** `modality == 'rent'`.
- **Evidencia:** 0 excepciones en las 5 columnas (761 filas `sale` con nulos en el lado renta, 1,192 filas `rent` con nulos en el lado venta, exactamente como se espera).
- **Decisión:** estos nulos son 100% estructurales, no se imputan. Se modelan con flags de modalidad, no con imputación de precio.
- **Impacto:** evita fuga de información falsa (asignar un precio de venta inventado a un inmueble solo-renta).

### 3. Nulos estructurales por modalidad — `leads` (con excepción real detectada)

- **Problema:** mismo chequeo en `leads.search_modality` vs. presupuestos.
- **Evidencia:** `max_budget_mxn_rent_monthly` y `max_budget_mxn_sale_total`: 0 excepciones. **Pero** `min_budget_mxn_rent_monthly` tiene 118/3,392 filas aplicables (**3.36%**) nulas cuando debería estar poblado; `min_budget_mxn_sale_total` tiene 90/2,503 (**3.60%**) en la misma situación. El `max_budget` correspondiente nunca falta cuando aplica.
- **Decisión:** estos son nulos **reales** (missing at random dentro del subconjunto aplicable), no estructurales — se tratan distinto: se imputan en Fase 2 con evidencia adicional (mediana condicional por sector/modalidad, o relación con `max_budget`), nunca se eliminan filas.
- **Impacto:** de tratarse como estructural, se perdería señal de presupuesto en ~3.4-3.6% de leads con modalidad aplicable; de imputarse sin distinguir del resto, se contaminaría la interpretación "no aplica" vs. "dato faltante".

### 4. Nulos estructurales `inquiries.requested_budget_*` vs. `leads.search_modality`

- **Evidencia:** 0 excepciones (29,55%/49,90% de nulos en estas columnas corresponden exactamente a leads con modalidad no aplicable).
- **Decisión:** estructural limpio, sin acción.

### 5. Consistencia `price_total ≈ area_sqm × price_sqm`

- **Evidencia:** error relativo ~1e-10 (ruido de punto flotante), 100% de las filas dentro de 1% de la fórmula esperada (2,239 filas renta, 1,808 filas venta).
- **Decisión:** fórmula perfectamente determinística — no hay corrupción ni outliers en precios totales. Se puede usar `price_total` o derivarlo de `area_sqm × price_sqm` indistintamente.

### 6. Compatibilidad de modalidad en `inquiries`

- **Evidencia:** 0/22,576 (0%) inquiries violan la regla de compatibilidad (`rent`↔`rent/both`, `sale`↔`sale/both`, `both`↔cualquiera).
- **Decisión:** no se requiere filtro adicional al construir features de historial de inquiries.

### 7. Corredor vs. municipio

- **Evidencia:** de los 18 corredores observados en `spots`, **0 cruzan más de un municipio** (empíricamente, en los datos entregados, corredor ⊆ municipio, aunque `feature_dictionary.md` permite lo contrario por diseño de esquema).
- **Decisión:** se puede agregar geografía por corredor como granularidad principal (para `market_context` y fallback de inventario) sin lógica de resolución de corredores multi-municipio.
- **Impacto:** simplifica el fallback geográfico de la Fase 6.

### 8. Consistencia `is_available` / `days_until_available`

- **Evidencia:** 0/30,000 (0%) inconsistencias entre `is_available==True ⟺ days_until_available==0`.
- **Decisión:** regla vigente siempre; se puede usar cualquiera de las dos columnas como fuente de verdad sin chequeo adicional.

### 9. Outliers de área y precio por m² (por sector)

- **Problema:** decidir tratamiento de outliers en `area_sqm`, `price_sqm_mxn_rent/sale` (spots) y `target_area_sqm` (leads), variables con cola larga.
- **Evidencia:** ver `reports/stats_validation_log.md` §A — test de asimetría (D'Agostino) significativo (p < 0.001) en todas las combinaciones sector×variable. IQR sobre la escala original detecta 6-11% de "outliers" en área y 1-6% en precio/m²; sobre `log(x)` esos porcentajes caen a 0-3.1%, confirmando que la mayoría son efecto de escala (cola larga real de mercado), no errores de captura. `area_sqm` va de 20 a 136,403 m² — ambos extremos son físicamente plausibles en bienes raíces comercial/industrial.
- **Decisión:** no se elimina ninguna fila. Para modelado se usa `log1p(x)` en estas variables; los outliers residuales tras log (más concentrados en `target_area_sqm`, 1.2-3.1%) se clasifican como **"válido infrecuente"** (búsquedas de gran formato industrial/terreno), no como corrupción, por ausencia de valores negativos, cero o imposibles.
- **Impacto:** evita perder leads/spots de nicho de alto valor unitario y evita que un modelo lineal sin transformar sea dominado por la cola.

### 10. Budgets: valores no positivos o `min > max`

- **Evidencia:** 0 casos de presupuesto ≤0 o `min_budget > max_budget` en las 2 familias (renta/venta).
- **Decisión:** sin limpieza adicional en esta dimensión.

### 11. Dimensión temporal — rangos por tabla

- **Evidencia:** `leads` 2025-01-01 → 2026-06-30 (18 meses); `spots` 2024-01-01 → 2026-06-30 (el inventario existe desde un año antes del primer lead); `inquiries` 2025-01-01 → 2026-07-13; `market_context` 2024-01-01 → 2026-06-01; `availability_snapshot` 2024-12-28 → 2026-06-30.
- **Decisión:** el split temporal train/val/test (Fase 3/4) se ancla al rango de `leads.created_at` (2025-01 a 2026-06); la historia pre-2025 de `spots`/`market_context` se usa como contexto, nunca como filas de entrenamiento del target.

### 12. Leakage — `inquiries.inquiry_at` vs. `leads.created_at`

- **Evidencia:** 0/22,576 (0%) inquiries ocurren antes de la creación de su propio lead; delta mínimo observado 0.29 días (~7 horas).
- **Decisión:** no hay leakage por este lado — cualquier inquiry del lead es válida como feature histórico sin filtro adicional de fecha, siempre que el corte de scoring sea `created_at` del lead o posterior.

### 13. Leakage — `availability_snapshot` vs. `inquiries` (RIESGO CRÍTICO, probable leakage trap del assessment)

- **Evidencia:** al unir `availability_snapshot` a `inquiries` por `spot_id` sin filtro de fecha, **65.06%** de los pares spot-snapshot resultantes caen en el *futuro* respecto a la fecha de la inquiry (`snapshot_date > inquiry_at`). Además, **7.62%** de las inquiries (1,720 de 22,576) no tienen **ningún** snapshot en el pasado/presente al momento de la consulta.
- **Decisión:** el feature engineering de Inventory Availability (Fase 5) debe usar un **as-of join** (último `snapshot_date <= inquiry_at`/fecha de scoring), nunca un join libre por `spot_id`. Para el 7.62% sin snapshot pasado, se trata como categoría explícita "sin información de disponibilidad histórica", nunca se imputa disponibilidad.
- **Impacto:** sin este control, cualquier modelo o heurística de disponibilidad tendría fuga de información severa — se marca como una de las *leakage traps* que el assessment pide identificar explícitamente.
