# PRD.md — Especificación del Producto

## 1. Visión General
Asistente de control de calidad que revisa mapas generados durante emergencias (incendios, inundaciones u otras) y detecta **inconsistencias, omisiones o errores** antes de la entrega final, explicando cada hallazgo para que un revisor humano decida rápido y con criterio. Objetivo del desafío: mejorar **precisión, claridad y velocidad de revisión** en contextos donde cada decisión importa.

## 2. Contexto del Desafío (Innovatón Challenge Track + CONAE)
Según el flyer oficial: desarrollar soluciones digitales que ayuden a detectar inconsistencias, omisiones o errores en productos geoespaciales críticos, combinando IA, visión computacional, procesamiento de lenguaje natural y geoinformática.
- **Estado:** fechas, formato, equipos, premios, criterios de evaluación, **formato de entrada de los mapas**, entregables y datasets: **[A CONFIRMAR]**. Revisar la fuente oficial antes de implementar.
- Este desafío es distinto de "Inteligencia Satelital para la Economía Azul". No mezclar alcances ni repositorios.
- **Supuesto de trabajo `[A CONFIRMAR]`:** los productos llegan como datos vectoriales (GeoPackage / GeoJSON / Shapefile) con capas temáticas. Si el desafío espera mapas en PDF o imagen, el alcance cambia (ver Fase 8).

## 3. Alcance

### 3.1 Tipos de control (MVP)
| Categoría | Qué revisa | Ejemplo del flyer |
| :--- | :--- | :--- |
| **Geometría** | Polígonos inválidos, autointersecciones, vacíos, slivers, duplicados, CRS, coordenadas invertidas | "Geometría inconsistente" en el perímetro del incendio |
| **Atributos** | Campos obligatorios, tipos, valores fuera de catálogo, IDs duplicados, fechas incoherentes | "Atributo inconsistente: clasificación no válida" |
| **Entre capas** | Reglas espaciales entre capas (p. ej. vía transitable dentro de zona inundada) | Consistencia entre vías, inundación e infraestructura |
| **Completitud / omisiones** | Elementos de una referencia que faltan en la capa (candidatas a omisión) | "Omisión detectada: vía no registrada" |
| **Metadatos** | Coherencia entre lo declarado (CRS, fechas, superficies) y el contenido | Contraste memoria técnica vs. mapa |

### 3.2 Fuera del MVP
Corrección automática del mapa, revisión de mapas en PDF o imagen, detección de omisiones por visión computacional sobre imágenes satelitales, integración con sistemas de despacho, procesamiento en tiempo real. Quedan para Fase 8 si las bases lo requieren.

## 4. Usuarios Objetivo
- **Revisor/analista GIS de emergencias (primario):** valida productos antes de entregarlos; necesita una lista priorizada de hallazgos con evidencia.
- **Productor del mapa:** corrige a partir del informe.
- **Coordinador de emergencia:** lee el estado general y la cobertura, no el detalle técnico.
- **Integrador (técnico):** usa la CLI o el módulo `src/` dentro de un flujo propio.

## 5. Requisitos Funcionales (MVP)
- **RF-01 Carga de paquete:** leer GeoPackage, GeoJSON o Shapefile; mapear capas a roles canónicos (`config/layer_roles.yaml`); detectar y registrar CRS.
- **RF-02 Controles geométricos** (`GEO-*`).
- **RF-03 Controles de atributos** (`ATT-*`) a partir de esquemas YAML configurables.
- **RF-04 Controles entre capas** (`XLY-*`) a partir de reglas YAML configurables.
- **RF-05 Omisiones** (`COM-*`): comparación de vías contra una referencia (OpenStreetMap) y verificación de capas esperadas.
- **RF-06 Metadatos** (`MET-*`): contraste determinista entre metadatos declarados y contenido. Extensión LLM opcional y desactivada por defecto.
- **RF-07 Consolidación y veredicto:** unificar hallazgos, calcular cobertura por capa y emitir veredicto con regla explícita.
- **RF-08 Informe:** HTML legible + JSON + GeoJSON + CSV, con trazabilidad (hash de entradas, `ruleset_version`, fecha, fuentes de referencia).
- **RF-09 Interfaz:** mapa de hallazgos, filtros (categoría, severidad, capa), detalle con evidencia, **revisión humana** (aceptar / descartar con nota) y reexportación del informe.
- **RF-10 Evaluación:** inyector de errores sobre mapas limpios, ground truth y métricas (precisión, recall, F1) por categoría y por regla, incluyendo tipos de error retenidos.
- **RF-11 (opcional) Visión computacional:** candidatas a omisión desde imágenes satelitales.

## 6. Requisitos No Funcionales
- **Velocidad:** revisión de un paquete típico en tiempo acorde a una emergencia. Meta provisional `[A DEFINIR]`: < 60 s para ~50 mil features.
- **Reproducible y determinista:** misma entrada y reglas → mismo informe. Un comando con datos de muestra, sin red ni credenciales.
- **Explicabilidad:** todo hallazgo con evidencia, ubicación y sugerencia.
- **No destructivo:** nunca modifica los archivos de entrada.
- **Privacidad:** sin envío de datos a servicios externos por defecto.
- **Claridad:** el informe debe poder leerlo alguien sin formación SIG (estado general, cobertura y qué hacer).

## 7. Criterios de Éxito del Prototipo
- **Recall y precisión medidos** por categoría con errores inyectados (con tipos retenidos) y **tasa de falsos positivos por mapa** revisada en mapas reales o realistas.
- **Veredicto coherente:** nunca "aceptable" con errores críticos o capas sin analizar.
- **Claridad validada** con al menos 1–2 analistas reales (¿entienden y confían en el informe?).
- **Ahorro de tiempo** estimado frente a revisión manual (medición simple con 1–2 revisores).
- Limitaciones declaradas: la herramienta detecta lo que sus reglas y referencias permiten; no certifica la veracidad del mapa respecto del terreno.

## 8. Riesgos
| Riesgo | Mitigación |
| :--- | :--- |
| Formato de entrada oficial distinto (PDF/imagen) | Confirmar en Fase 0; arquitectura de detectores desacoplada de la carga |
| Falta de mapas reales con errores etiquetados | Inyección de errores + mapas sintéticos etiquetados + revisión manual de FP en productos reales |
| Evaluación circular (reglas diseñadas para los errores inyectados) | Tipos de error retenidos y revisión en mapas reales; no presentar recall inyectado como desempeño real |
| Falsos positivos que generan fatiga de alertas | Severidades, umbrales ajustables, revisión humana con descarte registrado, medición de FP por mapa |
| OSM desactualizado o incompleto | Hallazgos como "candidata a omisión", fecha de referencia visible, clases de vía configurables |
| Esquemas y catálogos oficiales desconocidos | Esquemas YAML de ejemplo etiquetados; fácil reemplazo |
| Alucinación o fuga de datos con LLM | Desactivado por defecto; salida verificada contra cálculos; sin decisión de veredicto |
| Umbrales no validados | Declararlos como hipótesis y validarlos con un experto |
