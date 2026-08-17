# Plan de ejecución — Prueba Técnica Spot2 (Lead Opportunity Score)

Rediseño v2. Cambios respecto a la versión anterior:
1. **Un solo notebook narrativo** (`00_hallazgos_traza_completa.ipynb`) contiene la historia de inicio a fin, bien documentada — es el entregable que se lee. Los notebooks/scripts modulares son el motor, no la narrativa.
2. **Ninguna decisión se toma sin validación estadística previa** — cada fase tiene un gate explícito de "análisis antes de decisión".
3. **Trazabilidad sin MLOps**: aunque no hay monitoreo real, el notebook deja diseñado (y calculado, donde aplica con los datos disponibles) cómo se detectaría overfitting, underfitting, degradación y cambios en la distribución de clases.

---

## Fase 0 — Setup del proyecto y arquitectura de notebooks

**Regla de arquitectura (importante):**

```
spot2-assessment/
├── data/candidate/{csv,parquet}/        (Raw, no tocar)
├── notebooks/
│   ├── 00_hallazgos_traza_completa.ipynb   ← ÚNICO notebook narrativo/final
│   │                                          Aquí vive TODA la historia:
│   │                                          decisión → evidencia estadística →
│   │                                          resultado → siguiente decisión.
│   │                                          Es el que se entrega y se lee.
│   ├── pipeline/                            ← notebooks modulares (motor, no narrativa)
│   │   ├── 01_data_validation.ipynb
│   │   ├── 02_feature_engineering.ipynb
│   │   ├── 03_lead_quality_train.ipynb
│   │   ├── 04_inventory_availability.ipynb
│   │   └── 05_score_combination.ipynb
├── src/
│   ├── config.py            # seed, paths, cortes temporales
│   ├── data_quality.py      # validaciones (fase 1)
│   ├── stats_checks.py      # pruebas estadísticas reutilizables (fase transversal)
│   ├── features.py          # feature engineering (Gold)
│   ├── eval.py               # métricas, calibración, threshold, drift proxies
│   └── traceability.py      # logging de experimentos y checks de over/underfitting
├── reports/
│   ├── data_quality_log.md
│   ├── stats_validation_log.md    # NUEVO — cada decisión con su prueba estadística
│   ├── experiments_log.md
│   └── traceability_design.md     # NUEVO — diseño de monitoreo sin implementarlo
├── outputs/{one_pager.pdf, slides.pdf}
└── README.md
```

**Por qué esta separación:** los notebooks de `pipeline/` pueden ensuciarse con exploración, pruebas fallidas, iteración de hiperparámetros — eso es normal y necesario. El notebook `00_hallazgos_traza_completa.ipynb` **importa resultados ya limpios** desde `src/` y `pipeline/` (vía funciones, no copiando código) y narra: qué se hizo, con qué evidencia se decidió, qué se obtuvo, y qué se decidió a partir de eso. Un evaluador debe poder leer solo ese notebook de arriba a abajo y entender el 100% del razonamiento sin abrir los demás.

**Checkpoint de salida:** estructura creada, `src/stats_checks.py` con funciones base listas (test de proporciones, KS, chi-cuadrado, bootstrap CI) antes de generar cualquier hallazgo.

---

## Regla transversal — Gate de validación estadística antes de decidir

Aplica en **todas** las fases siguientes, no solo en modelado. Antes de escribir cualquier decisión de negocio o técnica en el notebook narrativo, debe existir en la celda inmediatamente anterior una prueba o cálculo que la respalde. Formato obligatorio por decisión:

```
Pregunta → Prueba estadística usada → Resultado (con intervalo/valor-p) →
Decisión → Relevancia práctica (no solo significancia)
```

Ejemplos de pruebas a tener listas en `src/stats_checks.py` desde el inicio:
- Comparación de proporciones/tasas entre segmentos (test de proporciones, chi-cuadrado de independencia) — para afirmar "el sector X convierte más que el sector Y".
- Comparación de distribuciones numéricas entre grupos (Mann-Whitney/KS, dado que precios y áreas no serán normales) — para afirmar diferencias de presupuesto o precio entre segmentos.
- Bootstrap para intervalos de confianza de métricas de modelo (AUC, log-loss) — un solo número de test set no es suficiente con ~5K filas.
- Test de estabilidad temporal (comparar distribución de una variable entre dos ventanas de tiempo, vía KS o PSI) — reutilizable luego para la sección de drift.

---

## Fase 1 — Iteración y validación de datos (Raw → Silver)

Se ejecuta en `pipeline/01_data_validation.ipynb`, se resume en `00_hallazgos_traza_completa.ipynb`.

### 1.1 Carga e inventario inicial
- [ ] Cargar las 6 tablas (Parquet). Shape, dtypes, % nulos, cardinalidad, rango de fechas.
- [ ] Verificar unicidad de llaves primarias y relación 1:1 `spots`↔`spot_attributes` (huérfanos en ambas direcciones).

