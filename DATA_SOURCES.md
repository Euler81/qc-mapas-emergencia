# DATA_SOURCES.md — Fuentes de Datos

> Las bases oficiales del desafío no están confirmadas. Esta lista es de trabajo. **Verificar producto exacto, formato, licencia y acceso** antes de depender de cada fuente. Lo no confirmado queda como `[A CONFIRMAR]`. No inventar URLs ni IDs de productos.

## 1. Qué datos necesita el proyecto
| Necesidad | Para qué | Fuente candidata | Acceso | Notas |
| :--- | :--- | :--- | :--- | :--- |
| **Mapas de emergencia reales** (vectores) | Revisar productos reales, medir falsos positivos | Copernicus Emergency Management Service (cartografía rápida); productos de organismos nacionales | `[A CONFIRMAR]` formatos y licencia | Los productos publicados pueden incluir capas de extensión de evento, infraestructura y vías |
| **Focos de calor / incendios** | Contraste con el perímetro de incendio | NASA FIRMS | API con `MAP_KEY` | `[A CONFIRMAR]` términos de uso |
| **Extensión de inundación** | Capa de amenaza de ejemplo | Productos derivados de Sentinel-1/2; CONAE (SAOCOM) | `[A CONFIRMAR]` | SAOCOM es radar (SAR): útil para inundaciones |
| **Referencia de vías** | `COM-001` (candidatas a omisión) | OpenStreetMap (Overpass API o extractos) | Pública; **licencia ODbL: requiere atribución** | No es verdad terreno; guardar fecha de la referencia |
| **Capas de referencia de Argentina** (rutas, hidrografía, límites) | Mapas realistas y contraste | IGN, datos.gob.ar, organismos de manejo del fuego | `[A CONFIRMAR]` servicios y licencias | Verificar vigencia de cada capa |
| **Imágenes satelitales** (opcional, Fase 7) | Visión computacional para omisiones | Sentinel-2 (Copernicus Data Space), catálogos CONAE | `[A CONFIRMAR]` | Solo si las bases lo piden o hay tiempo |
| **Esquemas y catálogos oficiales de capas** | Controles de atributos (`ATT-*`) | Bases del desafío / organismos productores | `[A CONFIRMAR]` | Hasta confirmarlos se usan esquemas **de ejemplo** etiquetados |

## 2. Plan B sin credenciales ni red: `data/sample/`
Todo es **sintético** y lo declara (`synthetic: true`). Nunca usarlo para mostrar resultados como si fueran de un evento real.
- `synthetic_map_clean.gpkg`: mapa limpio con las capas de los roles canónicos (trama vial, perímetro de incendio, zona inundada, hidrografía, uso de suelo, infraestructura, áreas de riesgo). Ubicación ficticia, de escala similar al ejemplo del flyer.
- `synthetic_map_errors.gpkg` + `ground_truth.json`: el mismo mapa con errores inyectados y su verdad terreno.
- `reference_roads.gpkg`: referencia de vías sintética para `COM-001`.
- `metadata.yaml`: metadatos declarados de ejemplo (con y sin discrepancias).
- Tamaño total < 5 MB. Se genera con `python -m src.cli generate-sample`.

## 3. Notas de calidad y uso
- **Productos reales:** no versionarlos. Revisar licencia y confidencialidad: pueden mostrar infraestructura crítica o datos personales.
- **OSM:** registrar fecha de descarga; las vías nuevas o recientes pueden faltar en la referencia y las del producto pueden ser más actuales (falso positivo posible).
- **CRS:** los productos reales suelen venir en CRS proyectados locales o en 4326; no asumir. Un CRS ausente es un hallazgo (`GEO-009`).
- **Atribución:** incluir en el informe y en el README las atribuciones que exija cada fuente.
