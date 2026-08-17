# Experiments Log — Fase 4 (Lead Quality Model)

Motor completo en `notebooks/pipeline/02_feature_engineering.ipynb` (Gold) y `03_lead_quality_train.ipynb` (entrenamiento). Cohorte: 4,311 leads con label (target = `scheduled_visit` dentro de 90 días, ver `stats_validation_log.md` §G), split **temporal** 70/15/15.

## Split temporal y balance de clases

| split | n | fechas | % positivos | IC95 |
|---|---:|---|---:|---|
| train | 3,025 | 2025-01-01 → 2025-11-28 | 41.1% | [39.3%, 42.8%] |
| val | 646 | 2025-11-29 → 2026-02-03 | 52.8% | [48.9%, 56.6%] |
| test | 640 | 2026-02-04 → 2026-04-14 | 55.9% | [52.1%, 59.7%] |

**Nota:** el balance de clases cambia fuertemente entre splits (41%→53%→56%) — no es un artefacto del split, es la tendencia temporal real del target (ver más abajo). Se reporta explícitamente porque condiciona cómo leer las métricas de val/test frente a train.

## Baseline vs. candidato

| modelo | split | AUC-ROC | LogLoss | AUC-PR | Brier |
|---|---|---:|---:|---:|---:|
| Logistic Regression | train | 0.5976 | 0.6619 | 0.4999 | 0.2348 |
| Logistic Regression | val | 0.4681 | 0.7445 | 0.5029 | 0.2743 |
| Logistic Regression | test | 0.4915 | 0.7460 | 0.5555 | 0.2751 |
| LightGBM | train | 0.9423 | 0.5010 | 0.9251 | 0.1594 |
| LightGBM | val | 0.4693 | 0.7657 | 0.5105 | 0.2824 |
| LightGBM | test | 0.4932 | 0.7579 | 0.5586 | 0.2792 |

## Diagnóstico de over/underfitting (gap train→val, AUC)

| modelo | train | val | gap |
|---|---:|---:|---:|
| Logistic Regression | 0.5976 | 0.4681 | 0.1295 |
| LightGBM | 0.9423 | 0.4693 | **0.4730** |

LightGBM memoriza el ruido de train (AUC=0.94) sin generalizar — gap 3.6x mayor que el de LogReg. Con solo 3,025 filas de train y ~70 columnas post one-hot, esto es sobreajuste clásico, no una señal real que la regularización (num_leaves=15, min_child_samples=30, subsample/colsample=0.8, reg_lambda=1.0) no haya podido evitar del todo.

## Bootstrap CI: ¿se justifica la complejidad de LightGBM?

- Diferencia de AUC (LightGBM − LogReg) en test: **+0.0018**, IC95 bootstrap = **[-0.043, +0.045]** (n_boot=3000) — incluye 0.
- Diferencia de LogLoss (LogReg − LightGBM) en test: **-0.0119**, IC95 = **[-0.030, +0.006]** — también incluye 0.

**Decisión: no se justifica la complejidad extra de LightGBM.** Ambos intervalos incluyen 0 y, combinado con el gap de overfitting 3.6x mayor, se elige **Logistic Regression** como modelo final — más simple, más robusto, igual de (poco) informativo en test.

## Por qué el AUC es tan bajo — diagnóstico feature por feature

Ver `reports/stats_validation_log.md` §I. Resumen: **las 18 features numéricas y categóricas disponibles en t=0 tienen, cada una por separado, AUC univariado entre 0.50 y 0.52 o chi² con p>0.07** — no hay señal individual que combinar. Confirmado con CV 5-fold no temporal (AUC=0.5009±0.017) además del split temporal.

## La tendencia temporal (no explotable causalmente) — ver §J

`month_idx` (mes de creación, en hindsight) tiene AUC=0.5948 — la variable individual más fuerte de todas, muy por encima de cualquier atributo del lead. Pero un estimador **causal** (tasa base móvil de 60 días, calculada solo con leads previos) tiene AUC=0.52 en val y **0.47 en test** — peor que azar. La tendencia es real pero demasiado ruidosa mes a mes para explotarse prospectivamente; no se incluye como feature de producción.