### 1.2 Validaciones de negocio específicas (con evidencia, no solo verificación binaria)
- [ ] **Nulos estructurales vs. reales por modalidad**: confirmar programáticamente que `price_*_rent`/`maintenance_cost_mxn` son nulos si y solo si `modality == 'sale'`, y simétricamente para `sale`. Reportar el % de excepciones encontradas (si hay, son nulos reales, no estructurales) — esto ya es en sí mismo un mini-análisis, no una regla ciega.
- [ ] Mismo chequeo cruzado en `leads.search_modality` vs. presupuestos, y en `inquiries` vs. `requested_budget_*`.
- [ ] Verificar `price_total ≈ area_sqm × price_sqm` con distribución del error residual (no solo pass/fail) — identifica si el descuadre es ruido de redondeo o error sistemático.
- [ ] Verificar compatibilidad de modalidad en `inquiries` — cuantificar violaciones, no solo detectarlas.
- [ ] Corredor vs. municipio: calcular empíricamente cuántos corredores cruzan más de un municipio antes de decidir cómo agregar geográficamente.
- [ ] Consistencia `days_until_available == 0 ⟺ is_available == True`.

### 1.3 Outliers — clasificación con evidencia estadística
- [ ] Detección por sector y modalidad (IQR o z-score sobre transformación log si la distribución es asimétrica — **validar la asimetría con un test o al menos skewness antes de decidir la transformación**).
- [ ] Cada cluster de outliers: clasificar (error de captura / corrupto / humano / válido infrecuente / atípico con valor predictivo) con la evidencia que sustenta la clasificación, registrada en `reports/data_quality_log.md` en formato problema → evidencia → decisión → impacto.
- [ ] Decisión explícita por variable — nunca eliminación automática.

### 1.4 Dimensión temporal y riesgo de leakage
- [ ] Rango y solapamiento de fechas entre las 4 tablas con dimensión temporal.
- [ ] Marcar explícitamente qué columnas de `inquiries`/`availability_snapshot` pueden ser posteriores al `created_at` del lead — cuantificar cuántas filas quedarían afectadas si no se corta correctamente (esto es evidencia cuantitativa del riesgo, no solo una advertencia textual).

**Checkpoint de salida:** `reports/data_quality_log.md` cerrado, con cada decisión respaldada por número (%, conteo, o test), no por juicio cualitativo suelto. Resumen ejecutivo de esta fase ya escrito en el notebook narrativo antes de avanzar.

---

## Fase 2 — EDA de negocio (con prueba estadística por hallazgo)

- [ ] Distribución de leads por sector/modalidad/tipo de usuario — reportar también intervalos de confianza de las proporciones, no solo el %.
- [ ] Proxy exploratorio de actividad/respuesta por segmento vía `inquiries`, con test de independencia (chi-cuadrado) antes de afirmar que un segmento "convierte más".
- [ ] Estacionalidad: comparar distribución de leads/inquiries entre meses con prueba de homogeneidad, no solo gráfico.
- [ ] Dinámica de mercado por corredor/sector (`market_context`): correlación entre absorción/ocupación y volumen de leads, reportando el coeficiente y su significancia.
- [ ] Cada hallazgo del EDA que se use más adelante como supuesto de feature engineering debe quedar con su prueba en `reports/stats_validation_log.md`.

**Checkpoint:** hallazgos + hipótesis para modelado, cada una con su respaldo estadístico explícito, no solo descriptivo.

---

## Fase 3 — Definición del proxy de conversión

- [ ] Definir el evento de éxito, ventana temporal y punto de corte.
- [ ] Validar el proxy: comparar su distribución de clases (balance) con intervalo de confianza — dejar constancia explícita del desbalance real, porque determina la métrica principal a usar después (AUC-PR vs. AUC-ROC).
- [ ] Revisar leakage línea por línea contra el corte temporal cuantificado en 1.4.
- [ ] Documentar limitaciones del proxy.

**Checkpoint:** target construido, distribución de clases medida y documentada, leakage revisado con evidencia.

---

## Fase 4 — Lead Quality Model

- [ ] Split temporal train/validation/test — **reportar la distribución de clases en cada split** (si difiere mucho, es señal a documentar, no ignorar).
- [ ] Baseline: regresión logística regularizada.
- [ ] Modelo candidato: gradient boosting, comparado contra baseline con intervalo de confianza (bootstrap) sobre la diferencia de AUC/log-loss — decidir si la complejidad extra se justifica con ese intervalo, no con el punto estimado solo.
- [ ] **Diagnóstico de over/underfitting obligatorio**: curva de métrica train vs. validation (gap), y si el gap es amplio, análisis de causa (complejidad excesiva → underfitting/overfitting según dirección del gap).
- [ ] Calibración de probabilidades con reliability diagram + Brier score.
- [ ] Threshold analysis ligado a una decisión de negocio explícita.
- [ ] Análisis de errores por segmento.
- [ ] Reportar performance con y sin variables de leakage sospechosas.

