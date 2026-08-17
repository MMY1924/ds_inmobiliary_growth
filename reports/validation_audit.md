# Auditoría de Validación Independiente — Spot2 Lead Opportunity Score

Auditor externo, modo solo-lectura. Todas las cifras de esta auditoría fueron recalculadas
de forma independiente (no copiadas de `reports/*.md`) ejecutando notebooks en copias
temporales fuera del proyecto y corriendo scripts de verificación contra `src/*.py` y los
datos reales en `data/`. Ningún archivo del proyecto original fue modificado.

---

## 1. Resumen ejecutivo

**No está listo para entregar tal cual — es un trabajo analítico sólido y honesto, pero con
dos fallas objetivamente verificables que un evaluador notará de inmediato.** (1) Los tres
artefactos de comunicación (`outputs/one_pager.pdf`, `outputs/slides.pdf`,
`outputs/hero_chart.png`) **no tienen ningún código reproducible dentro del proyecto
entregado** — lo confirmé ejecutando el notebook narrativo en un clon limpio (solo datos
crudos + notebooks + `src/`) y falló con `FileNotFoundError` exactamente en la celda que
muestra `hero_chart.png`, porque nada en el repo lo genera. (2) Encontré **tres fugas
temporales nuevas, no detectadas por el propio proyecto**, en `src/features.py` — dos en el
Inventory Availability Model / `budget_market_ratio_sale` con evidencia cuantitativa de hasta
76% de "inventario futuro" filtrándose en el matching de leads antiguos, y una moderada en el
join de `market_context`. Aparte de esto, el trabajo es metodológicamente fuerte: split
temporal real, calibración, bootstrap CI, diagnóstico de over/underfitting con umbral
justificado, y — el punto más valioso — el equipo reporta honestamente un modelo de Lead
Quality sin señal (AUC≈0.49) en vez de forzar un resultado bonito. La regla transversal
("evidencia antes de decisión") se cumple en la gran mayoría de la traza, pero se rompe en al
menos 3 celdas markdown del notebook narrativo que citan resultados sin cálculo inmediatamente
antes dentro de ese mismo notebook.

---

## 2. Cobertura por criterio de rúbrica (assessment.md)

| Criterio | Peso | Score honesto | Evidencia clave |
|---|---:|---:|---|
| Fundamentos técnicos (EDA, feature engineering, modelado) | 20% | **80%** | EDA con IC/chi2/Spearman sólido (`00_hallazgos...ipynb` celdas 5-17, `stats_validation_log.md` §C-F). Feature engineering documentado, pero 3 fugas temporales nuevas encontradas en `src/features.py` (ver §3 abajo) que el propio proyecto no probó. |
| Lead Quality Model (calibración, validación, threshold) | 20% | **83%** | Split temporal real (`03_lead_quality_train.ipynb` celda 4), calibración con reliability diagram + Brier (celda 20), threshold ligado a capacidad de Growth (`src/eval.py::threshold_table`), bootstrap CI de la diferencia de modelos. Descuento: los resultados de calibración/threshold/leakage-trap se **narran sin código en notebook 00** (celdas MD 42-43, ver §4). |
| Inventory / Fallback (definición de disponibilidad, alternativas) | 15% | **68%** | Definición de dos niveles justificada con chi2 previo (p=0.174, decisión correcta de no forzar modelo). Pero: fuga temporal nueva y significativa (pool de spots activos sin filtro `created_at<=ref_date`, hasta 76% de inventario futuro en leads antiguos — ver §3). Además, la demostración de fallback (spots concretos recomendados) **no aparece en el notebook narrativo**, solo se referencia en `pipeline/05_score_combination.ipynb`. |
| Integración del score (combinación, evaluación conjunta) | 15% | **83%** | Fórmula del enunciado, dos criterios de evaluación distintos y bien diferenciados (ranking del proxy vs. factibilidad operativa) — es el hallazgo metodológico más fino del proyecto. Descuento menor: el score poblacional usado en Criterio 2/hero chart usa predicciones in-sample para el 70% de leads de train, mientras el AUC de Criterio 1 sí usa un modelo `_heldout` correcto — inconsistencia no documentada (impacto práctico bajo dado AUC≈0.49 de por sí). |
| Comunicación de negocio (one-pager, presentación) | 15% | **65%** | One-pager 1 página real, sin jerga, bien escrito. Slides 8 páginas (dentro de 5-8) pero con jerga técnica sin traducir. Hero chart claro. **Descuento fuerte:** cero reproducibilidad de estos 3 artefactos — no hay código en el proyecto que los genere (ver §3 en Hallazgos Críticos). |
| Pensamiento senior (tradeoffs, escalabilidad, producto, sesgos) | 15% | **80%** | Honestidad del AUC≈0.49, justificación heurística vs. modelo con evidencia, Fase 7 separa bien evidencia/diseño, análisis de sesgos (Fase 9) encontró disparidad geográfica real y sesgo de modelo por `user_type` no respaldado por los datos. Descuento: autenticidad de prompts de IA no verificable y con señales de reconstrucción (ver §3), sin corrección por comparaciones múltiples en ningún punto del proyecto. |

