# Stats Validation Log

Formato por entrada: **Pregunta → Prueba estadística → Resultado (IC/valor-p) → Decisión → Relevancia práctica**.
Se llena de forma transversal desde Fase 1. Funciones reutilizables en `src/stats_checks.py`.

---

## §A — Fase 1: ¿la asimetría de área/precio justifica log-transform antes de tratar outliers?

**Pregunta:** ¿`area_sqm`, `price_sqm_mxn_rent`, `price_sqm_mxn_sale` (spots, por sector) y `target_area_sqm` (leads, por sector) están significativamente sesgadas, o la asimetría observada es ruido de muestreo? Se decide *antes* de aplicar IQR/z-score para detección de outliers.

**Prueba estadística:** `scipy.stats.skewtest` (test de D'Agostino, H0: la muestra viene de una población simétrica) sobre cada combinación variable×sector, vía `src.stats_checks.skew_test`.

**Resultado:**

| Variable | Sector | n | skewness | p-value |
|---|---|---:|---:|---:|
| area_sqm | Industrial | 882 | 3.39 | 1.1e-101 |
| area_sqm | Land | 497 | 3.30 | 5.3e-58 |
| area_sqm | Office | 878 | 5.57 | 2.6e-152 |
| area_sqm | Retail | 743 | 7.56 | 1.9e-161 |
| price_sqm_mxn_rent | Industrial | 648 | 1.70 | 2.6e-37 |
| price_sqm_mxn_rent | Land | 371 | 1.68 | 2.1e-22 |
| price_sqm_mxn_rent | Office | 653 | 0.87 | 1.3e-15 |
| price_sqm_mxn_rent | Retail | 567 | 1.25 | 1.1e-22 |
| price_sqm_mxn_sale | Industrial | 514 | 2.03 | 4.8e-37 |
| price_sqm_mxn_sale | Land | 300 | 2.14 | 3.4e-24 |
| price_sqm_mxn_sale | Office | 517 | 0.69 | 2.7e-9 |
| price_sqm_mxn_sale | Retail | 477 | 1.26 | 1.3e-19 |
| target_area_sqm (leads) | Industrial | 1249 | 5.76 | 4.3e-219 |
| target_area_sqm (leads) | Land | 773 | 6.89 | 2.6e-157 |
| target_area_sqm (leads) | Office | 1450 | 5.84 | 5.8e-256 |
| target_area_sqm (leads) | Retail | 1528 | 5.64 | 1.9e-262 |

Todas las combinaciones rechazan H0 con p << 0.001 — la asimetría es real, no ruido de muestreo, en las 16 combinaciones probadas.

**Decisión:** aplicar `log1p(x)` antes de la detección de outliers (IQR) y como transformación de entrada para modelos lineales/basados en distancia en Fase 4. Después de log, el % de outliers IQR cae de 6-11% a 0-3.1% (ver `reports/data_quality_log.md` §9), confirmando que la cola larga es principalmente efecto de escala, no corrupción.

**Relevancia práctica:** más allá de la significancia (esperable con n>300), el tamaño del efecto importa — `price_sqm_mxn_sale` en Office (skew=0.69) es la asimetría más leve del grupo pero aun así atípica formalmente; se aplica log de forma consistente a las 4 variables por simplicidad de pipeline, sabiendo que el beneficio marginal en Office es menor que en Retail (skew=7.56 en área).

---

## §B — Fase 1: ¿hay leakage temporal si se une `availability_snapshot` a `inquiries` sin control de fecha?

**Pregunta:** ¿la proporción de pares spot-snapshot "del futuro" respecto a la inquiry es lo bastante alta como para invalidar un join naive por `spot_id`?

**Prueba estadística:** no es un test de hipótesis clásico — es una cuantificación directa (conteo/proporción con IC de Wilson) del riesgo, tal como exige el plan ("evidencia cuantitativa del riesgo, no solo advertencia textual").

**Resultado:** 65.06% de 226,151 pares spot-snapshot unidos por `spot_id` ocurren después de la `inquiry_at` correspondiente (IC Wilson 95% aprox. [64.87%, 65.25%], n grande). 7.62% de las 22,576 inquiries (IC Wilson 95% aprox. [7.30%, 7.95%]) no tienen ningún snapshot pasado disponible.

**Decisión:** obligatorio as-of join (`snapshot_date <= inquiry_at`) en Fase 5; el 7.62% sin historia pasada se marca como categoría separada.

**Relevancia práctica:** con una tasa de leakage potencial de 2 de cada 3 filas, un join naive no es un error marginal — invalidaría cualquier métrica de un modelo de disponibilidad entrenado así. Este es el hallazgo de mayor severidad de la Fase 1 (ver `reports/data_quality_log.md` §13).

---

## §C — Fase 2: distribución de leads por segmento

**Pregunta:** ¿cómo se distribuyen los 5,000 leads por sector, modalidad y tipo de usuario? Se reporta con intervalo de confianza, no solo el punto.

**Prueba estadística:** IC de Wilson (`src.stats_checks.proportion_ci`) por categoría.

**Resultado:** `search_sector` — Retail 30.6% [29.3,31.9], Office 29.0% [27.8,30.3], Industrial 25.0% [23.8,26.2], Land 15.5% [14.5,16.5]. `search_modality` — rent 50.1% [48.7,51.4], sale 29.8% [28.5,31.1], both 20.1% [19.1,21.3]. `user_type` — tenant_direct 39.1% [37.8,40.5], broker 36.1% [34.8,37.4], investor 19.9% [18.9,21.1], developer 4.9% [4.3,5.5].

**Decisión:** ninguna categoría dominante al punto de sesgar el pipeline (la más chica, `developer`, aún tiene n=243 e IC angosto) — no se requiere estratificación especial ni undersampling por segmento en el split de Fase 4.

**Relevancia práctica:** sirve de base para verificar que el split temporal train/val/test (Fase 4) no rompa el balance de segmentos por azar.

---

## §D — Fase 2: ¿el proxy de engagement (`scheduled_visit`) depende del segmento?

**Pregunta:** sin `outcomes.csv`, ¿el proxy más cercano a conversión que se puede construir con `inquiries` (que el broker agende visita) difiere por sector, modalidad o tipo de usuario?

**Prueba estadística:** chi-cuadrado de independencia (`scipy.stats.chi2_contingency`) segmento × proxy binario `has_scheduled_visit` (a nivel lead, `any()` sobre sus inquiries).

**Resultado:** tasa global 58.0%. sector: chi2=2.85, dof=3, p=0.416. modalidad: chi2=0.51, dof=2, p=0.773. user_type: chi2=3.57, dof=3, p=0.312. Ningún test rechaza independencia; tasas por categoría entre 55.8% y 59.9%, todos los IC95 solapados.

**Decisión:** no se puede afirmar "el sector X convierte más" con la evidencia disponible — los campos de segmento por sí solos no separan el proxy de engagement. Fase 4 debe apoyarse en features de interacción/comportamiento (fit presupuesto-precio, urgencia, canal, historial), no en sector/modalidad/tipo de usuario en solitario.

**Relevancia práctica:** contradice la heurística implícita del equipo de Growth de priorizar por segmento — es una de las hipótesis de negocio más accionables del EDA, y motiva por qué un modelo (vs. reglas por segmento) aporta valor real.

---

## §E — Fase 2: ¿estacionalidad o tendencia de crecimiento?

**Pregunta:** ¿la variación mensual de leads e inquiries refleja estacionalidad (estable, repetible) o una tendencia?

**Prueba estadística:** chi-cuadrado de bondad de ajuste (`scipy.stats.chisquare`) contra distribución uniforme mensual, sobre conteos de `leads.created_at` (18 meses) e `inquiries.inquiry_at` (19 meses, el último incompleto).

**Resultado:** leads: chi2=28.51, p=0.039 (variación mensual leve pero significativa, 237-315/mes, sin tendencia visible). inquiries: chi2=5,409.78, p≈0 (variación extrema: 263/mes en 2025-01 → 2,104/mes en 2026-06, ~8x).

**Decisión:** el resultado de inquiries no se interpreta como estacionalidad sino como tendencia de crecimiento sostenido; cualquier feature de "volumen reciente" en Fase 4/5 debe normalizarse contra la tendencia (p.ej. ratio vs. mes anterior o vs. mes del lead), no usar el conteo crudo. Se excluye 2026-07 de análisis mensuales por estar incompleto.

**Relevancia práctica:** un chi2 GOF significativo no distingue tendencia de estacionalidad real por sí solo — con solo 18-19 meses de historia no se puede aislar un componente estacional anual; se documenta la limitación en vez de sobre-interpretar el resultado.

---

## §F — Fase 2: dinámica de mercado — correlaciones y consistencia entre `market_context` e `inquiries`

**Pregunta:** ¿`recent_occupancy_rate`, `absorption_velocity_days` y `avg_price_sqm_mxn` se relacionan entre sí como esperaría la intuición de mercado? ¿`market_context.recent_inquiry_volume` es consistente con el volumen de inquiries observado directamente en la tabla `inquiries`?

**Prueba estadística:** correlación de Spearman (`scipy.stats.spearmanr`), por no asumir relación lineal ni normalidad.

**Resultado:** `avg_price_sqm_mxn` vs. `recent_occupancy_rate`: ρ=0.403, p=6.6e-21, n=500. `absorption_velocity_days` vs. `recent_occupancy_rate`: ρ=-0.210, p=2.2e-06, n=500 (ambos con sentido de negocio). `recent_occupancy_rate` vs. `recent_inquiry_volume`: ρ=0.005, p=0.916 (nulo). `absorption_velocity_days` vs. `recent_inquiry_volume`: ρ=-0.083, p=0.063 (no significativo). Validación cruzada `recent_inquiry_volume` vs. conteo de inquiries recalculado desde `inquiries` por (corredor, sector, mes): ρ=-0.015, p=0.789, n=311 — se verificó que `corridor` y `sector` calzan exactamente entre `spots` y `market_context` (0 valores discrepantes), por lo que el resultado no es un artefacto de llaves.

**Decisión:** tratar `market_context` como fuente de contexto de mercado independiente — no derivable ni validable cruzándola con `inquiries`/`spots`. Usar `avg_price_sqm_mxn` y `absorption_velocity_days` como contexto razonable para Fase 5 (correlación con ocupación tiene sentido); usar `recent_inquiry_volume` como proxy de demanda real requiere cautela explícita en cualquier reporte.

**Relevancia práctica:** evita el error de "corregir" o promediar `recent_inquiry_volume` con el conteo real de `inquiries` asumiendo que deberían coincidir — son señales complementarias, no la misma medición con ruido.

---

## §G — Fase 3: ¿qué ventana temporal para el proxy de conversión, y cuánta censura implica?

**Pregunta:** definido el éxito como `broker_response=='scheduled_visit'` en alguna inquiry del lead, ¿qué ventana desde `leads.created_at` balancea cobertura del evento vs. pérdida de leads por censura (dato disponible solo hasta `inquiries.inquiry_at` máx. = 2026-07-13)?

**Prueba estadística:** no es un test de hipótesis — es cuantificación directa (percentiles de tiempo-hasta-evento + barrido de ventanas) del trade-off, tal como exige la regla transversal para decisiones de diseño.

**Resultado:** tiempo hasta el primer `scheduled_visit` (n=2,900 leads que alguna vez lo tuvieron): mediana 8.7 días, p75=47.7, p90=204.8, p95=304.4, p99=439.3, máx=534.6 — cola muy larga. Barrido de ventanas:

| window (días) | % leads censurados | % scheduled_visit capturado |
|---:|---:|---:|
| 30 | 3.3% | 73.1% |
| 60 | 8.7% | 76.4% |
| **90** | **13.8%** | **80.5%** |
| 120 | 19.2% | 83.2% |
| 180 | 30.3% | 88.0% |

**Decisión:** WINDOW=90 días. Retiene 86.2% de los leads como cohorte etiquetada (4,311/5,000) y captura 80.5% de los eventos de éxito que ocurrirán alguna vez — mejor punto de equilibrio que 60 (menos cobertura) o 120+ (pierde demasiada cohorte reciente). Implementado en `src.features.build_lead_quality_target(leads, inquiries, window_days=90)`.

**Resultado del target:** balance de clases en la cohorte observada (n=4,311): 45.02% positivos, IC95 Wilson [43.54%, 46.51%].

**Relevancia práctica:** el proxy mide **"conversión dentro de 90 días"**, no "conversión eventual" — un ~19.5% de los leads que sí habrían agendado visita tarde quedan etiquetados como negativos por construcción. Esto es una limitación explícita del proxy, no un error: se documenta así en el notebook narrativo en vez de presentarlo como "tasa de conversión real". El balance resultante (45%) es mucho menos extremo que una tasa de cierre real típica — otra razón para no confundir este proxy con conversión final.

---

## §H — Fase 3: ¿son seguras como feature las columnas de `inquiries` propias del lead?

**Pregunta:** `asked_visit` (y el resto de campos de `inquiries` generados por el propio lead) ocurren cronológicamente antes de `broker_response`, ¿son entonces features válidas para el Lead Quality Model, o constituyen una leakage trap funcional?

**Prueba estadística:** chi-cuadrado de independencia entre `asked_visit_any` (calculado dentro de la misma ventana de 90 días usada para el target) y el target.

**Resultado:** chi2=224.63, dof=1, p=8.9e-51. Tasa de éxito 33.1% si el lead nunca pidió visita vs. 55.9% si la pidió alguna vez — fuertemente dependiente.

**Decisión:** se excluyen del Lead Quality Model todas las columnas de `inquiries` propias del lead que solo existen una vez generada la inquiry (`channel`, `message_length`, `requested_area_sqm`, `requested_budget_mxn_rent_monthly`, `requested_budget_mxn_sale_total`, `urgency_days`, `asked_visit`), además de las que definen el target directamente (`broker_response`, `broker_response_hours`). Codificado en `src.features.POST_CREATION_INQUIRY_COLS` y `OUTCOME_LEAKAGE_COLS`.

**Relevancia práctica:** el criterio de exclusión no es solo temporal (ocurre antes/después del target) sino de **diseño de producto**: el Lead Quality Model debe poder scorear un lead en el momento en que se crea (t=0), antes de que exista ninguna inquiry propia — usar campos que solo existen después de ese instante es leakage funcional aunque cronológicamente antecedan a `broker_response`. Las features válidas para Fase 4 vienen de `leads` (sector, presupuesto, tipo de usuario, ubicación, y el historial *previo* a este lead: `prior_searches`, `prior_inquiries`, `has_converted_before`) y de `market_context` conocido a la fecha de creación.

---

## §I — Fase 4: ¿por qué el AUC del Lead Quality Model es tan bajo (≈0.49)?

**Pregunta:** antes de aceptar un modelo con AUC≈0.49 en test, ¿es un problema de modelado (features mal combinadas, hiperparámetros) o de ausencia real de señal individual?

**Prueba estadística:** AUC univariado (`roc_auc_score` de cada feature numérica sola, con el signo que maximiza AUC) para las 18 features numéricas; chi-cuadrado de independencia para las 9 categóricas — sobre el cohorte Gold completo (n=4,311), no solo el split de test.

**Resultado:** las 18 features numéricas tienen AUC univariado entre 0.500 y 0.517 (la más fuerte: `absorption_velocity_days`=0.517). Las 9 categóricas tienen p-value entre 0.075 (`preferred_municipality`) y 0.983 (`search_modality`) — ninguna por debajo de 0.05.

**Decisión:** se acepta que, con las features t=0 disponibles, no hay señal individual explotable — no es un problema de especificación del modelo. Se valida con LightGBM (captura no-linealidades e interacciones) y aun así el AUC de test no mejora de forma significativa (§ver `experiments_log.md`, bootstrap CI incluye 0).

**Relevancia práctica:** evita la tentación de "seguir iterando hiperparámetros" cuando el problema es de datos, no de modelo — la recomendación correcta es de producto/datos (features de comportamiento temprano o inventario, no más tuning), documentado en Fase 8.

---

## §J — Fase 4: la tendencia temporal del target — real pero no explotable causalmente

**Pregunta:** ¿el mes de creación del lead predice el target mejor que cualquier atributo del lead? Si es así, ¿se puede usar en producción?

**Prueba estadística:** correlación punto-biserial (`scipy.stats.pointbiserialr`) entre `month_idx` (índice de mes, 1-16) y el target; AUC univariado de `month_idx`; comparado contra una **tasa base móvil causal** de 60 días (calculada solo con leads *anteriores* a cada lead, replicable en producción sin ver el futuro).

**Resultado:** `month_idx` (hindsight): ρ=0.164, p=2.1e-27, AUC=0.5948 — la señal individual más fuerte de todas las probadas. Tasa base móvil causal de 60 días: AUC=0.5866 global, pero **0.5249 en val y 0.4687 en test** (por debajo de azar) al evaluarse prospectivamente.

**Decisión:** no se incluye `month_idx` ni la tasa móvil como feature de producción. El AUC de `month_idx` es en gran parte *hindsight bias* — conocer en qué mes ocurrió un lead dentro del rango observado ya completo es informativo únicamente porque el analista ve todo el período de una vez; un estimador causal de esa misma tendencia (que es lo único disponible en producción real) no generaliza mes a mes.

**Relevancia práctica:** ejemplo concreto de por qué no basta con mirar el AUC univariado de una variable temporal sin verificar si es explotable *prospectivamente* — un error común que habría inflado artificialmente el resultado reportado si no se hubiera hecho la comparación causal vs. hindsight.

---

## §K — Fase 4: cuantificación del efecto de la leakage trap (`asked_visit`)

**Pregunta:** ¿cuánto infla el AUC reintroducir `asked_visit_any`, la variable que Fase 3 marcó como leakage funcional (§H)?

**Prueba estadística:** comparación directa de AUC con y sin la variable, en dos esquemas de validación (split temporal y CV 5-fold no temporal), para descartar que la mejora sea un artefacto de un esquema de validación en particular.

**Resultado:** split temporal (test): 0.4915 (sin) → 0.5662 (con), +0.0747. CV 5-fold: 0.5009±0.017 (sin) → 0.6110±0.012 (con), +0.1101. Ambos esquemas muestran una mejora sustancial y consistente en dirección.

**Decisión:** confirma la decisión de Fase 3 de excluir `asked_visit` (y el resto de `POST_CREATION_INQUIRY_COLS`) del modelo primario — el efecto es real y medible, no hipotético.

**Relevancia práctica:** cuantifica exactamente el tipo de resultado "demasiado bueno" que debería levantar sospecha en un modelo de producción — un salto de ~0.10-0.11 en AUC-CV por una sola variable es la magnitud típica de una leakage trap, no de una feature genuinamente predictiva.

---

## §L — Fase 5: ¿la disponibilidad de inventario predice el proxy de conversión? (justifica heurística sobre modelo)

**Pregunta:** antes de construir el Inventory Availability Model, ¿la disponibilidad real del spot exacto en el momento de la consulta se relaciona con `scheduled_visit`? Si sí, hay caso para un modelo supervisado; si no, un modelo estaría ajustando ruido (mismo criterio que en Fase 4).

**Prueba estadística:** chi-cuadrado de independencia entre `is_available` (spot exacto, as-of `inquiry_at`, mismo principio de as-of join de Fase 1 §13) y el proxy `broker_response=='scheduled_visit'`, a nivel inquiry (n=20,856 con al menos un snapshot pasado, de 22,576 totales).

**Resultado:** chi2=1.84, p=0.174 — no significativo. Tasa de éxito 19.4% cuando el spot no estaba disponible vs. 20.2% cuando sí — prácticamente idéntica.

**Decisión:** no se entrena un modelo supervisado de disponibilidad → outcome (estaría modelando ruido, igual que se decidió no forzar LightGBM en Fase 4 cuando el CI incluía 0). Se construye una **heurística de reglas de negocio** (`src.features.build_inventory_availability`): matching de dos niveles (tight = mismo corredor; broad/fallback = mismo municipio) sobre inventario activo con disponibilidad as-of, con un score saturante `n/(n+k)` calibrado con `k_tight=2.0` (coincide exactamente con la mediana de matches positivos observados) y `k_broad=3.0` (deliberadamente más conservador, un match de fallback es una señal más incierta).

**Resultado del matching (n=5,000 leads, as-of `created_at`):** 45.1% sin match exacto en su corredor preferido; el fallback a nivel municipio rescata 12.1 puntos porcentuales; 33.0% queda sin ningún inventario disponible (ni exacto ni alternativo) — "inventario insuficiente" explícito, no un cero silencioso.

**Relevancia práctica:** el resultado no significativo del chi2 no significa que la disponibilidad "no importe" para el negocio — significa que no es predictiva de *este proxy específico* (que mide intención/engagement del broker, no factibilidad de cierre real, limitación ya documentada en §G). El Inventory Availability Model cumple una función distinta y complementaria: evitar que Growth invierta esfuerzo en leads de alta calidad predicha que el inventario actual no puede atender — una restricción de negocio, no un segundo intento de predecir `scheduled_visit`.

---

## §M — Fase 6: ¿el score combinado mejora la priorización, y sobre qué criterio?

**Pregunta:** `Lead Opportunity Score = Lead Quality × Inventory Availability` (fórmula del enunciado) — ¿mejora esto sobre alternativas más simples (solo calidad, solo disponibilidad, o el `lead_score_internal` que ya usa Growth)? Se prueban dos criterios distintos de "mejora" por separado, porque no son lo mismo.

**Criterio 1 — ranking del proxy de conversión (held-out, split temporal, n=640):**

| score | AUC test |
|---|---:|
| Lead Opportunity Score (combinado) | 0.5137 |
| Lead Quality solo | 0.4915 |
| Availability solo | 0.5232 |
| `lead_score_internal` (naive actual) | 0.5524 |

Bootstrap CI diferencia (combinado − naive interno): **[-0.102, +0.026]** (incluye 0). Bootstrap CI diferencia (combinado − solo calidad): **[-0.032, +0.080]** (incluye 0). **Ninguna diferencia es estadísticamente significativa** — consistente con Fase 4/5: no hay señal fuerte que combinar para predecir este proxy específico.

**Criterio 2 — esfuerzo desperdiciado en leads sin inventario, top-30% por capacidad de Growth (n=5,000, sin necesidad de label):**

| criterio de priorización | % con inventario insuficiente en el top-30% |
|---|---:|
| población total | 33.0% |
| top-30% por Lead Quality solo | 36.4% |
| top-30% por `lead_score_internal` (naive actual) | 32.9% |
| **top-30% por Lead Opportunity Score (combinado)** | **0.0%** |

**Decisión:** el valor del score combinado no está en el Criterio 1 (ranking del proxy) sino en el Criterio 2 (factibilidad operativa) — por construcción matemática, `availability_score=0` fuerza `lead_opportunity_score=0`, así que ningún lead sin inventario puede aparecer en el top-N. Esto es demostrable sin depender de la calidad del proxy de conversión, a diferencia del Criterio 1.

**Relevancia práctica:** reportar solo el Criterio 1 (como haría un análisis ingenuo) daría la impresión de que combinar "no sirvió". La contribución real y medible es operativa: contactar por el score combinado nunca desperdicia esfuerzo en inventario inexistente, mientras que priorizar por calidad sola o por el score interno actual arrastra la tasa base de infeasibilidad (~33-36%) al top de la lista. Se reportan ambos criterios explícitamente para no ocultar la limitación del Criterio 1 detrás del éxito del Criterio 2.

**Nota adicional (correlación del score final con sus componentes):** Spearman(final, lead_quality_score)=0.066 (p=2.8e-6) vs. Spearman(final, availability_score)=0.978 (p≈0) — el ranking del score combinado está hoy determinado casi enteramente por disponibilidad, porque `lead_quality_score` tiene rango muy estrecho (std=0.064, consecuencia directa del AUC≈0.49 de Fase 4). Si el Lead Quality Model mejora en el futuro (más datos, features de comportamiento), el balance de esta correlación cambiaría — se documenta explícitamente para que no se lea como una propiedad permanente del diseño, sino como reflejo del estado actual de los datos.

---

## §N — Remediación post-auditoría: 2 fugas temporales corregidas en `src/features.py`

**Contexto:** una auditoría independiente (`reports/validation_audit.md`, hallazgos C2 y C3) encontró dos fugas temporales reales no detectadas en la construcción original — el código no las había re-probado, solo las había asumido correctas por comentario.

**C2 — `build_inventory_availability`:** el pool de spots candidatos no filtraba por `spots.created_at <= ref_date`. La auditoría cuantificó hasta 76% de spots "del futuro" en el pool crudo para leads tempranos. **Corrección:** se agregó el filtro `pool[pool["created_at"] <= ref_date]` en `_match_candidates` (aplicado en `build_inventory_availability` y `recommend_fallback_spots`).

**Verificación del impacto real (no asumido):** se confirmó que `availability_snapshot` nunca tiene un snapshot fechado antes del `created_at` de su propio spot (0/30,000 filas) — es decir, `_is_available_asof` ya excluía implícitamente los spots futuros porque estos no podían tener historial de disponibilidad antes de existir. Tras la corrección, `n_tight_matches`/`n_broad_matches`/`availability_score` **no cambiaron de forma perceptible** (medias idénticas a 3 decimales, % inventario insuficiente 32.98% vs. 33.0% original). **Conclusión:** el bug era real y la corrección es correcta (defensa en profundidad — el código ahora hace explícitamente lo que su docstring siempre afirmó), pero su impacto numérico en todos los resultados ya reportados de Fase 5/6 fue nulo en la práctica, verificado empíricamente, no asumido.

**C3 — `sector_median_price_sqm_sale`:** se calculaba como mediana estática sobre toda la tabla `spots`, sin corte temporal, con un comentario que afirmaba "no es leakage temporal" — la auditoría demostró que esa afirmación era falsa (hasta 76.5% de spots futuros para leads tempranos). **Corrección:** se reemplazó por una mediana acumulada (`expanding().median()`) por sector, unida a cada lead vía `merge_asof(..., direction="backward")` sobre el `created_at` real del lead — mismo patrón as-of ya usado para `market_context` y para `availability_snapshot` (Fase 1 §13).

**Verificación del impacto real:** los valores as-of resultantes están dentro de ±2% de la mediana estática (leakage) original por sector — el nivel de precios no varía mucho en el tiempo en estos datos sintéticos. El AUC univariado de `budget_market_ratio_sale` (que depende de esta variable) pasó de 0.5093 a 0.5075 — diferencia dentro del ruido, no cambia ninguna conclusión de Fase 4.

**Relevancia práctica de esta sección:** ambas fugas eran reales y la corrección era necesaria por integridad metodológica (el código debe hacer lo que dice hacer), pero ninguna cambió una sola conclusión de negocio ya reportada — se verificó explícitamente en vez de asumirlo, siguiendo la misma regla transversal que gobierna el resto del proyecto. Pipeline completo (`01`→`06` + notebook narrativo) re-ejecutado desde cero tras el fix, 0 errores.

---

## §O — Registro consolidado de las 5 fugas de datos encontradas (índice, no duplica detalle)

Tabla de referencia rápida — cada fuga tiene su detalle completo en la sección/archivo citado; esta tabla solo consolida las 5 en un solo lugar para no tener que recorrer todos los reports para verlas juntas (fusionado desde `reports/bitacora.md` al archivar ese documento).

| ID | Descripción | Encontrada en | Corrección | Impacto verificado | Detalle completo |
|---|---|---|---|---|---|
| **L1** | `availability_snapshot`↔`inquiries` sin corte de fecha — 65.06% de pares caen en el futuro, 7.62% de inquiries sin snapshot pasado | Fase 1 | As-of join obligatorio (`snapshot_date ≤ inquiry_at`) en todo el proyecto | Leakage trap de mayor severidad del dataset original | `reports/data_quality_log.md` §13 |
| **L2** | `asked_visit` y campos propios de `inquiries` como feature — correlaciona con el target (chi²=224.63, p=8.9e-51) pero no existe en t=0 | Fase 3–4 | Excluida como feature de producción | Reintroducirla infla AUC 0.49→0.57 (test), 0.50→0.61 (CV) — confirma que excluirla era necesario | `reports/experiments_log.md`, §H/§K de este archivo |
| **L3** | Pool de spots sin filtro `created_at ≤ ref_date` en `build_inventory_availability` — hasta 76% de spots "del futuro" en el pool crudo | Auditoría (`validation_audit.md`, C2) | Filtro `pool[pool["created_at"] <= ref_date]` en `_match_candidates` | Nulo en la práctica — `availability_snapshot` nunca predata la creación de su propio spot (0/30,000), el bug ya estaba filtrado implícitamente | §N de este archivo |
| **L4** | `sector_median_price_sqm_sale` sin corte temporal — hasta 76.5% de spots futuros para leads tempranos | Auditoría (`validation_audit.md`, C3) | Mediana acumulada as-of vía `merge_asof` | Valores dentro de ±2%, AUC univariado 0.5093→0.5075 — diferencia de ruido | §N de este archivo |
| **L5** | Regla "evidencia antes de decisión" rota en 3 celdas del notebook narrativo (afirmaban resultados sin código de respaldo inmediato) | Auditoría (`validation_audit.md`, C4) | 4 celdas de código nuevas insertadas, recalculando en vivo cada resultado citado | Trazabilidad restaurada — no es leakage de datos, es leakage de confianza en el documento | `reports/validation_audit.md` |

**Por qué esto importa más que un número de performance:** el hallazgo central de Fase 4 (AUC≈0.49, sin señal) solo es creíble porque se probó activamente que no era un error — reintroducir una fuga conocida (L2) recupera exactamente la magnitud de AUC "artificial" que uno esperaría, confirmando que el modelo honesto es el correcto, no uno mal implementado.
