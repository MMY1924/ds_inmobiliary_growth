# Spot2 — Lead Opportunity Score

Prueba técnica de Data Scientist. Ver `README-candidate.md` (enunciado original) y
`Plan_ejecucion.md` (plan de ejecución con fases y gates de validación estadística —
"ninguna decisión sin prueba estadística previa", regla transversal a todo el proyecto).

**Para leer el proyecto:** basta con `notebooks/00_hallazgos_traza_completa.ipynb` (o su
copia navegable en `outputs/00_hallazgos_traza_completa.html`, sin necesidad de Jupyter).
Contiene toda la traza decisión → evidencia → resultado → siguiente decisión. El resto de
este documento es la referencia técnica para quien quiera ejecutar o auditar el código.

---

## 1. Estructura del proyecto

```
data/
├── candidate/{csv,parquet}/        Raw — datos originales del assessment, nunca se modifican.
├── gold_*.parquet, *.joblib        Gold — features y modelo entrenado, generados por pipeline/01-05.

src/                                 El MOTOR reutilizable. Cada función se escribe una vez y
├── config.py                        se llama tanto desde pipeline/ como desde el notebook
├── features.py                      narrativo — nunca se copia código entre notebooks.
├── eval.py                          Ver §2 abajo para la trazabilidad función → dónde se usa.
├── stats_checks.py
├── traceability.py
└── viz.py

notebooks/
├── 00_hallazgos_traza_completa.ipynb   El NOTEBOOK NARRATIVO — único entregable de lectura.
│                                        Importa resultados ya limpios desde src/ y desde los
│                                        parquet Gold que produce pipeline/ (vía funciones, no
│                                        copiando código) y narra: qué se hizo, con qué evidencia
│                                        se decidió, qué se obtuvo, qué se decidió a partir de eso.
└── pipeline/                           El MOTOR SUCIO — notebooks modulares, uno por fase de
    ├── 01_data_validation.ipynb        Raw → Silver → Gold. Aquí es normal la exploración,
    ├── 02_feature_engineering.ipynb    la iteración de hiperparámetros, los intentos fallidos.
    ├── 03_lead_quality_train.ipynb     No se espera que un evaluador los lea línea por línea —
    ├── 04_inventory_availability.ipynb se espera que CORRAN, produciendo los artefactos que el
    ├── 05_score_combination.ipynb      notebook narrativo consume.
    └── 06_communication_deliverables.ipynb   Genera outputs/ (ver §4).

reports/                              La EVIDENCIA — cada decisión no trivial documentada como
├── data_quality_log.md               problema → evidencia → decisión → impacto, con número,
├── stats_validation_log.md           no con juicio cualitativo suelto. Ver §3 para la
├── experiments_log.md                trazabilidad test estadístico → decisión concreta.
├── traceability_design.md
├── validation_audit.md               Auditoría independiente #1 (hallazgos C1-C5, remediados).
├── final_audit.md                    Auditoría independiente #2, adversarial, pre-entrega.
└── _archivo/                         Insumos históricos ya consolidados en otro lugar (ver
    └── bitacora.md                   la nota al inicio de cada archivo archivado explicando
                                       qué se fusionó y dónde antes de archivar).

assets/
├── slides.html, one_pager.html       Fuente HTML/CSS de los entregables ejecutivos.
├── design-tokens.css                 Paleta y tipografía compartida entre ambos.
└── images/                           Todas las imágenes activamente referenciadas (mapa,
                                       calibración, gráficos, logo, watermark) — consolidadas
                                       aquí, nunca sueltas en otras carpetas.

outputs/                              Los ENTREGABLES FINALES, nada más:
├── 00_hallazgos_traza_completa.html  Notebook narrativo, navegable sin Jupyter.
├── one_pager.pdf                     1 página, ejecutivo, sin jerga.
└── slides.pdf                        8 diapositivas, 16:9.
```