**Score ponderado total: ≈ 78%** (0.20×80 + 0.20×83 + 0.15×68 + 0.15×83 + 0.15×65 + 0.15×80).

---

## 3. Hallazgos CRÍTICOS

### C1 — Los 3 artefactos de comunicación no son reproducibles desde el proyecto entregado
**Evidencia:** copié el proyecto completo (solo `data/candidate/`, `notebooks/`, `src/`,
sin `outputs/` preexistente) a un directorio limpio y ejecuté en orden
`pipeline/01→05` (los 5 completaron sin error) y luego `00_hallazgos_traza_completa.ipynb`.
Falló con:
```
FileNotFoundError: No such file or directory: '...\outputs\hero_chart.png'
```
en la celda de código 77 (`IPImage(str(cfg.ROOT / "outputs" / "hero_chart.png"))`). Ningún
notebook, script en `src/`, o archivo `.py` en el proyecto genera `hero_chart.png`,
`one_pager.pdf` o `slides.pdf` — confirmado con `grep` de `reportlab`, `SimpleDocTemplate`,
`canvas.Canvas` y `hero_chart` en todo el árbol del proyecto (único resultado real: la celda
markdown 76 de `00_...ipynb`, que solo *menciona* que "se generaron con reportlab", sin
código). El código real que sí los genera (`build_one_pager.py`, `build_slides.py`,
`build_hero_chart.py`, usando `reportlab`/`matplotlib`) existe únicamente en el directorio de
trabajo temporal de la sesión que construyó el proyecto — **fuera del entregable**, nunca
copiado a `src/` ni a `notebooks/`. `reportlab` sí está en `requirements.txt` (intención
correcta), pero el código que lo usa no se entregó.
**Impacto:** un evaluador que siga `README.md` (clonar + `pip install -r requirements.txt` +
ejecutar notebooks) no puede regenerar ninguno de los 3 entregables de comunicación —
justamente los que pesan 15% de la rúbrica y son la cara "para Producto y C-Level" del
proyecto.

### C2 — Fuga temporal nueva: Inventory Availability Model usa inventario del futuro
**Evidencia:** `src/features.py::build_inventory_availability` construye el pool de spots
candidatos con `spots_active = spots[spots["is_active"]]` — **sin filtrar por
`spots.created_at <= ref_date`** — pese a que el docstring de la función afirma
explícitamente "evaluados as-of `ref_dates`... nunca el futuro, mismo principio de Fase 1
§13". Verifiqué esto directamente con los datos: para una muestra de 200 leads aleatorios, en
promedio **38.2%** del pool de spots activos usados para el matching fue creado **después**
de la fecha de creación del lead (rango 0.04%–76.0% según qué tan temprano fue el lead). Solo
la *disponibilidad* del spot (`_is_available_asof`) respeta el corte temporal; el spot mismo
no. Esto significa que leads de los primeros meses (2025-01 a 2025-06) están siendo evaluados
contra un catálogo de inventario que en su mayoría no existía cuando se creó el lead.
**Archivo/línea:** `src/features.py`, función `build_inventory_availability` (línea ~243:
`spots_active = spots[spots["is_active"]].copy()`).

### C3 — Fuga temporal nueva: `budget_market_ratio_sale` usa una mediana de precios que incluye spots futuros
**Evidencia:** `src/features.py::build_lead_quality_gold` calcula
`sector_median_price_sqm_sale` como un agregado **estático sobre toda la tabla `spots`**, sin
ningún corte temporal, con el comentario explícito: *"Benchmark de venta (estático... no
depende del periodo de este lead, no es leakage temporal)"*. Verifiqué esta afirmación
directamente y es **falsa**: para el lead mediano (creado 2025-10-04), el **38.4%** de los
spots de venta usados en esa mediana fueron creados *después* de esa fecha; para los leads más
tempranos (enero 2025), hasta el **76.5%** de los spots que alimentan la mediana ni siquiera
existían todavía. Esta variable alimenta `budget_market_ratio_sale`, que sí está en
`LEAD_QUALITY_NUM_COLS` y entra al modelo.
**Archivo/línea:** `src/features.py`, función `build_lead_quality_gold`, líneas ~108-115
(`sale_bench = spots[...].groupby("sector_name")["price_sqm_mxn_sale"].median()`).
**Nota:** el impacto práctico en el AUC reportado es probablemente pequeño (el modelo ya
tiene AUC≈0.49-0.52 univariado en todas las features), pero es una fuga real, no defendida
con evidencia como se afirma en el propio comentario del código — exactamente el tipo de
"asunción sin verificar" que la auditoría pide re-probar en vez de aceptar.

