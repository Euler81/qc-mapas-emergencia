# AGENTS.md — Reglas y Contexto para Agentes de IA

## 1. Descripción del Proyecto
**Nombre:** IA para Control de Calidad en Mapas de Emergencia (Desafío Innovatón Challenge Track + CONAE)
**Pregunta del desafío:** ¿cómo usar inteligencia artificial para asistir la revisión de mapas generados durante incendios, inundaciones u otras emergencias?
**Objetivo:** herramienta que recibe un mapa de emergencia (capas vectoriales + metadatos), lo revisa automáticamente y entrega **hallazgos explicados** (qué, dónde, por qué, severidad, evidencia) y un **veredicto explícito**, antes de la entrega final. **La decisión final es siempre humana.**

**Estado de las bases oficiales:** no confirmadas. El flyer no indica fechas, formato de entrada, datasets, entregables ni criterios de evaluación. **Antes de implementar, revisar la fuente oficial** y actualizar `PRD.md` si el alcance cambia.

**Regla de oro:** no inventar requisitos oficiales, esquemas o catálogos oficiales de capas, IDs de datasets, URLs ni credenciales. Lo no confirmado se marca `[A CONFIRMAR]`; todo valor provisional propuesto se marca `[A DEFINIR]`.

## 2. Documentos de Contexto (leer en este orden)
1. `PRD.md` — alcance, usuarios, MVP y qué queda fuera.
2. `ARCHITECTURE.md` — flujo, esquema de hallazgos, catálogo de reglas, veredicto, evaluación.
3. `DATA_SOURCES.md` — fuentes de mapas, referencias y plan B sintético.
4. `TASKS.md` — plan por fases con checklist. Marcar `[x]` al completar.

## 3. Stack Tecnológico
- **Lenguaje:** Python **3.12+**
- **Vector / geoespacial:** `shapely` (2.x, operaciones vectorizadas), `geopandas`, `pyogrio`, `pyproj`, `pandas`, `numpy`
- **Modelos de datos y config:** `pydantic` v2 (Finding, MapBundle, configuración), `pyyaml` (reglas y esquemas como datos), `python-dotenv`
- **Referencia externa:** `requests` (Overpass / OpenStreetMap)
- **Reportes:** `jinja2` (HTML), JSON, GeoJSON, CSV
- **Interfaz:** `streamlit`, `folium` + `streamlit-folium`
- **Calidad:** `pytest`, `pytest-cov`, `hypothesis` (propiedades geométricas), `ruff`
- **Opcional (Fase 8):** `rasterio` / `scikit-image` / `opencv-python-headless` (visión computacional), SDK de un LLM `[A DEFINIR]`

## 4. Estructura del Repositorio
```text
qc-mapas-emergencia/
├── AGENTS.md
├── PRD.md
├── ARCHITECTURE.md
├── DATA_SOURCES.md
├── TASKS.md
├── README.md
├── requirements.txt
├── requirements.lock           # pip freeze de una instalación probada
├── pyproject.toml              # ruff y pytest
├── .env.example
├── .gitignore
├── .github/workflows/ci.yml    # ruff + pytest sobre data/sample/
├── config/
│   ├── rules.yaml              # catálogo de reglas: severidad, umbrales, habilitación, versión
│   ├── layer_roles.yaml        # mapeo nombre de capa -> rol canónico
│   └── schemas/                # un YAML por rol: campos, tipos, catálogos [A CONFIRMAR]
├── data/
│   ├── sample/                 # Mapas SINTÉTICOS + ground truth (versionable, < 5 MB)
│   ├── raw/                    # Productos reales descargados - NO versionar
│   └── reference/              # Caché de referencias (OSM) - NO versionar
├── outputs/                    # Reportes generados - NO versionar
├── models/                     # Solo si se activa visión computacional (Fase 8)
├── notebooks/                  # Exploración (sin lógica de negocio)
├── src/
│   ├── __init__.py
│   ├── config.py               # Lectura de .env, constantes, carga de reglas
│   ├── cli.py                  # review | evaluate | generate-sample
│   ├── io/                     # Carga de paquetes, roles de capa, CRS
│   ├── checks/                 # geometry.py, attributes.py, cross_layer.py, completeness.py, metadata.py
│   ├── findings/               # Modelo Finding, consolidación, cobertura
│   ├── verdict.py              # Veredicto explícito a partir de hallazgos y cobertura
│   ├── reporting/              # HTML, JSON, GeoJSON, CSV
│   ├── evaluation/             # Inyector de errores, ground truth, métricas
│   └── sample_data/            # Generador de mapas sintéticos
├── app/
│   └── main.py                 # Solo UI; consume la API de src/
└── tests/
    └── conftest.py             # Fixtures sobre data/sample/
```

## 5. Comandos Clave
- Instalar: `pip install -r requirements.txt` (o `requirements.lock` para réplica exacta)
- Linter: `ruff check .`
- Tests: `pytest tests/`
- Generar muestra sintética: `python -m src.cli generate-sample`
- Revisar un mapa: `python -m src.cli review <ruta.gpkg> --out outputs/`
- Evaluar con inyección de errores: `python -m src.cli evaluate`
- Interfaz: `streamlit run app/main.py`