## Con y sin variable leakage-suspect (`asked_visit_any`) — ver §K

| | AUC test (split temporal) | AUC CV 5-fold (no temporal) |
|---|---:|---:|
| Sin leakage (features t=0) | 0.4915 | 0.5009 ± 0.017 |
| Con `asked_visit_any` reintroducida | 0.5662 | 0.6110 ± 0.012 |

Reintroducir una sola columna que Fase 3 marcó como leakage funcional (`asked_visit`, propia de las inquiries del lead) sube el AUC ~0.08-0.11 puntos de forma consistente en ambos esquemas de validación — confirma cuantitativamente que la decisión de excluirla en Fase 3 era necesaria, y sirve de evidencia de cuánto puede inflar los resultados una leakage trap no detectada.

## Calibración (modelo final: Logistic Regression, test)

Reliability diagram con 8 bins (por cuantil) en el notebook — Brier score = **0.2751**. Con AUC≈0.49 la calibración es de utilidad limitada: el modelo no ordena leads de forma confiable, así que una probabilidad bien calibrada en promedio no se traduce en una priorización útil caso por caso.

## Threshold analysis (ligado a capacidad de Growth)

| capacidad | n leads contactados | threshold | precision | recall |
|---:|---:|---:|---:|---:|
| 10% | 64 | 0.503 | 0.500 | 0.089 |
| 20% | 128 | 0.476 | 0.555 | 0.198 |
| 30% | 192 | 0.454 | 0.578 | 0.310 |
| 40% | 256 | 0.437 | 0.566 | 0.405 |
| 50% | 320 | 0.412 | 0.566 | 0.506 |

La precisión se mantiene prácticamente plana (~0.50-0.58) sin importar cuánta capacidad se use — la firma de un modelo sin poder de ranking real: contactar al 50% de los leads "mejor puntuados" da casi la misma tasa de éxito que contactar al 10%. Contraste de referencia: tasa base en test = 55.9%; ninguna banda de threshold supera claramente esa tasa base.

## Análisis de errores por segmento (top-30% de capacidad, test)

- Global: 311 correctos, 248 falsos negativos, 81 falsos positivos (n=640).
- Por sector: tasa de falso negativo entre 33.8% (Retail) y 46.7% (Office) — Office concentra más error que Retail a simple vista.
- Por tipo de usuario: `tenant_direct` tiene la tasa de falso negativo más alta (44.7%) y la de falso positivo más baja (8.9%) — el modelo tiende a ser conservador con este segmento, consistente con no tener señal real para discriminarlo (empuja hacia la clase mayoritaria del entrenamiento).
- **Prueba formal (no solo lectura visual del rango):** chi² de independencia de `error_type` (FN/FP/correcto) × segmento — por sector: chi²=10.87, dof=6, p=0.093; por tipo de usuario: chi²=11.00, dof=6, p=0.088 (`reports/final_audit.md`, re-derivado independientemente). Ninguno alcanza significancia al umbral convencional de 0.05, pero ambos están en zona gris (0.08-0.09), no claramente nulos — la lectura correcta es "sin evidencia suficiente para afirmar heterogeneidad de error por segmento con este tamaño de muestra", no "no hay brechas sistemáticas". No cambia ninguna decisión de producto (el modelo sigue sin AUC útil en ningún segmento, Fase 4 §I), pero se documenta con el p-value explícito para no sobre-redondear un resultado ambiguo a una negación categórica.

## Checkpoint — Fase 4

**Conclusión honesta:** con las features disponibles en `leads` en el momento de creación (t=0), la señal de Lead Quality para este proxy es prácticamente inexistente (AUC≈0.49-0.50). Esto no es un bug — se verificó con 3 métodos independientes (split temporal, CV 5-fold, AUC univariado por feature) y se confirmó que reintroducir una variable de leakage sí produce una mejora medible, descartando un error de implementación. El hallazgo en sí (más que el modelo) es el resultado principal de esta fase — ver recomendaciones de producto en Fase 8.
