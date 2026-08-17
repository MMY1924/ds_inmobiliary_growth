# Auditoría Final — Spot2 Lead Opportunity Score

Auditor externo escéptico, segunda ronda (posterior a `reports/validation_audit.md`, cuyos
5 hallazgos críticos C1–C5 el proyecto dice haber remediado). Ninguna cifra de este documento
se copió de `reports/*.md`: todo lo de las secciones 1–3 se recalculó ejecutando código real
contra `data/candidate/parquet/` con `.venv/Scripts/python.exe`, y todo lo de las secciones 4–5
se verificó releyendo los artefactos primarios (notebooks, HTML, PDF, código fuente), no los
resúmenes. No se modificó ningún archivo del proyecto salvo la creación de este mismo documento.

---

## 1. Resumen ejecutivo

**No está listo para entrega tal cual.** El núcleo analítico es sólido y se sostiene bajo
re-derivación independiente (Sección 2 abajo): la elección de Logistic Regression sobre
LightGBM es correcta, reproducible con la semilla fijada, y no cambia al probar un tercer
modelo (Random Forest) ni otras regularizaciones. Pero encontré **un hallazgo crítico nuevo,
no detectado por la auditoría anterior**: `outputs/slides.pdf` — el PDF que de hecho está en
el repo y que analicé — **no es reproducible por el pipeline documentado**.
`notebooks/pipeline/06_communication_deliverables.ipynb`, el mismo notebook que
`reports/validation_audit.md` certifica como la corrección del hallazgo C1 ("reproducibilidad"),
genera `slides.pdf` con un script de `reportlab.canvas` completamente distinto (8 slides de solo
texto con viñetas) al deck real de 8 páginas con diagramas, mapa y dashboard que hoy vive en
`outputs/slides.pdf` y que coincide, página por página, con `assets/slides.html`. Ejecutar el
pipeline "de punta a punta" como indica `README.md` **sobrescribiría** el `slides.pdf` real con
uno distinto y más pobre — la afirmación de reproducibilidad del proyecto es falsa para este
artefacto específico, verificada por inspección de código y extracción de texto del PDF, no
asumida. Ver Sección 5/6 para el resto: cumplimiento alto en EDA, Lead Quality, Inventory y
score combinado; brechas menores en métricas no reportadas (justificadas, ver Sección 3) y en
consistencia de mensaje entre el one-pager y el deck.

---

## 2. Veredicto de la re-derivación del modelo (Sección 1 del encargo)

Reconstruí el target y la tabla Gold desde `data/candidate/parquet/` llamando directamente a
`src.features.build_lead_quality_target` y `build_lead_quality_gold` (no cargué el parquet ya
cacheado), repliqué el split temporal 70/15/15 de `03_lead_quality_train.ipynb` y entrené ambos
modelos con los mismos hiperparámetros y `random_state=42`.

**Reproducibilidad del gap train→val:** confirmada exactamente. Dos corridas independientes con
`seed=42` dieron resultados idénticos bit a bit (AUC train/val/test iguales a 4 decimales).
Gap LogReg = **0.1298** (reportado: 0.1295), gap LightGBM = **0.4749** (reportado: 0.4730) —
diferencias de milésimas, atribuibles a versión de librería, no a error. Barrido de 5 semillas
adicionales (1, 7, 42, 99, 123): el gap de LogReg es **constante en 0.1298** en las 5 corridas
(el solver `lbfgs` converge al mismo óptimo determinístico dado el pipeline), y el de LightGBM
varía entre 0.4651–0.4761 (media 0.4706 ± 0.0046) — **nunca se acerca al gap de LogReg**. El
patrón "LightGBM sobreajusta ~3.6x más" no es una corrida con suerte.

**Bootstrap del diff de AUC (LightGBM − LogReg) en test:** repetí el bootstrap con 5,000
remuestreos y dos semillas distintas (7 y 99, ninguna igual a la usada en el proyecto).
Resultado: point=−0.0003, CI95=**[−0.046, +0.045]** y **[−0.046, +0.044]** — prácticamente
idéntico al [−0.043, +0.045] reportado, e incluye 0 con margen amplio en ambas repeticiones
independientes. Confirmado, no solo replicado.

