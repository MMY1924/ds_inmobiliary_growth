# Bitácora Spot2 — Lead Opportunity Score

> **Archivada en Fase 3 de depuración final (Plan_ejecucion.md).** Su contenido ya vive
> consolidado en el notebook narrativo y en los PDF finales; la única pieza única que tenía
> — la tabla central de las 5 fugas de datos (L1–L5) — se fusionó en
> `reports/stats_validation_log.md` §O antes de archivar este documento. Se conserva aquí
> solo como registro histórico de la sesión, no como fuente de evidencia activa.

> Guardada en disco a partir del artifact "Bitácora Spot2" publicado durante la sesión
> (`https://claude.ai/code/artifact/aaf19a86-b77b-44d6-a152-5fc8b7a808de`), recuperado vía
> WebFetch verbatim y transcrito aquí sin resumir. Fuente prioritaria de contenido para
> cualquier entregable posterior (slides, one-pager, etc.) — ver también
> `reports/stats_validation_log.md`, `reports/experiments_log.md` y `reports/validation_audit.md`
> para el detalle numérico completo de cada hallazgo.

**Datos:** 5,000 leads · 3,000 spots · 22,576 inquiries · sintéticos
**Autor:** Álvaro Mejía
**Alcance:** Fases 0–9 + auditoría independiente + entregables

## Cifras clave

| Métrica | Valor |
|---|---|
| Fugas de datos encontradas y corregidas | **5** |
| AUC de Lead Quality (sin señal real) | **0.49–0.52** |
| Contactos hoy desperdiciados sin inventario | **33%** |
| Desperdicio con el score combinado (por diseño) | **0%** |
| Leads con alternativa real ofrecida | **606** |
| Score inicial de auditoría independiente | **78%** |

---

## Fase 1 — Datos: integridad alta, con dos fugas temporales reales

6 tablas relacionales, validadas fila por fila antes de construir nada encima.

- **¿Las llaves e integridad relacional son confiables?** Sí — **0 duplicados** en las 4 llaves primarias verificadas (leads, spots, inquiries, availability_snapshot) y **0 huérfanos** en la relación 1:1 spots↔spot_attributes.
- **¿Los nulos son un problema de calidad?** Mayormente no — son estructurales por modalidad (renta/venta), **0 excepciones** verificadas. Excepción real: **3.36%–3.60%** de `min_budget` en leads falta cuando debería estar poblado — se imputa, no se ignora.
- **¿Los precios y la geografía son consistentes?** `price_total ≈ area × price_sqm` con error de **~1e-10** (redondeo, no corrupción). De 18 corredores observados, **0 cruzan** más de un municipio — se puede agregar por corredor sin ambigüedad.
- **¿La disponibilidad de inventario (`is_available`/`days_until_available`) es coherente?** **100%** consistente en las 30,000 filas — 0 contradicciones.
- **¿El área y el precio por m² tienen outliers?** Asimetría real confirmada con test formal (**16/16 combinaciones** sector×variable, p<0.001) — se decide `log1p` antes de tratar outliers, sin eliminar ninguna fila.

## Fase 2 — EDA: el segmento del lead no explica el compromiso

Cada hallazgo de negocio, respaldado por una prueba estadística — no una impresión visual.

- **¿Cómo se distribuyen los 5,000 leads?** Sector: Retail 30.6% · Office 29.0% · Industrial 25.0% · Land 15.5%. Modalidad: rent 50.1% · sale 29.8% · both 20.1%. Usuario: tenant_direct 39.1% · broker 36.1% · investor 19.9% · developer 4.9%.
- **¿Algún sector, modalidad o tipo de usuario "convierte más"?** No, con evidencia — chi² de independencia no significativo en los 3 casos (sector p=0.42, modalidad p=0.77, tipo de usuario p=0.31). Contradice la heurística manual actual de Growth.
- **¿El crecimiento de inquiries (8x en 18 meses) es estacionalidad?** No — es tendencia de plataforma. Leads estables (chi² p=0.04); inquiries de 263 a 2,104/mes.
- **¿`market_context.recent_inquiry_volume` refleja las inquiries reales?** No — correlación **ρ=-0.015** contra el conteo recalculado, con llaves de corredor/sector verificadas exactas. Son fuentes independientes; no se usa una para validar la otra.

## Fase 3 — El proxy de conversión, y su límite honesto

Sin `outcomes.csv`, se construye y valida un proxy — con su ventana de censura cuantificada, no asumida.

