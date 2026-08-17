# Spot2 — Lead Opportunity Score

Prueba técnica de Data Scientist. Ver `README-candidate.md` (enunciado original) y `Plan_ejecucion.md` (plan de ejecución con fases y gates de validación estadística).

## Estructura

```
data/candidate/{csv,parquet}/   Raw, no se modifica.
notebooks/00_hallazgos_traza_completa.ipynb   Notebook narrativo final — único entregable de lectura.
notebooks/pipeline/                            Notebooks modulares (motor, no narrativa).
src/                                           Funciones reutilizables (config, calidad, features, stats, eval, trazabilidad).
reports/                                       Logs de calidad de datos, validación estadística y experimentos.
outputs/                                       one_pager.pdf, slides.pdf.
```

## Entorno

```
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt
```

## Cómo reproducir de punta a punta

Desde datos crudos (sin `data/gold_*.parquet` ni `outputs/*` preexistentes), correr en orden:

```
notebooks/pipeline/01_data_validation.ipynb
notebooks/pipeline/02_feature_engineering.ipynb
notebooks/pipeline/03_lead_quality_train.ipynb
notebooks/pipeline/04_inventory_availability.ipynb
notebooks/pipeline/05_score_combination.ipynb
notebooks/pipeline/06_communication_deliverables.ipynb   # genera outputs/hero_chart.png, one_pager.pdf, slides.pdf
notebooks/00_hallazgos_traza_completa.ipynb               # depende de los artefactos generados arriba
```

Verificado (`reports/validation_audit.md`): los 5 notebooks de `pipeline/` corren aislados desde datos crudos sin depender de `00_`, y `00_` corre sin error una vez existen los artefactos de `pipeline/`.

## Cómo leer este proyecto

Basta con `notebooks/00_hallazgos_traza_completa.ipynb`: contiene toda la traza decisión → evidencia → resultado → siguiente decisión, incluyendo el cómputo en vivo de calibración/threshold, la confirmación de la leakage trap y los ejemplos de fallback (no solo referencias a otros notebooks). Los notebooks de `pipeline/` y el código en `src/` son soporte reproducible, no lectura obligatoria.

## Auditoría de validación

`reports/validation_audit.md` documenta una segunda evaluación independiente del proyecto (auditor externo, sin el contexto de haber construido la solución) y las correcciones aplicadas en respuesta — ver la sección "Remediación aplicada" al final de ese archivo.