## 6. Reglas Estrictas (Do's & Don'ts)

### Idioma y convenciones
- Documentación, docstrings, comentarios y **mensajes de hallazgos** en **español**. Identificadores, columnas, `rule_id` y nombres de archivo en **inglés** `snake_case` (los `rule_id` con formato `GEO-001`).
- Los campos del hallazgo son los de `ARCHITECTURE.md` §3; no renombrar sin actualizarlo.

### El revisor no modifica el producto
- **Nunca modificar ni sobrescribir los archivos de entrada.** Las salidas van a `outputs/`. Las correcciones (p. ej. `make_valid`) son **sugerencias** en `suggested_fix`, no se aplican.

### CRS y geometría
- **Almacenamiento y salidas:** `EPSG:4326`.
- **Operaciones métricas** (buffers, tolerancias, áreas, longitudes): reproyectar a un CRS proyectado local con `GeoDataFrame.estimate_utm_crs()`. **No hardcodear** una faja (p. ej. POSGAR) salvo que el producto declare ese CRS.
- Si la extensión cruza varias zonas UTM (> ~6° de longitud), usar `AREA_CRS_FALLBACK` (`EPSG:6933`) para áreas y cálculo geodésico (`pyproj.Geod`) para longitudes.
- **Nunca** usar grados como metros (buffers o tolerancias en grados).
- **CRS ausente o inconsistente:** es un hallazgo crítico (`GEO-009`). Los controles métricos de esa capa se omiten y la capa queda **"no analizada"** en la cobertura, salvo que el usuario indique `--assume-crs`.
- No "arreglar" geometrías antes de validarlas: validar primero, reportar, y solo entonces (si se quiere) sugerir `make_valid`.

### Reglas como datos
- Severidades, umbrales, habilitación y versión de cada regla viven en `config/rules.yaml`. Esquemas y catálogos por rol en `config/schemas/*.yaml`. **No hardcodear** catálogos de valores en el código.
- Los catálogos y esquemas incluidos son **de ejemplo** hasta confirmar los oficiales (`[A CONFIRMAR]`). Etiquetarlos como tal.
- Cada cambio de reglas incrementa `ruleset_version`; todo informe la registra.

### Honestidad del sistema
- **Un hallazgo es verificable:** incluye `evidence` (valores o medidas) y ubicación. Sin evidencia no hay hallazgo.
- **No afirmar que un mapa "es correcto".** Solo: "no se detectaron errores con el conjunto de reglas X (versión Y) sobre las capas analizadas".
- **Sin "confianza global" engañosa.** La confianza es **por hallazgo** y declara su base (`confidence_basis`). El estado general sale de una **regla explícita** (ver `ARCHITECTURE.md` §5), nunca de un porcentaje opaco. Un mapa con errores críticos no puede figurar como "aceptable".
- **Cobertura visible:** toda capa esperada que no se pudo analizar (ausente, vacía, sin CRS) se informa y **impide el veredicto "aceptable"**.
- **OpenStreetMap no es verdad terreno.** Una diferencia contra OSM es una **candidata a omisión** que requiere revisión humana, con fecha de la referencia.
- **IA/LLM:** desactivado por defecto (`LLM_ENABLED=false`). Nunca decide el veredicto ni genera por sí solo un hallazgo crítico. Su salida se trata como propuesta y se **verifica contra cálculos** del código. No enviar datos de un mapa a un servicio externo sin activación explícita (los mapas pueden contener infraestructura crítica o datos personales).
- **Evaluación sin circularidad:** reportar métricas por categoría con tipos de error **retenidos** (no usados para diseñar las reglas) y revisar falsos positivos en mapas reales. No presentar el recall sobre errores inyectados como desempeño en producción.
- Los umbrales de `config/rules.yaml` son hipótesis de trabajo hasta validarlos con un experto en cartografía de emergencias.

### Datos
- No commitear productos reales, `.gpkg`/`.shp`/`.tif`/`.parquet` fuera de `data/sample/`. Nunca commitear `.env` ni credenciales.
- Todo dato de `data/sample/` es **sintético** y debe declararlo en su metadato (`synthetic: true`). Nunca presentar resultados sobre datos sintéticos como si fueran de un evento real.
- Respetar licencias y atribución (OpenStreetMap: ODbL; Copernicus y otras: `[A CONFIRMAR]`).

### Código
- Lógica en `src/`; `app/main.py` y notebooks solo orquestan o muestran.
- Cada control es una **función pura** `(MapBundle, config) -> list[Finding]`, con `rule_id` propio, tipada y con docstring (qué detecta, umbrales, falsos positivos conocidos).
- **Determinismo:** misma entrada y misma versión de reglas → mismo informe (ordenar hallazgos, `finding_id` determinista, semillas fijas).
- Un test mínimo por regla (caso que debe disparar y caso que no). Sin credenciales ni red en tests: usar `data/sample/`.
- Rendimiento: vectorizar con shapely 2 y usar índices espaciales (STRtree / `sjoin`); evitar bucles por feature en datasets grandes.
- Reproducibilidad: toda dependencia nueva va a `requirements.txt`; regenerar `requirements.lock`.
