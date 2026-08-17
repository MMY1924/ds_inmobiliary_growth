---
name: slides-pdf
description: Usar cuando se necesite generar la presentación ejecutiva final en PDF (8 slides, 16:9) con el mismo diseño del one-pager, watermark a página completa, mapa geográfico de oportunidad y diagramas de arquitectura. Se activa con "genera las slides", "construye la presentación", "el deck ejecutivo".
---

# Slides PDF Generator — alineado 1:1 con el one-pager

## Header de marca — reemplaza el watermark a página completa
El watermark diagonal a página completa (heredado del one-pager) funciona
bien con solo texto, pero compite visualmente con imágenes reales (mapa,
diagramas, gráficos) — pierde jerarquía y ensucia el contraste. Para las
slides, reemplázalo por:

- Un header sólido de ancho completo (todo el ancho de la página, ~50-60px
  de alto) en la parte superior de cada slide, con el logo Spot2 a tamaño
  moderado, alineado a la izquierda o centrado, sobre fondo sólido (usa
  el color primario o un gris muy claro de `design-tokens.css`, NO
  translúcido).
- El resto de la slide queda completamente libre de watermark — así
  cualquier imagen (mapa, diagrama, gráfico) se ve a máximo contraste.
- Mismo header en las 8 slides, mismo alto, mismo tratamiento — es la
  nueva ancla de marca del deck, reemplazando la función que antes hacía
  el watermark de fondo.
- El one-pager conserva su watermark actual sin cambios (es mayormente
  texto, ahí sí funciona) — este ajuste aplica solo a slides-pdf.

## Estructura fija — 8 slides (reordenada)

1. **Portada** — título, header de marca, los 4 stats (badges "REAL" para
   impacto de negocio, badge distinto de "rigor" para el hallazgo de AUC
   sin señal).
2. **Arquitectura funcional completa del proyecto** — construir el diagrama
   COMPLETO a partir del documento de arquitectura que el usuario ya
   entregó en texto (tablas + llaves de unión, capas Raw→Silver→Gold,
   `src/` como motor reutilizable, `notebooks/pipeline/` como motor sucio,
   `notebooks/00_hallazgos_traza_completa.ipynb` como narrativo,
   `reports/*.md` como evidencia, `assets/`+`outputs/` como entregables).
   Ver "Guía de construcción del diagrama de arquitectura" abajo — es más
   denso que cualquier otro diagrama del deck y necesita su propia lógica
   de layout, no la plantilla genérica de flowchart.
3. **El problema + impacto cuantificado** — sin cambios de contenido, solo
   aplicar el header nuevo y eliminar cualquier espacio muerto.
4. **Mapa de oportunidad geográfica** — ver correcciones específicas abajo.
5. **Lead Quality Model — resultados y rigor técnico** — ver profundización
   obligatoria abajo.
6. **Diagnóstico de calidad de datos y EDA** — NUEVA slide. Ver contenido
   abajo.
7. **Visión de futuro + arquitectura hacia producción** — fusión de las
   antiguas slides 6 y 7. Ver contenido abajo.
8. **Monitoreo en producción (MLOps)** — sin cambios de contenido, solo
   header nuevo y ningún espacio muerto.

## Guía de construcción — Slide 2 (arquitectura funcional completa)
Esta slide es más compleja que una plantilla de flowchart genérica, así
que constrúyela en dos capas visuales, no una sola cadena de cajas:

1. **Columna vertebral central** (igual que el resto del deck): Raw (6
   tablas en grid) → Silver (validación + feature engineering) → Gold (2
   modelos) → Score combinado → Notebook narrativo → Entregables. Usa el
   mismo esquema de color por etapa que en el resto del deck (gris, teal,
   púrpura, verde, ámbar, azul).
2. **Anotaciones laterales, no una columna aparte**: junto a las etapas
   Silver/Gold/Notebook narrativo, agrega una etiqueta pequeña con leader
   line indicando "usa src/{data_quality,features,stats_checks}.py" y
   "respaldado en reports/*.md" — como notas, no como cajas nuevas en la
   cadena principal. Esto evita que la slide se sature con 15 cajas.
3. Las llaves de unión (`lead_id`, `spot_id`, `snapshot_date ≤ inquiry_at`)
   y la advertencia de fuga L1 (as-of join obligatorio) van como texto de
   apoyo DEBAJO del diagrama, no dentro de las cajas — es información
   demasiado densa para caber en un nodo sin romper el layout.
4. Si el diagrama se siente sobrecargado al construirlo, divide en dos:
   esta slide (flujo end-to-end) + una nota al pie referenciando que el
   detalle de llaves y capas vive en el notebook narrativo — no fuerces
   todo en una sola imagen.

## Correcciones — Slide 4 (mapa de oportunidad geográfica)
- Elimina la frase "no es un error del sistema" — ya no se necesita
  justificar explícitamente que no es un bug; el hallazgo se sostiene
  solo con la prueba estadística (χ²=47.40, p=1.8e-06). Mantén el mensaje
  de que la brecha es real y accionable, sin el framing defensivo.