**Por qué esta separación (Raw/Silver/Gold conceptual):** `data/candidate/` es Raw (intocado).
`pipeline/01-02` construyen Silver (datos validados, features en `t=0` sin fuga). `pipeline/03-05`
construyen Gold (modelo de Lead Quality, heurística de Inventory Availability, score combinado).
`pipeline/06` toma ese Gold y genera los entregables de comunicación. El notebook narrativo se
sienta encima de las tres capas y las cuenta como historia — no repite el cómputo, lo importa.

---

## 2. Trazabilidad: función de `src/` → dónde se usa realmente

Verificado por grep contra el código real, no supuesto. Algunas funciones se llaman
**directamente** en el notebook narrativo (celda citada); otras se usan en `pipeline/` para
construir el Gold que el narrativo luego carga y narra (el narrativo no las re-invoca porque
ya tiene el resultado); otras se llaman **indirectamente**, compuestas dentro de otra función
de `src/traceability.py`.

| Función | Módulo | Uso directo en notebook narrativo | Uso en `pipeline/` |
|---|---|---|---|
| `load_table` | `config.py` | celdas 4, 66 | 01-06 (todas) |
| `build_lead_quality_target` | `features.py` | celdas 25, 70 | 02 |
| `build_lead_quality_gold` | `features.py` | celda 75 | 02, 03 |
| `build_inventory_availability` | `features.py` | *(carga el Gold ya construido)* | 04, celda 7 |
| `recommend_fallback_spots` | `features.py` | celda 66 (ejemplos en vivo) | 05 |
| `evaluate_binary` | `eval.py` | celda 44 | 03 |
| `threshold_table` | `eval.py` | celda 44 | 03 |
| `proportion_ci` | `stats_checks.py` | celdas 6, 25 | — |
| `two_proportion_ztest` | `stats_checks.py` | indirecta, vía `class_drift_by_tertile` (celda 75) | — |
| `ks_two_sample` | `stats_checks.py` | celda 61 | — |
| `skew_test` | `stats_checks.py` | *(decisión ya tomada, log1p aplicado)* | 01, celda 25 |
| `bootstrap_ci_paired_diff` | `stats_checks.py` | *(resultado citado desde `experiments_log.md`)* | 03, 05 |
| `population_stability_index` | `stats_checks.py` | indirecta, vía `feature_drift_report` (celda 78) | — |
| `overfitting_report` | `traceability.py` | celda 72 | — |
| `class_drift_by_tertile` | `traceability.py` | celda 75 | — |
| `feature_drift_report` | `traceability.py` | celda 78 | — |
| `setup_style` / `clean_axes` / `hairline_grid` / `pct_formatter` | `viz.py` | celdas 1, 7, 12, 40, 44, 54, 61 | 01-06 (todas) |

Los tests de independencia chi-cuadrado (χ²) usan `scipy.stats.chi2_contingency` **directamente**
en el notebook, no un wrapper de `src/` — el wrapper original (`chi2_independence`) se escribió en
Fase 0 pero nunca se llamó en la práctica; se eliminó como código huérfano (ver historial de commits,
`fix(src): elimina funciones no referenciadas...`). Lo mismo aplica a `mannwhitneyu` (scipy directo,
el wrapper `mann_whitney` de `src/` también se eliminó por no uso).

---

## 3. `stats_checks.py`: qué decisión concreta sustenta cada test