### C4 — Violaciones de la regla transversal dentro del propio notebook narrativo
**Evidencia:** el plan (`CLAUDE.md`, `Plan_ejecucion.md`) exige que "ninguna decisión...se
documenta sin la prueba estadística que la respalde **inmediatamente antes**" dentro del
notebook narrativo. Inspeccioné la secuencia completa de 88 celdas de
`00_hallazgos_traza_completa.ipynb` con `nbformat` y encontré 3 celdas markdown que afirman
resultados numéricos **sin ninguna celda de código inmediatamente antes** dentro de ese mismo
notebook (dependen de números calculados en otro notebook o reporte, referenciados pero no
reproducidos aquí):
- **Celda 42** ("Confirmación cuantitativa de la leakage trap"): afirma "sube el AUC de 0.49 a
  0.57 en test, y de 0.50 a 0.61 en CV 5-fold" — la celda anterior (41) es markdown sobre un
  tema distinto (tendencia temporal); no hay código en 00 que recalcule esto.
- **Celda 43** ("Calibración, threshold y errores"): afirma Brier=0.2751 y la tabla de
  threshold/precision/recall — precedida por la celda 42 (markdown), sin código.
- **Celda 61** ("Estrategia de fallback por similitud"): describe ejemplos de fallback pero
  literalmente dice *"ver `pipeline/05_score_combination.ipynb` para la salida completa"* — no
  hay ni un solo ejemplo de fallback mostrado en el notebook narrativo.
**Impacto:** contradice tanto la regla no negociable de `CLAUDE.md` como el objetivo explícito
de Fase 0 del plan: *"Un evaluador debe poder leer solo ese notebook de arriba a abajo y
entender el 100% del razonamiento sin abrir los demás."* Un evaluador que solo lea
`00_...ipynb` (como indica `README.md`, "Basta con...") no vería jamás un ejemplo real de
recomendación de fallback, ni el cálculo directo de calibración/threshold.

### C5 — Autenticidad no verificable (y con señales de reconstrucción) de los prompts de IA de Fase 9
**Evidencia:** la celda de código 82 de `00_...ipynb` declara textualmente: *"registrado a
partir de la transcripción real de la sesión (no reconstruido de memoria después del hecho)"*
y enumera únicamente 10 turnos: 1 instrucción larga inicial, "Ok", y 8 repeticiones de
"avanza"/"Avanza a la siguiente fase"/"AVANZA". No hay ningún archivo de log, timestamp, o
artefacto externo en el proyecto que respalde esta afirmación — es una celda de texto escrita
al final de la narrativa, sin trazabilidad verificable. Es plausible que un solo prompt
"avanza" dispare muchas herramientas internas (así trabaja un agente), pero la tabla adjunta
en la celda 84 ("qué funcionó / qué no") contiene juicios que solo son posibles en
retrospectiva completa (p.ej. *"casi se reporta como feature válida"* sobre `month_idx`,
escrito como si fuera una reflexión posterior, no un log en tiempo real). Esto es exactamente
el tipo de narración post-hoc que el Fase 9 del plan prohíbe explícitamente: *"Prompts reales
usados, registrados conforme se usan, no reconstruidos después."* No afirmo que sea falso —
afirmo que es **no verificable con la evidencia entregada**, y el contenido interno es
consistente con haber sido redactado de una sola vez al cerrar el proyecto, no en vivo por
fase.

---

## 4. Hallazgos MENORES

- **M1 — Fuga temporal moderada, no documentada, en el join de `market_context`:** el
  `merge_asof(..., direction="backward")` en `build_lead_quality_gold` nunca matchea al futuro
  (verificado: 0% de filas con `month > lead_month`), pero **23.6%** de los 4,311 leads de la
  cohorte quedan emparejados con el agregado de **su propio mes de creación** (no un mes
  estrictamente anterior) — 68.0% sí matchea a un mes anterior, 8.4% sin match. Si
  `avg_price_sqm_mxn`/`recent_occupancy_rate`/`absorption_velocity_days` de un mes M se
  calculan con datos de todo el mes M (no solo hasta el día de corte), hay una fuga parcial de
  hindsight para ese 23.6%. Ni `data_quality_log.md` ni `stats_validation_log.md` prueban ni
  mencionan este caso — solo cubren la fuga de `availability_snapshot`↔`inquiries` (§13).