- **¿Qué cuenta como "éxito"?** `broker_response == 'scheduled_visit'` dentro de **90 días** desde la creación del lead.
- **¿Por qué 90 días y no otra ventana?** Barrido de 30 a 180 días: 90d retiene **86.2%** de la cohorte y captura **80.5%** de los éxitos eventuales.
- **¿Qué tan balanceado es el target?** **45.02%** positivos (IC95 [43.54%, 46.51%], n=4,311) · **13.8%** de leads censurados — excluidos del entrenamiento, no descartados del sistema.

## Fase 4 — Lead Quality: el resultado honesto es "sin señal"

Confirmado con 3 métodos independientes — no es un error de implementación.

| Modelo | Split | AUC | LogLoss |
|---|---|---:|---:|
| Logistic Regression | train | 0.5976 | 0.6619 |
| Logistic Regression | val | 0.4681 | 0.7445 |
| Logistic Regression | test | 0.4915 | 0.7460 |
| LightGBM | train | 0.9423 | 0.5010 |
| LightGBM | val | 0.4693 | 0.7657 |
| LightGBM | test | 0.4932 | 0.7579 |

- **¿Por qué Logistic Regression y no LightGBM?** LightGBM sobreajusta (**gap train–val=0.47** vs. 0.13 de LogReg) y la diferencia de AUC en test no es significativa (IC bootstrap **[-0.043, +0.045]**, incluye 0).
- **¿Hay alguna variable individual con señal?** No — las 18 features numéricas tienen AUC univariado entre **0.500 y 0.517**; las 9 categóricas tienen chi² con p>0.07 en todas.
- **¿Calibración y threshold?** Brier score **0.2751**. La precisión se mantiene plana (~0.50–0.58) sin importar la capacidad de contacto usada.

## Fase 5 — Inventory Availability: heurística, no modelo

- **¿La disponibilidad del spot exacto predice `scheduled_visit`?** No — chi²=1.84, **p=0.174**. Por eso no se entrena un modelo; se construye una heurística de reglas.
- **¿Cuánto inventario realmente falta?** **45.1%** de los leads sin match exacto en su corredor · **12.1%** rescatados con una alternativa real (municipio, mismo sector) · **33.0%** sin ningún inventario, ni exacto ni alternativo.

## Fase 6 — Score combinado: gana en factibilidad, no en ranking

| Criterio de priorización (top-30%) | % sin inventario |
|---|---:|
| Población total (referencia) | 33.0% |
| Solo Lead Quality | 36.2% |
| Score interno actual (naive) | 32.9% |
| **Lead Opportunity Score (combinado)** | **0.0%** |

- **¿El combinado predice mejor el proxy?** No, y se dice explícitamente — AUC combinado 0.514 vs. naive 0.552 vs. solo-calidad 0.492, ninguna diferencia significativa (IC incluye 0).
- **Entonces, ¿de dónde viene el valor?** De la factibilidad operativa, garantizada por construcción: disponibilidad=0 ⟹ score=0. De 2,255 leads sin inmueble ideal, **606** reciben una alternativa real y concreta — más de 1 de cada 4.

## Fase 7 · 9 — Trazabilidad y sesgos: qué vigilar en producción

- **¿Hay deriva real en la tasa base del target?** Sí, grande — **35.9% → 53.9%** entre el primer y último tercio del periodo (z=-9.71, p≈0). Umbral de alarma de sobreajuste fijado en gap>0.20.
- **¿Hay sesgo por tipo de usuario o geografía?** Sin sesgo en disponibilidad por tipo de usuario (p=0.194). **Disparidad geográfica real**: de 26.2% (Querétaro) a 44.0% (Puebla) sin inventario — señal genuina de dónde rebalancear, no un error. Riesgo detectado: el modelo asigna scores distintos por tipo de usuario (ANOVA p=7.1e-39) sin que los datos lo justifiquen (chi² p=0.467) — pendiente de recalibrar antes de producción.

---

## Registro central — Fugas de datos (las 5 encontradas)

Cada fuga se lista con cuándo se encontró, qué tan grave era, y qué se hizo — el impacto numérico se **verificó**, nunca se asumió.

### L1 — `availability_snapshot` ↔ `inquiries` sin corte de fecha — *corregida, Fase 1*
Unir disponibilidad a inquiries sin control temporal trae **65.06%** de filas del futuro respecto a la consulta; **7.62%** de inquiries sin ningún snapshot pasado. La leakage trap de mayor severidad detectada en el dataset original.
**Corrección:** as-of join obligatorio (`snapshot_date ≤ inquiry_at`) en todo el proyecto desde entonces.