| Test | Pregunta que responde | Decisión que sustenta | Fuente |
|---|---|---|---|
| `proportion_ci` (Wilson) | ¿Cuál es el intervalo de confianza real de una proporción, no solo el punto? | Reportar distribución de leads por segmento con IC, no solo %; balance de clases del proxy (45.02%, IC95 [43.54%, 46.51%]) | `stats_validation_log.md` §C, §G |
| `two_proportion_ztest` | ¿Dos proporciones difieren más de lo esperable por azar? | Confirma drift real de la tasa base entre tercios del periodo (35.9%→53.9%, z=-9.71) — mecanismo de detección de concept drift de Fase 7 | `traceability_design.md` §A.2 |
| `chi2_contingency` (scipy directo) | ¿Dos variables categóricas son independientes? | Descarta que sector/modalidad/tipo de usuario expliquen el compromiso (§D); confirma disparidad geográfica real y no un artefacto (χ²=47.40, p=1.8e-6) | `stats_validation_log.md` §D; notebook celdas 93-94 |
| `ks_two_sample` (KS) | ¿Dos distribuciones numéricas difieren en forma? | Compara la distribución del Lead Opportunity Score contra el score interno naive — sustenta la Fase 6 (§M) | `stats_validation_log.md` §M |
| `skew_test` (D'Agostino) | ¿La asimetría de una variable es significativa antes de decidir transformarla? | Justifica `log1p(x)` en área/precio antes de tratar outliers, en vez de una decisión visual | `data_quality_log.md` #9; `stats_validation_log.md` §A |
| `bootstrap_ci_paired_diff` | ¿La diferencia de una métrica entre dos modelos/estrategias es significativa? | Decide LogReg sobre LightGBM (diff de AUC en test, IC95 incluye 0); decide que el score combinado no mejora el ranking sobre el naive (Fase 6) | `experiments_log.md`; `final_audit.md` §2 (re-derivado independientemente, misma conclusión) |
| `population_stability_index` (PSI) | ¿Cuánto cambió la distribución de una feature entre train y test? | Umbral de alerta de drift (>0.10 revisar, >0.25 reentrenar) — único feature con PSI moderado: `recent_occupancy_rate` (0.167) | `traceability_design.md` §A.3 |
| `overfitting_report` | ¿El gap train→val es alarmante? | Umbral fijado en gap>0.20; LogReg (0.13) no alarma, LightGBM (0.47) sí — parte central de por qué se descarta LightGBM | `traceability_design.md` §A.1 |

---

## 4. Cómo reproducir de punta a punta

### 4.1 Entorno local

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt      # Windows
# .venv/bin/pip install -r requirements.txt         # Linux/Mac
```

Todas las versiones en `requirements.txt` están **fijadas** (`==`), no en rangos — instalar
exactamente esas versiones es parte de la reproducibilidad (ver §5).

**Dependencia de sistema (no pip):** la generación de `one_pager.pdf` y `slides.pdf` usa un
navegador Chromium en modo headless (`--headless=new --print-to-pdf`) en vez de WeasyPrint —
WeasyPrint requiere el runtime de sistema GTK3, no instalable solo con pip, y no estaba
disponible en la máquina de desarrollo. `pipeline/06` busca automáticamente **Microsoft Edge**
(Windows) o **Chromium/Google Chrome** (Linux) en las rutas conocidas del sistema — no requiere
configuración manual en ninguno de los dos casos. Ver `Dockerfile` para la instalación de
Chromium en un contenedor Linux.

### 4.2 Orden de ejecución

Desde datos crudos (sin `data/gold_*.parquet` ni `outputs/*` preexistentes), correr en orden:

```
notebooks/pipeline/01_data_validation.ipynb
notebooks/pipeline/02_feature_engineering.ipynb
notebooks/pipeline/03_lead_quality_train.ipynb
notebooks/pipeline/04_inventory_availability.ipynb
notebooks/pipeline/05_score_combination.ipynb
notebooks/pipeline/06_communication_deliverables.ipynb   # genera outputs/ completo (§1)
notebooks/00_hallazgos_traza_completa.ipynb               # depende de los artefactos de arriba
```

Vía línea de comandos (reproduce sin abrir Jupyter, útil para CI o Docker) — cada notebook,
en el mismo orden de arriba:

```bash
jupyter nbconvert --to notebook --execute --inplace notebooks/pipeline/01_data_validation.ipynb
jupyter nbconvert --to notebook --execute --inplace notebooks/pipeline/02_feature_engineering.ipynb
jupyter nbconvert --to notebook --execute --inplace notebooks/pipeline/03_lead_quality_train.ipynb
jupyter nbconvert --to notebook --execute --inplace notebooks/pipeline/04_inventory_availability.ipynb
jupyter nbconvert --to notebook --execute --inplace notebooks/pipeline/05_score_combination.ipynb
jupyter nbconvert --to notebook --execute --inplace notebooks/pipeline/06_communication_deliverables.ipynb
jupyter nbconvert --to notebook --execute --inplace notebooks/00_hallazgos_traza_completa.ipynb
```

Los 5 notebooks de `pipeline/01-05` corren aislados desde datos crudos sin depender de `00_`;
`00_` corre sin error una vez existen los artefactos de `pipeline/` (verificado, `validation_audit.md`).

### 4.3 Regenerar solo los PDF (sin re-entrenar nada)

Si `data/gold_*.parquet` ya existe, basta con re-ejecutar `pipeline/06_communication_deliverables.ipynb`
— reconstruye `assets/one_pager.html` desde cero, renderiza ambos PDF vía Chromium headless sobre
`assets/one_pager.html` y `assets/slides.html`, y exporta el notebook narrativo a HTML — los 3
entregables de `outputs/` en una sola corrida.

---

## 5. Semilla y determinismo

`SEED = 42` (`src/config.py`), usada consistentemente en: split temporal train/val/test, LogReg y
LightGBM (`random_state`), Random Forest de validación, y todo bootstrap (`np.random.default_rng(cfg.SEED)`).

**Reproducibilidad exacta confirmada, no asumida** (`reports/final_audit.md` §2): se reconstruyó el
target y el Gold desde `data/candidate/parquet/` de forma independiente, se repitió el split
temporal y se re-entrenaron ambos modelos con la misma semilla — el gap train→val de LogReg
(0.1298 vs. 0.1295 reportado) coincide a 3 decimales; la diferencia de milésimas es atribuible a
versión de librería (`scikit-learn`, `lightgbm`), no a no-determinismo del código. Un barrido
adicional de 5 semillas distintas (1, 7, 42, 99, 123) confirma que el patrón "LightGBM sobreajusta
~3.6× más que LogReg" **no es un resultado de una sola corrida con suerte**: el gap de LogReg es
constante en 0.1298 en las 5 corridas (solver `lbfgs`, óptimo determinístico dado el pipeline).

Los cálculos de bootstrap (IC95 de diferencias de AUC/accuracy, drift de tasa base) se repitieron
de forma independiente con semillas nuevas (7, 99) en la auditoría final y dieron resultados
prácticamente idénticos a los originales — confirmado, no solo replicado una vez.

---

## 6. Auditorías

Dos auditorías independientes, cada una con contexto fresco (agente sin memoria de haber
construido la solución):

- **`reports/validation_audit.md`** — primera ronda. Encontró 5 hallazgos críticos (C1-C5):
  2 fugas temporales reales no detectadas originalmente, entregables no reproducibles desde el
  repo, violaciones puntuales de la regla "evidencia antes de decisión", e imprecisión en el
  registro de prompts de IA. Los 5 remediados y verificados.
- **`reports/final_audit.md`** — segunda ronda, más profunda, explícitamente adversarial
  ("encontrar huecos, no confirmar que todo está bien"). Re-derivó desde cero la elección de
  modelo (LogReg sobre LightGBM, con un tercer modelo probado explícitamente), calculó
  accuracy/F1 con su justificación de por qué no son la métrica principal, tradujo FP/FN a costo
  de negocio, y revisó lenguaje causal en los 3 entregables. Encontró un hallazgo crítico que ya
  se corrigió: `outputs/slides.pdf` no era reproducible por el pipeline documentado en su momento
  (ver historial de commits de la rama de depuración final).