- **M2 — Sin corrección por comparaciones múltiples en ningún punto del proyecto:** se
  ejecutan decenas de pruebas simultáneas (16 `skewtest` en §A, 3 chi2 de segmento en §D, 3
  tests de sesgo en Fase 9, etc.) sin Bonferroni/FDR. El impacto práctico es bajo (casi todos
  los p-values significativos son órdenes de magnitud menores al umbral, sobrevivirían
  cualquier corrección razonable), pero nunca se reconoce el problema ni se justifica omitir
  la corrección.
- **M3 — Semillas de bootstrap inconsistentes:** `05_score_combination.ipynb` celda 15 usa
  `seed=42` para `diff_vs_naive` y `seed=1` para `diff_vs_quality` en la misma celda, sin
  comentario que lo justifique. No invalida el resultado (el bootstrap es válido con cualquier
  semilla), pero rompe la política de "semilla única 42" que se sigue en el resto del proyecto
  (confirmado por grep: todos los `LogisticRegression`, `LGBMClassifier`, `StratifiedKFold`,
  y `bootstrap_ci`/`bootstrap_ci_paired_diff` usan `random_state=42`/`seed=42` salvo este caso
  y el `.sample(3, random_state=7)` cosmético de la celda 18, que es solo para elegir ejemplos
  ilustrativos y no afecta ningún resultado reportado).
- **M4 — Score poblacional usa predicciones in-sample para el 70% de los leads:** en
  `05_score_combination.ipynb` celda 3, `lead_quality_score` para los 5,000 leads (incluido el
  gráfico hero, el one-pager y el Criterio 2) se calcula aplicando el modelo final
  (`model_lead_quality.joblib`, entrenado en train) a **toda** la población, incluidos los
  leads de train sobre los que ya se ajustó — mientras que el AUC del Criterio 1 sí usa
  correctamente una versión `_heldout` evaluada solo en test. No se documenta esta distinción.
  Impacto práctico bajo (AUC≈0.49 del componente calidad hace la diferencia in/out-of-sample
  casi irrelevante para el resultado final, dominado por disponibilidad).
- **M5 — Jerga técnica sin traducir en `slides.pdf`** (ver detalle en §7).
- **M6 — El diseño de A/B en Fase 8** no dice explícitamente "asignación aleatoria" en la
  oración principal del diseño primario, solo la menciona como opción frente a un
  cuasi-experimento alternativo (ver detalle en §5).

---

## 5. Inferencia causal

Re-audité toda afirmación en `outputs/one_pager.pdf`, `outputs/slides.pdf` y las celdas
markdown de Fase 6/8 del notebook narrativo que sugieren impacto/mejora/beneficio.

| Afirmación literal | Fuente | Clasificación |
|---|---|---|
| *"El Lead Opportunity Score lo evita por diseño: si no hay inventario, el puntaje combinado cae a cero automáticamente"* | one-pager | **Correcto** — es una propiedad matemática/definicional de `score = calidad × disponibilidad` (si un factor es 0, el producto es 0), no una inferencia causal de un experimento. Correctamente calificado como "por diseño". |
| *"Growth deja de gastar esfuerzo de contacto en leads que hoy no se pueden atender, liberando capacidad para los leads que sí importan"* | one-pager, bajo el título "Impacto esperado" | **Correcto, hedged apropiadamente** — está bajo el encabezado "esperado", no se presenta como medido. |
| *"El score combinado lo evita por construcción: sin inventario, el puntaje cae a cero"* | slides, pág. 6 | **Correcto** — misma lógica definicional, calificada explícitamente "por construcción". |
| *"el valor del score combinado no está en el Criterio 1... sino en el Criterio 2... por construcción, `availability_score=0` fuerza `lead_opportunity_score=0`... el combinado la elimina por diseño"* | notebook 00, celda MD 60 | **Correcto y disciplinado** — es el pasaje más cuidadoso del proyecto en términos de lenguaje causal: distingue explícitamente "gana en factibilidad operativa (garantía matemática)" de "gana en ranking del proxy (no lo hace, con evidencia bootstrap)". Ningún verbo causal ("mejora", "logra") se usa sin calificarlo. |
| *"instrumentar señales de comportamiento temprano... es lo que mas probablemente mueva el AUC"* | slides pág. 8 / notebook celda MD 79 | **Correcto** — hedged con "más probablemente", presentado como hipótesis a validar, no como hecho. |
| *"El impacto real se mediría con un experimento A/B"* | notebook celda MD 79, Sección de producto | Ver evaluación completa abajo — el proyecto **sí distingue explícitamente** "qué predice" (todo lo de Fase 4) de "qué causaría más conversión si Spot2 interviniera" (esta sección), citando el experimento como la única vía válida para esa segunda pregunta. Es uno de los pocos entregables técnicos que evalué que separa esto con claridad. |