**Tercer modelo (Random Forest, probado explícitamente, no como limitación evitada):**
`RandomForestClassifier(n_estimators=300, max_depth=5, min_samples_leaf=20)` da AUC test=0.5173
(el más alto de los tres modelos, pero) con gap train→val=0.2446 (peor que LogReg) y bootstrap
CI de la diferencia vs. LogReg en test = **[−0.013, +0.065]** — también incluye 0. No cambia la
conclusión. Además probé LogReg con regularización más fuerte (C=0.1: AUC test=0.4951) y L1
(C=0.5: AUC test=0.4919) — ambas dentro del mismo rango de ruido (~0.49–0.52), sin mejora
material. **Limitación explícita de esta auditoría:** no se hizo búsqueda de hiperparámetros
exhaustiva (grid/Bayesian search) sobre LightGBM ni Random Forest, ni se probaron modelos de
otras familias (SVM, redes neuronales); dado que las 18 features numéricas tienen AUC
univariado ≤0.517 (verificado en `stats_validation_log.md` §I, no re-verificado por mí en esta
ronda pero consistente con lo que observé), es poco probable que cambie la conclusión, pero no
lo descarto con evidencia propia más allá de los 3 modelos + 2 variantes de regularización que sí probé.

**Identidad del conjunto de features:** confirmado por inspección directa del código de
`03_lead_quality_train.ipynb` (celda 6) — LogReg y LightGBM usan exactamente
`CAT_COLS + NUM_COLS` (27 columnas, mismas 27 en ambos casos, sin lista separada para
LightGBM salvo el recast a `category` dtype requerido por la librería, que no agrega ni quita
columnas). Confirmado también numéricamente en mi script (27 == 27, mismas columnas).

**Veredicto:** la elección de Logistic Regression sobre LightGBM **se sostiene íntegramente**
bajo re-derivación independiente. No es un artefacto de una corrida, de una semilla, ni de un
tercer modelo no probado.

---

## 3. Métricas — accuracy/F1, qué se agregó y por qué (Sección 2 del encargo)

Recalculé accuracy y F1 en el threshold operativo (top-30% de capacidad, threshold=0.4536 —
tomado de `experiments_log.md` y reproducido con mi propio modelo) y en el threshold que
maximiza F1.

| Escenario | Threshold | Accuracy | F1 | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| Threshold operativo (top-30% capacidad) | 0.4536 | **0.4875** | 0.4036 | 0.578 | 0.310 |
| Threshold que maximiza F1 | 0.2008 | 0.5641 | **0.7196** | 0.562 | **1.000** |
| Baseline naive (predice siempre la clase mayoritaria) | — | **0.5594** | 0.7174 | — | — |

Tasa base de test (positivos) = 55.9%.

**Hallazgo central, con prueba estadística propia:** en el threshold operativo real, el modelo
tiene accuracy **peor** que el baseline naive (0.4875 vs. 0.5594, Δ=−0.0719). Hice bootstrap de
esa diferencia (n_boot=3000, mismo criterio que el resto del proyecto): **CI95 = [−0.133, −0.006]
— excluye 0**. Es decir, al threshold que Growth usaría en la práctica, el modelo es
*significativamente peor* que no usar modelo, medido en accuracy. En el threshold que maximiza
F1, el modelo colapsa a predecir casi siempre positivo (recall=1.000) y su accuracy (0.5641)
apenas supera al naive (Δ=+0.0047, diferencia pequeña y del orden del ruido dado
que recall=1 es casi la definición del naive positivo).