**Checkpoint:** `reports/experiments_log.md` con baseline vs. final, gap train/val, calibración, e intervalo de confianza de la métrica principal.

---

## Fase 5 — Inventory Availability Model

- [ ] Definir disponibilidad (exacta vs. alternativa en mismo sector/corredor).
- [ ] Heurística basada en reglas sobre `availability_snapshot`, respetando el mismo corte temporal validado en Fase 1.4.
- [ ] Justificar heurística vs. modelo con el mismo criterio de valor incremental de la Fase 4.

---

## Fase 6 — Score combinado + fallback

- [ ] Fórmula de combinación justificada.
- [ ] Distribución del score resultante — comparar contra una distribución de referencia (p. ej. score uniforme o priorización naive) con test de diferencia.
- [ ] Estrategia de fallback por similitud.
- [ ] Evaluación del sistema combinado vs. priorización naive, con intervalo de confianza de la mejora reportada, no solo el número puntual.

---

## Fase 7 — Trazabilidad y detección de degradación (diseño, sin MLOps)

Esta fase vive tanto en `src/traceability.py` (funciones) como en una sección dedicada del notebook narrativo (`reports/traceability_design.md` como respaldo). No se implementa monitoreo en producción, pero se calcula lo que **sí es posible calcular con los datos actuales** como prueba de concepto, y se diseña el resto.

- [ ] **Overfitting/underfitting**: reportar el gap de métrica train vs. validation vs. test de la Fase 4 como el mecanismo de detección — definir explícitamente el umbral de gap que se consideraría alarmante y por qué.
- [ ] **Clases realmente distribuidas**: comparar la distribución de clases del proxy entre ventanas temporales (p. ej. primer tercio vs. último tercio del rango de fechas disponible) usando test de proporciones — esto es un proxy real y calculable de "concept drift" de la tasa base, no solo un ítem de wishlist.
- [ ] **Drift de features**: calcular PSI o KS entre la distribución de las features principales en train vs. test (ya disponible con los datos actuales) como prueba de concepto de lo que en producción correría periódicamente contra tráfico nuevo.
- [ ] **Diseño (no calculado, por falta de datos futuros) de**: cadencia de reentrenamiento, umbral de PSI/KS que dispararía alerta, métrica de negocio a vigilar además de la técnica (p. ej. tasa de conversión real de los leads con score alto, una vez haya feedback loop).
- [ ] Dejar explícito en el notebook narrativo qué de esta fase es **evidencia calculada hoy** y qué es **diseño para cuando exista producción** — no mezclar ambas cosas sin distinguirlas.

**Checkpoint:** sección de trazabilidad en el notebook narrativo que un evaluador pueda leer y saber exactamente qué se demostró con datos reales y qué queda como plan.

---

## Fase 8 — Comunicación y entregables

- [ ] One-pager ejecutivo (1 página, sin código, sin jerga).
- [ ] Slides (5–8, para 15 min).
- [ ] Visualización única que resuma la historia completa.
- [ ] Sección de producto (2 párrafos).
- [ ] Sección de escalabilidad (pipeline, monitoreo real futuro basado en el diseño de Fase 7, cadencia de reentrenamiento, latencia/volumen).

---

## Fase 9 — Uso de IA (documentado en tiempo real)

- [ ] Prompts reales usados, registrados conforme se usan, no reconstruidos después.
- [ ] Qué funcionó y qué no, por cada uso (feature engineering, hipótesis de EDA, evaluación de fallback, redacción, sesgos).

---

## Orden de dependencia y regla de ejecución para Claude Code

```
Fase 0 (setup + arquitectura de notebooks)
   └─▶ Fase 1 (validación de datos, con evidencia) ◀── EMPEZAR AQUÍ
          └─▶ Fase 2 (EDA, cada hallazgo con prueba estadística)
                 └─▶ Fase 3 (proxy de target + distribución de clases medida)
                        └─▶ Fase 4 (Lead Quality: baseline, gap train/val, calibración) ──┐
                        └─▶ Fase 5 (Inventory) ─────────────────────────────────────────┤
                                                     └─▶ Fase 6 (score + fallback)
                                                            └─▶ Fase 7 (trazabilidad/degradación)
                                                                   └─▶ Fase 8 (comunicación)
Fase 9 corre en paralelo desde Fase 1.
```

**Reglas de ejecución:**
1. Ninguna fase avanza sin que la anterior tenga su checkpoint escrito con evidencia numérica, no solo texto descriptivo.
2. Ninguna decisión entra al notebook narrativo (`00_hallazgos_traza_completa.ipynb`) sin la celda de prueba estadística que la respalda inmediatamente antes.
3. El notebook narrativo es el único entregable "de lectura" — todo lo demás en `pipeline/` y `src/` es soporte y debe poder ejecutarse de forma independiente, pero no se espera que el evaluador lo lea línea por línea.
4. La Fase 7 debe distinguir explícitamente evidencia calculada hoy vs. diseño para producción futura — no mezclar.