**Conclusión de la sección:** a diferencia de lo que suele encontrarse en este tipo de
pruebas, el proyecto es **disciplinado con el lenguaje causal** — no encontré ninguna
afirmación que use "mejora/logra/aumenta X" sin calificarla como "por diseño/construcción" o
"esperado". Esto es un punto a favor real, no un hallazgo negativo.

**Variables predictoras que podrían ser consecuencia, no causa (`has_converted_before`,
`prior_inquiries`, `prior_searches`):** verifiqué que **no** son leakage temporal
(`prior_inquiries` correlaciona solo 0.032 con el conteo real de inquiries propias del mismo
lead — no está contando actividad futura del mismo lead) y confirmé que el proyecto nunca las
presenta como "palancas" de intervención causal — se usan correctamente solo como candidatas a
feature predictiva, y de hecho el AUC univariado de las 4 (`lead_score_internal`=0.506,
`prior_inquiries`=0.510, `prior_searches`=0.503, `has_converted_before`=0.509) descarta que
aporten señal real, causal o correlacional. No hay violación aquí.

**Evaluación del diseño de A/B (Fase 8, "Sección de producto"):** el texto propone: *"Growth
prioriza un grupo de leads con el score y otro con el método manual actual, mismo periodo,
comparando tasa de conversión real... y tiempo de Growth por lead efectivamente cerrado — un
cuasi-experimento con asignación por franja horaria de llegada del lead es la alternativa si
no es viable aleatorizar directamente."* Evaluación:
- **A favor:** usa el mismo periodo para ambos grupos (evita el confusor temporal, dado que
  Fase 7 ya demostró una deriva real y grande de la tasa base — 36%→54% entre tercios,
  cualquier comparación antes/después sin control temporal habría sido inválida); mide el
  resultado de negocio real (conversión real, no el proxy `scheduled_visit`); propone un
  cuasi-experimento razonable (asignación por franja horaria) como alternativa si la
  aleatorización directa no es viable.
