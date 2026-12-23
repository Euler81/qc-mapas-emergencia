# IA para Control de Calidad en Mapas de Emergencia

Prototipo para el desafío **Innovatón Challenge Track + CONAE**. Revisa automáticamente mapas generados durante incendios, inundaciones u otras emergencias y detecta **inconsistencias, omisiones o errores** antes de su entrega final. Cada hallazgo se explica (qué, dónde, por qué, con qué evidencia) para que una persona decida rápido. La decisión final es siempre humana.

> **Estado:** en desarrollo. Las bases oficiales del desafío no estaban confirmadas; el alcance puede ajustarse (ver `PRD.md`).

## Qué hace
- Carga un paquete de mapa (GeoPackage / GeoJSON / Shapefile) y asigna sus capas a roles (incendio, inundación, vías, hidrografía, uso de suelo, infraestructura, áreas críticas).
- Ejecuta controles de **geometría**, **atributos**, **consistencia entre capas**, **omisiones** (vías faltantes contra una referencia) y **metadatos**.
- Emite un **veredicto con regla explícita** (`ACEPTABLE`, `CON_OBSERVACIONES`, `INCOMPLETO`, `RECHAZADO`) y la **cobertura** de capas analizadas.
- Genera un informe HTML/JSON/GeoJSON/CSV con trazabilidad, y una interfaz para revisar, aceptar o descartar hallazgos.
- Se evalúa con **inyección de errores** y ground truth, con tipos de error retenidos para evitar resultados circulares.

> No certifica que un mapa sea correcto: informa qué errores detectan sus reglas y qué capas pudo analizar. No modifica los archivos de entrada.

## Requisitos
- Python **3.12+**

## Instalación
```bash
git clone https://github.com/Euler81/qc-mapas-emergencia.git
cd qc-mapas-emergencia
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt  # o requirements.lock para una réplica exacta
cp .env.example .env             # completar solo si se usan fuentes remotas
```

## Uso
```bash
# Generar mapas sintéticos de muestra (sin red ni credenciales)
python -m src.cli generate-sample

# Revisar un mapa
python -m src.cli review data/sample/synthetic_map_errors.gpkg --out outputs/

# Evaluar con inyección de errores
python -m src.cli evaluate

# Interfaz
streamlit run app/main.py

# Calidad
ruff check .
pytest tests/
```

## Arquitectura (resumen)
`Carga → Controles → Consolidación → Veredicto → Informe → Revisión humana`

Detalle en [`ARCHITECTURE.md`](ARCHITECTURE.md): esquema del hallazgo, catálogo de reglas, regla de veredicto y diseño de la evaluación.

## Catálogo de controles (resumen)
| Categoría | Ejemplos |
| :--- | :--- |
| Geometría (`GEO-*`) | polígonos inválidos, autointersecciones, slivers, CRS ausente, coordenadas invertidas |
| Atributos (`ATT-*`) | campos obligatorios, valores fuera de catálogo, IDs duplicados, fechas incoherentes |
| Entre capas (`XLY-*`) | vía transitable en zona inundada, infraestructura dentro del perímetro de incendio |
| Omisiones (`COM-*`) | candidatas a omisión de vías contra OpenStreetMap, capas requeridas ausentes |
| Metadatos (`MET-*`) | CRS o superficie declarados vs. reales |

## Documentación del proyecto
| Archivo | Contenido |
| :--- | :--- |
| `AGENTS.md` | Reglas y convenciones de desarrollo |
| `PRD.md` | Alcance, usuarios y requisitos |
| `ARCHITECTURE.md` | Flujo, hallazgos, reglas, veredicto y evaluación |
| `DATA_SOURCES.md` | Fuentes, referencia y datos sintéticos |
| `TASKS.md` | Plan por fases |

## Limitaciones
- La referencia de vías (OpenStreetMap) puede estar desactualizada: las diferencias son **candidatas a omisión**, no errores confirmados.
- Esquemas y catálogos de capas incluidos son de ejemplo hasta confirmar los oficiales.
- Los umbrales y severidades son hipótesis de trabajo pendientes de validación con un experto.
- Los datos de `data/sample/` son sintéticos; los resultados sobre ellos no representan un evento real.
- La capa LLM (opcional) está desactivada por defecto.

## Fuentes y créditos
OpenStreetMap (© colaboradores de OpenStreetMap, licencia ODbL), Copernicus, NASA FIRMS, IGN y CONAE (a confirmar). Ver `DATA_SOURCES.md`.

## Licencia
`[A DEFINIR]`