### L2 — `asked_visit` y campos propios de `inquiries` como feature — *corregida, Fase 3–4*
Fuertemente correlacionado con el target (chi²=224.63, p=8.9e-51) pero no disponible en el momento de scorear un lead nuevo (t=0, antes de cualquier inquiry) — leakage funcional, no solo temporal.
**Impacto verificado:** reintroducirlo infla el AUC de **0.49→0.57** (test) y **0.50→0.61** (CV) — confirma que la exclusión era necesaria.

### L3 — Pool de spots sin filtro `created_at ≤ ref_date` — *encontrada en auditoría, corregida*
El matching de Inventory Availability incluía spots creados después del lead — hasta **76%** del pool para leads tempranos. El propio docstring afirmaba lo contrario sin haberlo probado.
**Impacto real verificado: nulo.** `availability_snapshot` nunca predata la creación de su propio spot (0/30,000 filas) — la disponibilidad ya filtraba implícitamente el bug. Corregido de todos modos por integridad del código.

### L4 — `sector_median_price_sqm_sale` sin corte temporal — *encontrada en auditoría, corregida*
Mediana estática sobre toda la tabla `spots`, con comentario que afirmaba "no es leakage temporal" — falso, hasta **76.5%** de spots futuros para leads tempranos.
**Corrección:** reemplazada por mediana acumulada as-of (`merge_asof`). Impacto real: valores dentro de **±2%**, AUC univariado 0.5093→0.5075.

### L5 — Regla "evidencia antes de decisión" rota en 3 celdas — *encontrada en auditoría, corregida*
No es leakage de datos, sino de trazabilidad: 3 celdas del notebook narrativo afirmaban resultados (leakage trap, calibración, fallback) sin código de respaldo inmediato.
**Corrección:** 4 celdas de código nuevas insertadas, recalculando en vivo cada resultado citado.

> **Por qué esto importa más que un número de performance:** el hallazgo central de Fase 4 (AUC≈0.49, sin señal) solo es creíble porque se probó activamente que no era un error — reintroducir una fuga conocida (L2) recupera exactamente la magnitud de AUC "artificial" que uno esperaría, confirmando que el modelo honesto es el correcto, no uno mal implementado.

---

## Auditoría independiente

Un agente sin contexto previo auditó el proyecto completo: ejecutó cada notebook desde cero, re-probó el leakage, y calificó contra la rúbrica.

| Criterio | Peso | Score |
|---|---:|---:|
| Fundamentos técnicos | 20% | 80% |
| Lead Quality Model | 20% | 83% |
| Inventory / Fallback | 15% | 68% |
| Integración del score | 15% | 83% |
| Comunicación de negocio | 15% | 65% |
| Pensamiento senior | 15% | 80% |
| **Ponderado total (antes de remediar)** | — | **78%** |

- **¿Qué encontró, más allá de L3/L4/L5?** Que los 3 entregables de comunicación (PDFs, gráfico) no eran reproducibles desde el repo entregado. **Corregido**: `notebooks/pipeline/06_communication_deliverables.ipynb` los genera de punta a punta.
- **¿Qué se confirmó como fuerte, sin cuestionamiento?** Split temporal real, calibración con Brier score, bootstrap CI en cada comparación, y — citado explícitamente por el auditor — **lenguaje causal disciplinado**: ninguna afirmación del proyecto usa "mejora/logra" sin calificarla como "por diseño" o "esperado".

---

## Entregables

| Artefacto | Contenido | Estado |
|---|---|---|
| `00_hallazgos_traza_completa.ipynb` | Notebook narrativo único — decisión → evidencia → resultado, fase por fase | 92 celdas, 0 errores |
| `pipeline/01–06` | Validación, features, Lead Quality, Inventory, score, comunicación | 6/6 sin error |
| `outputs/one_pager.pdf` | Ejecutivo, 1 página, marca de agua, cero jerga | verificado |
| `outputs/slides.pdf` | 8 diapositivas, 15 min | verificado |
| `reports/*.md` | data_quality_log · stats_validation_log (14 secciones) · experiments_log · traceability_design · validation_audit | completo |

Reconstruido desde cero (sin `data/gold_*`, sin `outputs/*` preexistentes) como verificación final: los 7 notebooks corren en orden sin error, y el PDF resultante es idéntico al aprobado.

---
*Spot2 — Lead Opportunity Score · Prueba técnica de Data Scientist · Datos sintéticos, uso interno de evaluación.*