- **Falta:** la oración que describe el diseño primario ("Growth prioriza un grupo... y
  otro...") **no dice explícitamente que la asignación de leads a cada grupo sea aleatoria** —
  la aleatorización solo se menciona indirectamente, como el caso "si es viable aleatorizar
  directamente" al presentar la alternativa. Sin ese texto, un lector podría interpretar que
  los grupos se separan por conveniencia (p.ej. por ejecutivo de Growth o por región), lo cual
  **no** permitiría lectura causal real — se necesita una frase explícita de asignación
  aleatoria en el diseño primario, no solo implícita por contraste con el fallback.

---

## 6. Rigor estadístico

- **Corrección por comparaciones múltiples:** ausente en todo el proyecto (ver M2). No
  invalida los hallazgos principales (magnitudes de efecto grandes y p-values muy por debajo
  de cualquier umbral corregido), pero es un vacío de rigor que debería mencionarse
  explícitamente en algún punto, y no se hace.
- **Adecuación del test al tipo de distribución:** correcta. Fase 1 (§A) prueba asimetría
  antes de decidir transformación log (`skewtest`, D'Agostino, 16/16 combinaciones
  significativas), y Fase 2 usa consistentemente tests no paramétricos (Mann-Whitney, KS,
  Spearman) para variables con cola larga (`area_sqm`, `price_sqm`) en vez de t-test/Pearson.
  El único punto sin verificación explícita de supuestos es el ANOVA de Fase 9 (`lead_quality_score`
  por `user_type`, F=61.24, p=7.1e-39) — no se reporta un test de homogeneidad de varianzas
  (Levene) ni de normalidad de residuos antes de usar ANOVA, aunque dado el tamaño de muestra
  (n=5,000) y la magnitud del p-value, es improbable que esto cambie la conclusión.
- **Tamaño de muestra (n) junto a cada test:** presente en la gran mayoría de las entradas de
  `stats_validation_log.md` (via el campo `n` de `TestResult`) y en las tablas del notebook.
  Excepción menor: el resultado de la ANOVA de sesgos (celda MD 87) no desglosa n por grupo de
  `user_type` en el texto (aunque es recuperable: developer n≈243 según §C de Fase 2).
- **Fuga entre folds/splits (nivel lead):** verificado directamente — `gold_lead_quality.parquet`
  tiene exactamente una fila por `lead_id` (0 duplicados, confirmado en `data_quality_log.md`
  §1 y re-verificado por mí), así que ni el split temporal ni el `StratifiedKFold(n_splits=5,
  shuffle=True, random_state=42)` de la Fase 4 pueden repetir el mismo lead en dos folds/splits
  — no hay fuga de ese tipo.
- **Fuga a nivel `spot_id` train/test en Inventory Availability:** el Inventory Availability
  Model es una heurística de reglas, no un modelo supervisado entrenado con train/test split
  (decisión justificada con el chi2 p=0.174 de la Fase 5, Paso 0) — por lo tanto el concepto de
  "fuga entre folds" no aplica literalmente aquí. Sí encontré, en cambio, la fuga temporal más
  seria del proyecto en esta misma función (ver C2): el pool de spots no respeta
  `created_at <= ref_date`.
- **Semillas en modelos estocásticos:** consistentes en `random_state=42`/`seed=42` en
  `LogisticRegression`, `LGBMClassifier`, `StratifiedKFold`, y la mayoría de los bootstrap,
  salvo la inconsistencia puntual de M3. **No se corrió ningún modelo con múltiples semillas
  para medir la varianza propia del proceso de entrenamiento** (más allá del bootstrap de la
  métrica sobre un modelo ya fijo) — con `n_train=3,025` y un modelo que ya tiene AUC≈0.49-0.60
  en train, sería razonable reportar al menos 3-5 semillas distintas del LogisticRegression
  para descartar que el gap train/val (0.13) sea en parte varianza de inicialización, no solo
  overfitting genuino. Esto no se hizo ni se menciona como limitación.
- **Checklist del plan vs. lo realmente ejecutado (`Plan_ejecucion.md`):** de los ítems
  marcados `[ ]` en el plan, encontré 2 que quedaron como afirmación de texto sin prueba real
  verificable dentro del notebook narrativo mismo: "Estrategia de fallback por similitud"
  (Fase 6, ítem 3 — ver C4) y "Reportar performance con y sin variables de leakage sospechosas"
  (Fase 4, último ítem — el número sí se reporta pero sin código de respaldo en notebook 00,
  ver C4). El resto de los ítems del checklist sí tiene evidencia numérica verificable, ya sea
  en el notebook narrativo o en los notebooks de `pipeline/` (que también verifiqué que
  ejecutan sin error, ver §8).

---

## 7. Presentación — puntos de mejora

**Jerga sin traducir (extraída literalmente del PDF con `pymupdf`):**
- `slides.pdf`, página 4: *"AUC ~0.49, practicamente azar"*, *"split temporal, validacion
  cruzada"* — sin definir qué es AUC para una audiencia de Producto/C-Level.
- `slides.pdf`, página 5: *"la disponibilidad real de un spot no predice el compromiso del
  broker (p=0.17)"* — expone un p-value crudo sin traducir "no predice de forma confiable"
  en lenguaje de negocio (aunque la frase que lo acompaña sí ayuda).
- `slides.pdf`, página 7: *"PSI>0.10 revisar, PSI>0.25 reentrenar fuera de cadencia"* — "PSI"
  nunca se define en ningún lugar de las slides.
- Por contraste, `one_pager.pdf` **no tiene ningún término de estos** — está bien escrito para
  la audiencia objetivo, es el mejor artefacto de comunicación del proyecto.
- Nota: `assessment.md` exige "sin jerga técnica" explícitamente solo para el one-pager, no
  para las slides — así que esto es una oportunidad de mejora más que un incumplimiento
  literal de la regla, pero sigue siendo relevante para el criterio "Comunicación de negocio"
  de la rúbrica, cuya audiencia declarada (15 minutos frente a Producto/C-Level) es la misma.

**Hero chart (`outputs/hero_chart.png`):** se entiende solo — título en lenguaje llano, ejes
claros, cifras grandes sobre cada barra. Única salvedad: la barra en 0% ("Top 30% por Lead
Opportunity Score") es una consecuencia matemática garantizada por la fórmula
(`disponibilidad=0 ⟹ score=0`), no un resultado empírico de que el modelo "predijo mejor" —
el texto que la acompaña en el notebook y el one-pager sí lo aclara ("por diseño"), pero quien
vea la imagen sola (sin ese texto) podría leerla como una mejora predictiva lograda, no como
una garantía de construcción.

**Páginas:** `one_pager.pdf` = 1 página (confirmado con `pymupdf`, cumple). `slides.pdf` = 8
páginas (confirmado, dentro del rango 5-8 exigido).

**Transiciones narrativas:** el notebook usa un patrón consistente y funcional
(pregunta → prueba → resultado → decisión → checkpoint de fase) que sí conecta la historia
de fase a fase, no son solo encabezados sueltos — cada "Checkpoint cerrado" resume el estado y
anuncia explícitamente la siguiente fase ("Avanzamos a Fase X"). Es uno de los puntos más
fuertes del proyecto en términos de legibilidad.

**Lista priorizada de mejoras de presentación:**
1. **[Alto]** Entregar el código real que genera `one_pager.pdf`, `slides.pdf` y
   `hero_chart.png` dentro del proyecto (`src/` o `notebooks/`) — hoy es el hallazgo más grave
   de toda la auditoría de presentación porque hace que 3 de los 4 entregables formales
   (notebook, one-pager, slides) no sean reproducibles como exige el enunciado
   ("Notebook... con tu análisis completo y reproducible").
2. **[Alto]** Traer al notebook narrativo (con código, no solo texto) los ejemplos de
   fallback y el cálculo de calibración/threshold que hoy solo existen en
   `pipeline/03_lead_quality_train.ipynb` y `pipeline/05_score_combination.ipynb` — necesario
   para cumplir la regla no negociable del proyecto y la promesa de "un evaluador no necesita
   abrir los demás notebooks".
3. **[Medio]** Traducir o glosar los términos técnicos de `slides.pdf` (AUC, p-value, PSI,
   split temporal) con una frase de apoyo en lenguaje de negocio, igual que ya se hace bien en
   el one-pager.
4. **[Medio]** Aclarar en el propio hero chart (pie de imagen o subtítulo) que la barra en 0%
   es una garantía "por diseño de la fórmula", no un resultado predictivo medido, para que la
   imagen sola no induzca a una lectura causal errónea.
5. **[Bajo]** Hacer explícita la aleatorización en la oración principal del diseño de A/B de
   Fase 8, en vez de solo mencionarla como alternativa al cuasi-experimento.

---

## 8. Entregables — verificación de existencia y completitud

| Entregable | Existe | Verificación de contenido |
|---|---|---|
| `notebooks/00_hallazgos_traza_completa.ipynb` | Sí | Ejecuté con `jupyter nbconvert --execute` en copia con `outputs/` preexistente: **corre sin errores** (88 celdas). En clon limpio sin `outputs/` preexistente: **falla** en la celda 77 (ver C1). Coincide en general con lo que Fase 9 dice haber registrado, salvo por la falta de código de respaldo en 3 celdas (ver C4). |
| `notebooks/pipeline/01_data_validation.ipynb` … `05_score_combination.ipynb` | Sí, 5/5 | Ejecuté los 5 en **orden, desde datos crudos únicamente** (sin que `00_` se haya corrido antes, sin `data/gold_*` ni `model_lead_quality.joblib` preexistentes) — **los 5 corrieron sin error** y regeneraron correctamente `gold_lead_quality.parquet`, `model_lead_quality.joblib`, `gold_inventory_availability.parquet`, `gold_lead_opportunity_score.parquet`. Confirma que ninguno depende de un efecto secundario de `00_`. |
| `outputs/one_pager.pdf` | Sí (94,942 bytes) | 1 página real (confirmado). Contenido completo, sin código, sin jerga. **No reproducible desde el proyecto** (ver C1). |
| `outputs/slides.pdf` | Sí (103,177 bytes) | 8 páginas reales (confirmado, dentro de 5-8). Contenido completo con hallazgos clave. **No reproducible desde el proyecto** (ver C1). Contiene jerga técnica sin traducir (ver §7). |
| `outputs/hero_chart.png` | Sí | Imagen clara y autocontenida. **No reproducible desde el proyecto** (ver C1). |
| Prompt de IA (Fase 9) | Presente como bloque de texto en el notebook (celda 82) | Autenticidad no verificable, con señales internas de reconstrucción post-hoc (ver C5). |

---

Pendiente de decisión del usuario: qué hallazgos corregir antes de tocar código.

---

## 9. Remediación aplicada (post-decisión del usuario)

El usuario decidió corregir los 5 hallazgos CRÍTICOS (C1–C5). Aplicado y re-validado a
continuación. Los 6 hallazgos MENORES (M1–M6) **no se tocaron** — quedan pendientes de una
decisión explícita futura.

**C1 — Reproducibilidad de `one_pager.pdf`, `slides.pdf`, `hero_chart.png`:** creado
`notebooks/pipeline/06_communication_deliverables.ipynb` con el código real (reportlab +
matplotlib) que genera los 3 artefactos dentro del proyecto. `README.md` actualizado con el
orden de ejecución completo (`01`→`06`→`00`).

**C2 — Leakage temporal en `build_inventory_availability`:** se agregó el filtro
`pool[pool["created_at"] <= ref_date]` en `_match_candidates` (`src/features.py`), aplicado
tanto en `build_inventory_availability` como en `recommend_fallback_spots`. **Impacto real
verificado, no asumido:** se confirmó que `availability_snapshot` nunca tiene un snapshot
fechado antes del `created_at` de su propio spot (0/30,000 filas), por lo que
`_is_available_asof` ya excluía implícitamente los spots futuros — tras la corrección,
`n_tight_matches`/`n_broad_matches`/`availability_score` no cambiaron de forma perceptible
(32.98% vs. 33.0% de inventario insuficiente). El bug era real y la corrección es necesaria
por integridad del código (ver detalle en `reports/stats_validation_log.md` §N), pero no
invalida ningún número ya reportado de Fase 5/6.

**C3 — Leakage temporal en `sector_median_price_sqm_sale`:** reemplazada la mediana estática
global por una mediana acumulada (`expanding().median()`) por sector, unida a cada lead vía
`merge_asof(direction="backward")` sobre su `created_at` real — mismo patrón as-of que
`market_context`. Valores resultantes dentro de ±2% de la versión con leakage; AUC univariado
de `budget_market_ratio_sale` pasó de 0.5093 a 0.5075 (ruido, sin cambio de conclusión).

**C4 — Regla transversal rota dentro del notebook narrativo:** se insertaron 4 celdas de
código nuevas en `00_hallazgos_traza_completa.ipynb`, inmediatamente antes de las 3 celdas
markdown señaladas (ahora 92 celdas, antes 88):
- Recalculo en vivo de la comparación con/sin `asked_visit_any` (split temporal + CV 5-fold) antes de "Confirmación cuantitativa de la leakage trap".
- Recalculo en vivo de calibración (reliability diagram, Brier) y tabla de threshold antes de "Calibración, threshold y errores".
- Análisis de errores por segmento (antes solo en `pipeline/03`).
- Ejecución en vivo de `feat.recommend_fallback_spots` sobre 3 leads reales antes de "Estrategia de fallback por similitud" (ya no remite a `pipeline/05` sin mostrar nada).

**C5 — Autenticidad del bloque de prompts de IA (Fase 9):** reescrito el bloque
`PROMPT_DE_IA` — ya no afirma falsamente ser un log en tiempo real; ahora declara
explícitamente que es un registro retrospectivo (compilado al cerrar Fase 9, revisando la
transcripción real, no inventado) y añade los prompts de la ronda de auditoría/remediación
(11–13) que faltaban. Se agregó una fila a la tabla "qué funcionó/qué no" documentando el
propio proceso de auditoría independiente como parte del uso de IA del proyecto.

### Re-validación (repetición del protocolo de la sección 1 de este mismo documento)

- Se eliminaron **todos** los artefactos derivados (`data/gold_*.parquet`,
  `data/model_lead_quality.joblib`, `outputs/*`) para simular un clon limpio.
- Se re-ejecutaron en orden `pipeline/01`→`06`, luego `00_hallazgos_traza_completa.ipynb`,
  todos vía `jupyter nbconvert --execute` (kernel fresco por notebook).
- **Resultado: 7/7 notebooks corrieron sin error** (0 celdas con `output_type == "error"` en
  ninguno). `00_` terminó con 92 celdas, 0 errores.
- `outputs/one_pager.pdf`: 1 página (confirmado con `pymupdf`). `outputs/slides.pdf`: 8
  páginas (confirmado). Ambos regenerados por `06_communication_deliverables.ipynb`, ya
  dentro del repo.
- `data/gold_lead_quality.parquet`, `gold_inventory_availability.parquet`,
  `gold_lead_opportunity_score.parquet`, `model_lead_quality.joblib` — todos regenerados
  correctamente desde cero.

**Conclusión de la remediación:** los 5 hallazgos críticos están corregidos y re-verificados
con el mismo nivel de evidencia que exige el resto del proyecto (no se asumió que la
corrección funcionara — se re-ejecutó todo desde cero y se re-midió el impacto numérico real
de cada fix). Quedan abiertos los 6 hallazgos menores (M1–M6) — ninguno fue solicitado para
corrección en esta ronda.