- El recuadro de "zona centro" (Puebla, CDMX, Estado de México, Querétaro)
  está saturado por el espacio reducido. En vez de 4 etiquetas de texto
  apiladas dentro de una caja pequeña sobre el mapa, usa numeración (1-4)
  sobre el mapa y una leyenda numerada aparte, fuera del área del mapa —
  mantiene el impacto visual sin amontonar texto en un espacio chico.
- Cierra la slide con dos líneas de conclusión, claramente diferenciadas:
  una **técnica** (qué confirma la prueba estadística sobre la no
  uniformidad de la brecha) y una **ejecutiva** (qué decisión de negocio
  habilita: priorizar rebalanceo de inventario por estado).

## Profundización obligatoria — Slide 5 (Lead Quality Model)
Esta es la slide que necesita más rigor técnico del deck. No basta con
mostrar AUC=0.4915 — hay que responder explícitamente: ¿qué afirma (o no
afirma) esta cifra sobre si el sistema le da mejor contenido al lead?
Estructura obligatoria del contenido:
- **Lo que SÍ es estadísticamente sólido y por qué funciona**: el 0%→33%
  de contactos desperdiciados es una propiedad determinística del score
  combinado (viene de la regla de matching de Inventory Availability, no
  de una predicción probabilística) — verificado sobre los 5,000 leads,
  no es una estimación con incertidumbre.
- **Lo que NO está probado y por qué**: el componente de Lead Quality
  (AUC 0.4915, IC95 del gap bootstrap incluye 0) no demuestra que el
  sistema identifique mejor qué leads convierten — la mejora de negocio
  documentada no viene de "elegir mejor a quién contactar primero", viene
  de "no desperdiciar contactos en inventario inexistente". Estas son dos
  afirmaciones distintas y la slide debe dejarlo inequívoco.
- Cierra con una frase que separe ambas causas explícitamente: qué parte
  del impacto es determinística (matching de inventario) y qué parte
  sigue siendo una hipótesis sin validar (ranking predictivo de leads).

## Contenido — Slide 6 (diagnóstico de calidad de datos y EDA, nueva)
Construir a partir de `reports/data_quality_log.md` y
`reports/stats_validation_log.md`:
- Qué columnas llegaron con valores en 0 de forma sospechosa (distinguir
  cero estructural — ej. `days_until_available=0` cuando `is_available`
  es verdadero — de cero como posible error de captura).
- Qué imputaciones se hicieron, en qué columnas, y con qué método
  (mediana por segmento, forward-fill, exclusión) — cada una con su
  justificación de una línea.
- Qué outliers se clasificaron y cómo (referenciar la clasificación de
  Fase 1: error de captura / corrupto / válido infrecuente / atípico con
  valor predictivo).
- Formato visual: tabla compacta (columna, problema detectado, decisión
  tomada) — no párrafos largos. Máximo 6-8 filas, las más relevantes.

## Contenido — Slide 7 (visión de futuro + arquitectura hacia producción, fusión de 6+7)
- Mitad superior: el roadmap horizontal de 4 fases con frameworks
  concretos por fase (Local: Polars/DuckDB → Mayor volumen: Parquet
  particionado, feature store → Distribuido: Airflow/Prefect + API →
  Cloud/MLOps: MLflow, Docker/K8s, monitoreo con Grafana/Evidently),
  marcando la fase actual.
- Mitad inferior: las 4 respuestas del brief (3 meses más, integración a
  producto, datos adicionales, cómo medir impacto real) en 4 bloques
  compactos con ícono — ya no necesitan una slide completa aparte porque
  el roadmap arriba ya cubre buena parte del "hacia dónde vamos".
- Verificar que el total de contenido de ambas mitades quepa sin espacio
  muerto — si no cabe, priorizar el roadmap y comprimir las 4 respuestas
  a bullets de una línea cada una.

## Reglas de contenido
- Cada hallazgo debe rastrearse a una fuente real (bitácora, notebook,
  stats_validation_log.md, experiments_log.md) — nunca un número sin
  origen verificable.
- Máximo 30-40 palabras de texto corrido por slide; el resto es visual.
- Mismo pie de página en las 8 slides.
- Ningún término técnico sin su gráfico de apoyo en la misma slide.

## Elementos visuales — cómo se generan
- Diagramas de arquitectura (slides 2 y 7) y dashboard MLOps (slide 8):
  SVG/HTML propio con la paleta de `design-tokens.css`.
- Mapa geográfico (slide 4): SVG de México generado a partir de los datos
  reales, no una imagen genérica.
- Gráficos de modelo (slide 5): reutilizar figuras del notebook narrativo.
- Elemento visual externo que no se puede generar: DETENERSE y pedirlo.

## Verificación final
- [ ] Bitácora localizada y usada como fuente — o su ausencia reportada
      explícitamente antes de construir.
- [ ] Exactamente 8 páginas, 16:9.
- [ ] Watermark a página completa, igual tratamiento que el one-pager.
- [ ] Tipografía/colores idénticos a `design-tokens.css`.
- [ ] Slide 3 usa el dato/badge "REAL" ya validado, sin reformular.
- [ ] Slide 4 con doble codificación visual + prueba estadística citada.
- [ ] Slide 6 responde las 4 preguntas del brief de forma visual.
- [ ] Slide 8 se ve como dashboard.
- [ ] Ningún bullet excede 40 palabras.