**Justificación de no agregar accuracy/F1 como métrica principal (y de por qué esto es
evidencia a favor del proyecto, no una omisión a corregir):** esto confirma con números propios,
no solo con argumento cualitativo, que accuracy sería activamente engañosa aquí en cualquiera
de sus dos lecturas naturales:
1. Al threshold operativo (el que de verdad usaría Growth), accuracy castiga al modelo por
   *no* predecir la clase mayoritaria — pero el objetivo de negocio no es "acertar en cada
   lead", es priorizar el 30% superior; accuracy en un punto de corte fijo no mide eso, la tabla
   precision/recall por banda de capacidad sí.
2. Al threshold que "mejor se ve" en F1, el modelo simplemente colapsa hacia predecir la clase
   mayoritaria casi siempre — un resultado inútil operativamente (contactar al 100% de los leads
   no es priorización) que sin embargo produciría el título llamativo "F1=0.72, accuracy=56%,
   supera al baseline" si se reportara sin este contexto.

En ambos casos, AUC + calibración + precisión/recall por banda de capacidad (ya en el proyecto)
comunican correctamente lo que accuracy/F1 esconderían: que no hay poder de ranking real
(AUC≈0.49) independientemente de qué threshold se elija. **Recomendación:** si se agregan
accuracy/F1 al proyecto, deben ir acompañadas explícitamente del baseline naive y, idealmente,
de esta tabla con dos thresholds — nunca un número aislado, porque en un problema con tasa base
cercana al 50-56% cualquiera de los dos números por sí solo puede leerse como "el modelo
funciona" cuando el AUC ya demostró que no. Esta es una recomendación para que la decida el
usuario; no se modificó ningún archivo del proyecto.

---

## 4. Análisis de FP/FN con costo de negocio (Sección 3 del encargo)

Matriz de confusión en el threshold operativo (0.4536, top-30% de capacidad), test n=640:

| | Predicho negativo | Predicho positivo |
|---|---:|---:|
| **Real negativo** | TN = 201 | FP = 81 |
| **Real positivo** | FN = 247 | TP = 111 |

- **Falsos positivos (81, 12.7% del test set; 42.2% de los 192 contactados):** Growth gasta
  tiempo de contacto en un lead marcado prioritario que no agenda visita dentro de la ventana de
  90 días. Costo = tiempo de un ejecutivo de Growth por contacto, sin retorno.
- **Falsos negativos (247, 38.6% del test set; 69.0% de los 358 leads que sí convertían):**
  la mayoría de los leads que sí iban a agendar visita quedan fuera del top-30% priorizado —
  se contactan tarde o nunca. Costo = oportunidad de negocio perdida, y es la celda más grande
  de las cuatro en términos absolutos.

**¿El patrón de error es "sin señal" (aleatorio) o hay un subgrupo con señal parcial?**
Calculé el AUC dentro de cada segmento (`search_sector`, `search_modality`, `user_type`,
`company_size`) con bootstrap CI (n_boot=2000) para cada uno:

- Por sector: Industrial AUC=0.520 CI95=[0.426,0.617]; Land 0.461 [0.352,0.566]; Office 0.441
  [0.359,0.521]; Retail 0.513 [0.431,0.593]. **Los 4 intervalos incluyen 0.5.**
- Por tipo de usuario: broker 0.469 [0.395,0.545]; developer 0.583 [0.372,0.776] (n=34, muy
  amplio); investor 0.478 [0.379,0.575]; tenant_direct 0.512 [0.438,0.588]. **Los 4 incluyen 0.5.**

Ningún subgrupo tiene una señal que sobreviva su propio intervalo de confianza — consistente con
"sin señal explotable" a nivel global, tal como concluye Fase 4. Adicionalmente corrí un chi²
de independencia sobre `error_type` (FN/FP/correcto) × segmento: por sector, chi²=10.87, dof=6,
**p=0.093**; por tipo de usuario, chi²=11.00, dof=6, **p=0.088**. Ambos son marginalmente no
significativos al umbral convencional de 0.05 — **más cerca del límite de lo que el redondeo
del proyecto ("no hay brechas sistemáticas grandes") sugiere**. No alcanzan significancia, así
que no contradicen la conclusión del proyecto, pero yo los reportaría como "sin evidencia
suficiente para afirmar heterogeneidad" en vez de "sin brechas", dado que p=0.088-0.093 con n
de cientos por celda no es un "no" contundente — es zona gris que ameritaría más datos antes de
descartarlo por completo. Esto no cambia ninguna decisión de producto (el modelo sigue sin AUC
útil en ningún segmento), pero es una imprecisión de matiz en el reporte original.

