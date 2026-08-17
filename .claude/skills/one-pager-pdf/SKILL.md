---
name: one-pager-pdf
description: Usar cuando se necesite generar un one-pager ejecutivo en PDF (1 página, audiencia Producto/C-Level, sin jerga técnica), incluyendo casos con marca de agua de fondo. Se activa con frases como "construye el one-pager", "genera el PDF ejecutivo", "documento de una página".
---

# One-Pager PDF Generator

## Enfoque técnico
Usa **WeasyPrint** (HTML + CSS → PDF) en vez de reportlab o fpdf2: permite
maquetar con CSS estándar (más rápido de iterar) y maneja watermarks vía
`background-image` con opacidad sin librerías adicionales.

Instalación (si no está disponible):

pip install weasyprint

## Estructura del documento (fija, no negociable)

1. Encabezado: nombre de la iniciativa + dueño (una línea).
2. El problema de negocio (1 frase, cuantificada).
3. La solución (2-3 frases, cero jerga técnica).
4. Impacto y KPIs (bullets cortos, marcar real vs. simulado).
5. Una sola visualización (gráfico o tabla comparativa).
6. Riesgos y mitigaciones (3-4 bullets máximo).
7. Recomendación/cierre (1 frase, en negrita).

## Reglas de layout
- Tamaño: Carta o A4, una sola página — verificar con
  `weasyprint output.pdf --page-count` o inspeccionando el PDF resultante
  que tenga exactamente 1 página. Si no cabe, recorta contenido, no reduzcas
  el tamaño de fuente por debajo de 9pt.
- Tipografía: sans-serif (system-ui, Arial o similar), jerarquía clara con
  máximo 2 tamaños de encabezado.
- Espaciado generoso — un one-pager saturado se lee como spam, no como
  ejecutivo.

## Marca de agua (watermark)
Insertar la imagen como capa de fondo, NO como elemento en el flujo del
documento:

```css
body {
  position: relative;
}
body::before {
  content: "";
  position: fixed;
  top: 0; left: 0; right: 0; bottom: 0;
  background-image: url("ruta/a/la/imagen.png");
  background-repeat: no-repeat;
  background-position: center;
  background-size: 60%;
  opacity: 0.08;   /* clave: entre 0.05 y 0.12, nunca más */
  z-index: -1;
}
.content {
  position: relative;
  z-index: 1;
}
```

Reglas de la marca de agua:
- Opacidad máxima 0.12 — si al imprimir en escala de grises se confunde con
  el texto, bajarla más.
- Nunca centrada exactamente detrás del bloque de texto principal ni de la
  visualización clave — desplazarla o hacerla más pequeña si interfiere.
- Verificar legibilidad exportando a PDF y revisando visualmente antes de
  entregar — no asumir que la opacidad baja es suficiente sin inspeccionar.

## Verificación final antes de entregar
- [ ] 1 página exacta.
- [ ] Cero términos técnicos sin traducir (buscar: AUC, f1, log-loss,
      overfitting, calibración, p-valor, feature — ninguno debe aparecer
      tal cual).
- [ ] Una sola visualización, no más.
- [ ] Marca de agua visible pero no invasiva.
- [ ] La recomendación final está en negrita y es la última línea del
      documento.