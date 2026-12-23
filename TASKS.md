# TASKS.md — Plan de Implementación Paso a Paso

> Marcar `[x]` al completar. Si las bases oficiales cambian el alcance (formato de entrada, entregables), revisar `PRD.md` primero.

## Fase 0: Confirmaciones
- [ ] Revisar la fuente oficial del desafío: fechas, formato de **entrada** de los mapas (¿vectorial, PDF, imagen?), entregables (prototipo, pitch, video), datasets, criterios de evaluación.
- [ ] Confirmar esquemas y catálogos oficiales de capas (o acordar los de ejemplo).
- [ ] Acordar con un experto en cartografía de emergencias las severidades y umbrales de `config/rules.yaml`.
- [ ] Definir los roles de capa requeridos (`required_roles`).
- [ ] Confirmar licencias y términos de las fuentes de `DATA_SOURCES.md`.

## Fase 1: Configuración y base
- [ ] Entorno (Python 3.12+), instalar `requirements.txt`, generar `requirements.lock`.
- [ ] Estructura de carpetas, `pyproject.toml` (ruff y pytest), `.gitignore`, `.env.example`, `README.md`.
- [ ] `src/config.py`: lectura de `.env` y carga de `config/rules.yaml`.
- [ ] Modelos `pydantic`: `Finding`, `MapBundle`, configuración de reglas.
- [ ] Carga de paquetes (`src/io/`): `.gpkg`, `.geojson`, `.shp`; detección de CRS; mapeo a roles (`config/layer_roles.yaml`); SHA-256 de entradas.
- [ ] Utilidades de CRS: `estimate_utm_crs`, fallback, funciones métricas (buffers y áreas en metros) con test de caso conocido.
- [ ] Generador de datos sintéticos (`src/sample_data/`) y `data/sample/` (mapa limpio, marcado `synthetic: true`).
- [ ] CLI esqueleto (`src/cli.py`) y CI (`.github/workflows/ci.yml`: `ruff check .` y `pytest tests/`).

## Fase 2: Controles deterministas
- [ ] `GEO-001` a `GEO-009` (`src/checks/geometry.py`), con tests por regla y `hypothesis`.
- [ ] Esquemas YAML de ejemplo por rol y controles `ATT-001` a `ATT-006` (`src/checks/attributes.py`).
- [ ] Reglas YAML entre capas y controles `XLY-001` a `XLY-003` (`src/checks/cross_layer.py`).
- [ ] `COM-002` (capas requeridas ausentes o vacías).
- [ ] Controles deterministas de metadatos `MET-001` a `MET-003` (`src/checks/metadata.py`).

## Fase 3: Consolidación, veredicto e informe
- [ ] Consolidación: deduplicación, orden determinista, `finding_id` determinista.
- [ ] Cobertura por rol (`analizada` / `parcial` / `no_analizada`).
- [ ] Veredicto (`src/verdict.py`) con la regla de `ARCHITECTURE.md` §5 y tabla de tests de precedencia.
- [ ] Informe: HTML (jinja2), JSON, GeoJSON y CSV, con trazabilidad y sección de limitaciones.
- [ ] Comando `python -m src.cli review` de punta a punta sobre `data/sample/`.
- [ ] Test de no modificación de entradas y de determinismo.

## Fase 4: Omisiones
- [ ] Cliente de referencia OSM (Overpass) con caché en `data/reference/` y registro de fecha.
- [ ] `COM-001` según `ARCHITECTURE.md` §4.1, con tolerancias en metros.
- [ ] Evaluarla con la inyección de omisiones y pasar su confianza a `calibrated` si corresponde.

## Fase 5: Evaluación
- [ ] Inyector de errores (`src/evaluation/inject.py`) y `ground_truth.json`, con semilla fija.
- [ ] Emparejamiento hallazgo ↔ error y métricas (precisión, recall, F1, FP por mapa) por regla y categoría.
- [ ] Separar tipos de error de desarrollo y **retenidos**; reportarlos por separado.
- [ ] `python -m src.cli evaluate` y `outputs/eval/metrics.json`.
- [ ] Revisión manual de falsos positivos en 2–3 mapas realistas (productos reales si hay acceso).
- [ ] Ajustar umbrales y severidades con los resultados y documentar los cambios (`ruleset_version`).

## Fase 6: IA sobre metadatos (desactivada por defecto)
- [ ] Capa LLM para metadatos (`MET-004`), desactivada por defecto, con verificación de cada afirmación contra cálculos.

## Fase 7: Interfaz y entregable
- [ ] `app/main.py`: carga de paquete, mapa de hallazgos (folium), filtros por categoría/severidad/capa, detalle con evidencia.
- [ ] Revisión humana: aceptar/descartar con nota, `review_state.json`, veredicto recalculado y reexportación.
- [ ] Mostrar siempre cobertura, `ruleset_version`, fecha y limitaciones.
- [ ] Probar con 1–2 analistas reales (¿entienden el informe? ¿cuánto tiempo ahorran?) y ajustar.
- [ ] Desplegar una demo pública con `data/sample/`.
- [ ] Completar `README.md` y preparar el entregable de presentación según las bases `[A CONFIRMAR]`.

## Fase 8 (Extensiones opcionales, según bases y tiempo)
- [ ] Visión computacional: candidatas a omisión desde imágenes satelitales (segmentación de vías), evaluada con la misma inyección.
- [ ] Soporte de mapas en PDF o imagen (extracción de capas o georreferenciación), si las bases lo exigen.
- [ ] Exposición como API (FastAPI) para integrarla a un flujo de producción de mapas.