---

## 5. Inferencia causal — hallazgos (Sección 4 del encargo)

**Lenguaje causal en `assets/slides.html` (leído completo, 8 slides) y en el notebook
narrativo:** no encontré ninguna afirmación que use "mejora/logra/impacta" sin calificarla como
"por diseño/construcción" o "esperado". El pasaje más disciplinado es la celda markdown de Fase
6 del notebook (`"el valor... no está en el Criterio 1... sino en el Criterio 2... por
construcción"`) y su espejo casi textual en la slide 6 (`panel-solid` vs. `panel-unproven`,
etiquetados explícitamente "determinístico · verificado" vs. "no probado · hipótesis sin
validar"). Confirma el hallazgo de la auditoría anterior — lo re-verifiqué yo mismo leyendo el
HTML completo, no lo di por bueno.

**Consistencia de la distinción determinístico/hipótesis entre documentos — hallazgo nuevo:**
la distinción **sí** se mantiene en `assets/slides.html` (slide 6 dedicada enteramente a esto) y
en el notebook narrativo, pero **`assets/one_pager.html` no menciona en absoluto el componente
Lead Quality ni su AUC≈0.49.** Leí el one-pager completo (extraje el texto sin las imágenes
embebidas en base64): las secciones "El problema", "La solución", "Impacto" y "Oportunidad
cuantificada" hablan únicamente de Inventory Availability (33%→0%, 606 alternativas, disparidad
geográfica) — ninguna con lenguaje causal indebido, pero el documento nunca aclara que la mitad
del sistema (identificar qué leads priorizar) sigue siendo una hipótesis sin validar. No es una
violación de lenguaje causal (no se afirma nada falso), pero es una omisión que sesga la
impresión general para una audiencia de Producto/C-Level que solo lee el one-pager: podría
interpretar que "Lead Opportunity Score" funciona integralmente, cuando el propio deck (slide 6)
es explícito en que la mitad "Lead Quality" no está probada. Recomendación: agregar al menos una
línea equivalente a la de la slide 6 en el one-pager — decisión del usuario, no se modificó el
archivo.

**Diseño de A/B (Fase 8 / slide 8), releído en su versión final actual:** el texto vigente en
el notebook (celda 83) y en `assets/slides.html` (slide 8, ítem 4) sigue siendo: *"Growth
prioriza un grupo de leads con el score y otro con el método manual actual, mismo periodo,
comparando tasa de conversión real... y tiempo de Growth por lead efectivamente cerrado — un
cuasi-experimento con asignación por franja horaria de llegada del lead es la alternativa si no
es viable aleatorizar directamente."* Confirmo el hallazgo M6 de la auditoría anterior, sigue
sin corregirse: la oración que describe el diseño primario **no dice explícitamente que la
asignación a los dos grupos sea aleatoria** — la aleatorización solo aparece como condición del
cuasi-experimento alternativo. Sin esa palabra en la oración principal, un lector podría asumir
una partición por conveniencia (ejecutivo, región), lo cual no permitiría lectura causal.
Punto a favor real: si la asignación fuera aleatoria de verdad, el diseño es razonable (mismo
periodo para ambos grupos evita el confusor de deriva temporal que la propia Fase 7 cuantificó
en 18pp; mide conversión real, no el proxy). **Dato nuevo, no visto por la auditoría anterior:**
el código muerto de `pipeline/06` (ver Sección 6) contiene una versión del mismo texto que SÍ
dice explícitamente "asignación aleatoria de leads" y menciona un "grupo de control" — pero ese
texto vive en un script de reportlab que no es el que generó el `slides.pdf` real, así que no
cuenta como lo que efectivamente se entrega.

---

## 6. Tabla de cumplimiento de `assessment.md`

| Requisito (`assessment.md`) | Veredicto | Evidencia |
|---|---|---|
| EDA: distribución por sector/modalidad/tipo de usuario | **CUMPLE** | `stats_validation_log.md` §C con IC de Wilson; notebook narrativo celdas 5-9; verificado que no usa `outcomes.csv` (no existe en `data/`, confirmado por `find`; grep confirma que solo se *menciona* conceptualmente, nunca se carga). |
| EDA: tasas de conversión por segmento sin `outcomes.csv` | **CUMPLE** | §D, chi² de independencia sector/modalidad/user_type vs. proxy `scheduled_visit`, correctamente basado solo en `inquiries`. |
| EDA: estacionalidad y patrones temporales | **CUMPLE** | §E (chi² GOF mensual) + hallazgo nuevo en slides (patrón semanal, χ²=529.87) — con prueba estadística en ambos casos. |
| EDA: dinámica de mercado por corredor/municipio | **CUMPLE** | §F, correlación de Spearman precio/ocupación/absorción, con verificación cruzada de llaves. |
| EDA: calidad de datos (nulos, outliers, sesgos) | **CUMPLE** | `data_quality_log.md` 13 entradas, todas con evidencia numérica, ninguna eliminación de filas sin justificar. |
| EDA: hipótesis iniciales sobre predictores de conversión | **CUMPLE** | §I/§J univariado + tendencia temporal, con distinción hindsight/causal explícita. |
| Lead Quality: feature engineering justificado | **CUMPLE** | `src/features.py` + §H (exclusión de leakage funcional cuantificada). |
| Lead Quality: selección y entrenamiento | **CUMPLE** | LogReg vs. LightGBM, re-derivado independientemente en Sección 2 de este documento — se sostiene. |
| Lead Quality: métricas (log-loss, AUC-ROC, PR) | **CUMPLE** | `experiments_log.md`, reproducido por mí. Accuracy/F1 ausentes pero justificado en Sección 3 de este documento — no es una omisión, es una decisión defendible. |
| Lead Quality: validación temporal | **CUMPLE** | Split 70/15/15 por fecha, verificado sin fuga a nivel `lead_id` (0 duplicados entre splits). |
| Lead Quality: threshold analysis | **CUMPLE** | `ev.threshold_table` ligado a capacidad de Growth, reproducido idéntico. |
| Lead Quality: análisis de errores | **CUMPLE** | Por sector/user_type en `experiments_log.md` y notebook celda 45; ampliado con IC por segmento en Sección 4 de este documento. |
| Lead Quality: calibración | **CUMPLE** | Reliability diagram + Brier, con código en vivo en el notebook narrativo (celda 44, remediación C4 confirmada por inspección directa). |
| Inventory: definición de disponibilidad | **CUMPLE** | Heurística de dos niveles (tight/broad), justificada con chi² previo (p=0.174) antes de descartar modelo supervisado. |
| Inventory: enfoque (regla vs. modelo) | **CUMPLE** | Decisión de heurística sobre modelo, con evidencia explícita del porqué. |
| Inventory: restricciones reales (sector, precio, área, ubicación, modalidad) | **CUMPLE** | Todas presentes en `_match_candidates`. |
| Inventory: manejo de inventario insuficiente | **CUMPLE** | `inventory_insufficient` explícito (33.0%, verificado por mí sobre `gold_lead_opportunity_score.parquet` actual: 32.98%), nunca un cero silencioso. |
| Score combinado: fórmula justificada | **CUMPLE** | Producto simple del enunciado, justificado con dos criterios de evaluación distintos (§M). |
| Score combinado: distribución vs. referencia | **CUMPLE** | KS test contra `lead_score_internal`, con código y resultado en notebook. |
| Score combinado: estrategia de fallback | **CUMPLE** | `recommend_fallback_spots`, con ejemplos ejecutados en vivo en el notebook narrativo (celda 64, remediación C4 confirmada). |
| Score combinado: evaluación del sistema conjunto | **CUMPLE** | Criterio 1 (ranking, no significativo) y Criterio 2 (factibilidad, 33%→0%) reportados ambos, sin ocultar el resultado débil — verificado por mí sobre los datos actuales (606 fallback, 2255 sin ideal, top-30%=0.0% insuficiente, coincide exactamente). |
| Escalabilidad: pipeline/monitoreo/drift/reentrenamiento/latencia | **CUMPLE** | `traceability_design.md` distingue evidencia calculada (A) vs. diseño (B) explícitamente, tal como exige `Plan_ejecucion.md`. |
| Uso de IA: prompt documentado en el notebook | **CUMPLE, con matiz** | Presente (celda 86), ahora declara honestamente ser un registro retrospectivo (remediación C5 confirmada por lectura directa) en vez de afirmar falsamente ser un log en vivo — no verificable de forma independiente por mí (no hay logs externos), pero ya no hace una afirmación de autenticidad que no puede sostener. |
| Product vision: máximo 2 párrafos, 4 preguntas del brief | **CUMPLE** | La celda 83 del notebook es 2 párrafos y cubre las 4 preguntas de `assessment.md` (*"¿Qué harías con 3 meses más?"* → instrumentación de comportamiento temprano; *"¿Cómo integras esto con el producto?"* → score en cada creación de lead; *"¿Qué datos adicionales pedirías?"* → `outcomes` real + datos macro; *"¿Cómo medirías el impacto real?"* → A/B — con el defecto de aleatorización no explícita señalado en Sección 5. |
| Formato: notebook reproducible | **CUMPLE PARCIAL** | `00_...ipynb` corre sin error (92 celdas, 0 errores, confirmado) *dado que existen los artefactos previos* generados por `pipeline/01-06`. Pero `pipeline/06` **no reproduce el `slides.pdf` real** (ver Sección 1/6) — el pipeline completo "de punta a punta" tal como lo describe `README.md` no reproduce el estado actual del repo. |
| Formato: one-pager PDF | **CUMPLE** | 1 página confirmada (`pymupdf`, re-verificado por mí), sin código, sin jerga. Reproducible vía Edge headless (dependencia de Windows/Edge, no declarada como tal, pero funciona en esta máquina). |
| Formato: slides PDF, 5-8 páginas | **CUMPLE (contenido), NO CUMPLE (reproducibilidad)** | 8 páginas confirmadas, dentro de rango. Pero el PDF real no es reproducible por el código que dice generarlo — ver hallazgo crítico de Sección 1. |
| Formato: prompt de IA en bloque de texto | **CUMPLE** | Presente como string Python en celda de código, tal como pide el enunciado literalmente ("bloque de texto"). |

---

## 7. Preguntas de un evaluador senior que el material actual no responde del todo

1. **"Ejecuté `pipeline/01` a `06` en orden como dice el README y no obtuve el mismo
   `slides.pdf` que está en `outputs/`. ¿Qué pasó?"**
   *Respuesta hoy:* el `slides.pdf` real se generó a partir de `assets/slides.html` con un
   mecanismo (la skill de Claude Code `slides-pdf`, que no es parte del repo ni de
   `requirements.txt`) distinto al script de `reportlab.canvas` que de hecho vive en la celda 9
   de `pipeline/06`. **Solidez: débil.** Es un hallazgo real de esta auditoría, sin remediar; el
   proyecto no tiene hoy una respuesta mejor que "el pipeline documentado y el artefacto
   entregado divergieron durante la construcción".

2. **"¿Por qué no probaron una tercera familia de modelo antes de concluir que no hay señal?"**
   *Respuesta hoy:* si se hubiera preguntado antes de esta auditoría, la respuesta habría sido
   débil (no se había probado). **Ahora es sólida**: probé Random Forest de forma independiente
   (Sección 2) — AUC test=0.517, gap train-val=0.245, bootstrap CI vs. LogReg incluye 0 — no
   cambia la conclusión. Sigue siendo una limitación explícita que no se probaron SVM/redes
   neuronales, pero la familia de modelos basados en árboles (la más razonable dado el tipo de
   dato tabular) ya fue cubierta dos veces (LightGBM + Random Forest).

3. **"¿Qué pasa si el proxy `scheduled_visit` está mal definido? ¿Cómo lo sabrían sin
   `outcomes.csv`?"**
   *Respuesta hoy:* el proyecto documenta la limitación explícitamente (§G: "mide conversión
   dentro de 90 días, no conversión eventual, pierde ~19.5% de éxitos tardíos") y la sección de
   producto propone reemplazar el proxy por `outcomes` real en cuanto exista feedback loop.
   **Solidez: parcial.** Es honesto sobre la limitación pero no ofrece ninguna prueba de
   *validez* del proxy en sí (p. ej. ¿correlaciona `scheduled_visit` con algo más cercano a
   cierre real, aunque sea débilmente?) — no hay forma de probarlo sin `outcomes.csv`, así que
   la limitación es estructural del reto, no una omisión evitable, pero un evaluador podría
   pedir al menos una discusión de qué pasaría si el proxy estuviera sistemáticamente sesgado
   (p. ej. si brokers de ciertos sectores agendan visitas más generosamente sin que eso
   signifique más interés real).

4. **"El one-pager no menciona que Lead Quality no tiene señal. ¿No es eso ocultar información
   a Producto/C-Level?"**
   *Respuesta hoy:* no hay ninguna afirmación falsa en el one-pager — todo lo que dice sobre
   Inventory Availability es cierto y verificado. Pero omite por completo el estado de Lead
   Quality, mientras que el deck sí lo declara con una slide dedicada. **Solidez: parcial.** Es
   defendible como priorización editorial (1 página, se elige el resultado fuerte), pero un
   evaluador que compare ambos documentos notará la asimetría y podría leerla como selectividad
   poco transparente para la audiencia que menos probablemente lea el resto del material.

5. **"¿Cómo validarían que el fallback realmente mejora conversión y no solo cobertura?"**
   *Respuesta hoy:* el proyecto es honesto en que el Criterio 2 (33%→0% de contactos
   desperdiciados) es una garantía matemática de cobertura, no una prueba de que el fallback
   *convierte* — no hay dato de si un lead que recibe una alternativa de fallback realmente
   cierra con esa alternativa. La sección de trazabilidad (`traceability_design.md` B.3)
   propone vigilar "tasa de aceptación del fallback" una vez exista feedback loop.
   **Solidez: parcial.** La distinción cobertura-vs-conversión está bien hecha y documentada,
   pero es, de nuevo, una limitación estructural (no hay forma de medir conversión de fallback
   sin datos que el reto no entrega) más que una omisión.

6. **"¿El p=0.088-0.093 de la heterogeneidad de errores por sector/user_type es 'no hay
   diferencia' o 'no tengo suficiente potencia para verla'?"**
   *Respuesta hoy:* el proyecto original redondea esto a "sin brechas sistemáticas grandes" sin
   reportar el p-value exacto en el notebook narrativo (sí aparece, sin destacar, en
   `experiments_log.md`). **Solidez: débil.** Mi re-derivación (Sección 4) confirma que ambos
   p-values están en zona gris (0.08-0.09), ni claramente nulos ni claramente significativos —
   la afirmación categórica "no hay brechas" es una simplificación que un evaluador atento
   podría cuestionar directamente con el número en mano.

---

Esta auditoría no modificó ningún archivo del proyecto salvo la creación de este documento
(`reports/final_audit.md`). Queda en manos del usuario decidir qué de lo anterior —
en particular el hallazgo crítico de reproducibilidad de `slides.pdf` — corregir antes de
tocar cualquier otro archivo.
