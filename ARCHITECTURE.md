# ARCHITECTURE.md — Arquitectura Técnica

> `[A DEFINIR]` = propuesta provisional a validar con un experto en cartografía de emergencias. `[A CONFIRMAR]` = depende de las bases oficiales o de fuentes externas.

## 1. Flujo
```text
[Entrada] paquete de mapa: .gpkg / .geojson / .shp  (+ metadatos opcionales)  (+ referencia opcional)
   ▼
[1. Carga y normalización  src/io/]
   Lectura (pyogrio) -> CRS declarado/ausente -> mapeo de capas a roles canónicos -> MapBundle
   ▼
[2. Controles  src/checks/]   (funciones puras: MapBundle, config -> list[Finding])
   geometry (GEO-*) · attributes (ATT-*) · cross_layer (XLY-*) · completeness (COM-*) · metadata (MET-*)
   ▼
[3. Consolidación  src/findings/]
   Deduplicar · ordenar determinísticamente · calcular cobertura por rol de capa
   ▼
[4. Veredicto  src/verdict.py]
   Regla explícita sobre hallazgos abiertos y cobertura
   ▼
[5. Reporte  src/reporting/]  ->  outputs/<producto>/{report.html, findings.json, findings.geojson, findings.csv}
   ▼
[6. Revisión humana  app/main.py]
   Mapa de hallazgos · filtros · aceptar/descartar con nota -> review_state.json -> informe final recalculado
```
`src/cli.py` ejecuta 1–5 sin interfaz. `app/main.py` solo usa la API de `src/`. La evaluación (`src/evaluation/`) es un flujo aparte (§7).

## 2. Modelo de entrada

### 2.1 MapBundle
Objeto con: capas por nombre y el rol de cada una, CRS original por capa, metadatos declarados (dict), referencia opcional (vías OSM con fecha), hashes SHA-256 de los archivos de entrada y rutas de origen. **Inmutable**: los controles no modifican el bundle.

### 2.2 Roles canónicos de capa
Basados en las capas del flyer; ampliables en `config/layer_roles.yaml` (nombre de capa o patrón → rol).

| Rol | Geometría esperada | Descripción |
| :--- | :--- | :--- |
| `fire_perimeter` | Polígono | Perímetro de incendio activo |
| `flood_extent` | Polígono | Zona inundada |
| `critical_areas` | Polígono | Áreas de riesgo / críticas |
| `access_roads` | Línea | Vías de acceso (principales y secundarias) |
| `hydrography` | Línea / polígono | Hidrografía |
| `land_use` | Polígono | Uso de suelo |
| `infrastructure` | Punto / polígono | Infraestructura (hospitales, escuelas, etc.) |

- **Roles requeridos** (`required_roles` en `config/rules.yaml`): `[A DEFINIR]`. Propuesta: al menos una capa de amenaza (`fire_perimeter` o `flood_extent`), más `access_roads` e `infrastructure`.
- Una capa del paquete sin rol asignado se informa como "sin rol" (info) y no se analiza.

## 3. Esquema del hallazgo (`Finding`)
Modelo `pydantic`. Exportado a JSON, GeoJSON (propiedades + geometría de ubicación) y CSV.

| Campo | Tipo | Descripción |
| :--- | :--- | :--- |
| `finding_id` | `str` | **Determinista**: uuid5 de `rule_id` + rol + `feature_id` + hash de la geometría involucrada |
| `rule_id` | `str` | Ej. `GEO-001` (catálogo §4) |
| `category` | `enum` | `geometry` · `attribute` · `cross_layer` · `completeness` · `metadata` |
| `severity` | `enum` | `critical` · `major` · `minor` · `info` |
| `layer_role` | `str` | Rol canónico de la capa |
| `source_layer` | `str` | Nombre original de la capa |
| `feature_id` | `str \| null` | Identificador del elemento (o índice de fila si no hay ID) |
| `message` | `str` | Descripción legible en español |
| `evidence` | `dict` | Valores y medidas que sustentan el hallazgo (obligatorio, no vacío) |
| `location` | `Point (EPSG:4326)` | Punto representativo (p. ej. el punto de invalidez) |
| `geometry` | `geometry \| null` | Geometría involucrada (opcional) |
| `detector` | `enum` | `rule` · `diff` · `cv` · `llm` |
| `confidence` | `float [0,1]` | Probabilidad estimada de que sea un error real |
| `confidence_basis` | `enum` | `deterministic` (hecho verificable) · `calibrated` (calibrada con evaluación) · `uncalibrated` |
| `suggested_fix` | `str \| null` | Sugerencia; **nunca se aplica** |
| `ruleset_version` | `str` | Versión del catálogo de reglas |
| `review_status` | `enum` | `open` · `accepted` · `dismissed` (revisión humana) |
| `reviewer_note` | `str \| null` | Nota del revisor |

**Confianza honesta:** los hallazgos deterministas (p. ej. geometría inválida) tienen `confidence = 1.0` y base `deterministic`. Los heurísticos (omisiones, LLM) empiezan `uncalibrated` y pasan a `calibrated` solo tras medirlos en la evaluación (§7). No existe una "confianza global del análisis".

## 4. Catálogo de reglas
Fuente de verdad: `config/rules.yaml` (id, categoría, severidad por defecto, umbrales, habilitación, justificación). Propuesta inicial `[A DEFINIR]`:

| `rule_id` | Qué detecta | Severidad por defecto |
| :--- | :--- | :--- |
| `GEO-001` | Geometría inválida (`shapely.is_valid`; motivo con `explain_validity`), excepto los casos de `GEO-002` | critical en capas de amenaza; major en el resto |
| `GEO-002` | Autointersección / anillo mal formado | igual que `GEO-001` |
| `GEO-003` | Geometría nula o vacía | major |
| `GEO-004` | Sliver o polígono de área despreciable (`GEOM_SLIVER_MIN_AREA_M2`) | minor |
| `GEO-005` | Geometrías duplicadas o vértices consecutivos repetidos | minor |
| `GEO-006` | Solapamiento indebido dentro de una capa (donde la capa no debería solaparse) | major |
| `GEO-007` | Elementos fuera de la extensión esperada del producto | major |
| `GEO-008` | Sospecha de coordenadas invertidas (lat/lon) | critical |
| `GEO-009` | CRS ausente en el archivo, o incompatible con sus coordenadas | critical |
| `ATT-001` | Campo obligatorio ausente en la capa | major |
| `ATT-002` | Valor nulo en campo obligatorio | major |
| `ATT-003` | Valor fuera del catálogo permitido | major |
| `ATT-004` | Tipo de dato incorrecto | minor |
| `ATT-005` | Identificador duplicado | major |
| `ATT-006` | Fechas incoherentes (p. ej. posterior a la fecha del producto) | major |
| `XLY-001` | Vía marcada transitable dentro de zona inundada | critical |
| `XLY-002` | Infraestructura dentro de un perímetro de amenaza sin clasificar como riesgo | major |
| `XLY-003` | Amenaza fuera de toda área de interés declarada | minor |
| `COM-001` | **Candidata a omisión** de vía (referencia sin cobertura en el producto) | major (vías principales) / minor |
| `COM-002` | Capa requerida ausente o vacía | major |
| `MET-001` | CRS declarado en metadatos ≠ CRS del archivo | major |
| `MET-002` | Superficie declarada vs. calculada fuera de tolerancia | major |
| `MET-003` | Fecha declarada incoherente con los datos | major |
| `MET-004` | Discrepancia propuesta por LLM (siempre `uncalibrated`, nunca crítica por sí sola) | info / minor |

**Criterio de severidad:**
- `critical`: invalida o vuelve peligroso el producto (CRS ausente, geometría inválida en una amenaza, vía transitable bajo agua).
- `major`: error probable con impacto operativo.
- `minor`: defecto de calidad sin impacto operativo inmediato.
- `info`: observación.

Las reglas `XLY-*` y los esquemas `ATT-*` se declaran en YAML (rol de origen, rol de destino, relación espacial, condición de atributo) para poder ajustarlas sin tocar código.

Campos de ejemplo `[A CONFIRMAR]`: `access_roads.transit_status` (`passable` · `restricted` · `blocked`) para `XLY-001`; `infrastructure.risk_status` (`at_risk` · `not_at_risk` · `unknown`) para `XLY-002`.

### 4.1 Omisiones de vías (`COM-001`)
1. Obtener la referencia de vías (OSM vía Overpass, o caché en `data/reference/`) para la extensión de las amenazas + `ROAD_CHECK_BUFFER_KM`; registrar la **fecha de la referencia**.
2. Filtrar por `REF_ROAD_CLASSES`.
3. En CRS proyectado local: `faltante = referencia − buffer(vías del producto, ROAD_MATCH_TOL_M)`.
4. Agrupar tramos conectados; reportar los que superen `ROAD_MIN_MISSING_M`.
5. Evidencia: longitud (m), clase de vía, ids OSM, fecha de la referencia, tolerancia usada.
6. Siempre se redacta como **candidata a omisión** que requiere confirmación; OSM puede estar desactualizado o incompleto. Confianza `uncalibrated` hasta evaluarla.

### 4.2 Metadatos y LLM (`MET-*`)
- **Núcleo determinista:** extraer metadatos declarados (CRS, fechas, superficies, conteos) de un `metadata.yaml` o de la memoria técnica en formato estructurado y compararlos con lo calculado del contenido.
- **Capa LLM (opcional, `LLM_ENABLED=false` por defecto, Fase 6):** puede proponer discrepancias a partir de texto libre. Interfaz `LLMClient` intercambiable (proveedor `[A DEFINIR]`). Reglas: la salida es **estructurada**, cada afirmación numérica se **verifica con código** antes de convertirse en hallazgo, nunca decide el veredicto y nunca produce hallazgos críticos por sí sola. Tests con cliente simulado.

## 5. Consolidación, cobertura y veredicto

**Cobertura por rol:** `analizada` (todos los controles aplicables corrieron) · `parcial` (se omitieron controles, p. ej. falta la referencia) · `no_analizada` (ausente, vacía, ilegible o sin CRS). Se informa siempre.

**Veredicto (regla explícita, en este orden de precedencia):**
1. **`RECHAZADO`**: hay ≥ 1 hallazgo `critical` abierto.
2. **`INCOMPLETO`**: algún rol requerido, o alguna capa del paquete con rol, está `no_analizada` o `parcial`.
3. **`CON_OBSERVACIONES`**: hay ≥ 1 hallazgo `major` abierto, o `minor` abiertos ≥ `MINOR_WARN_THRESHOLD`.
4. **`ACEPTABLE`**: ninguna de las anteriores. Significa "no se detectaron errores con las reglas X (versión Y) en las capas analizadas", **no** "el mapa es correcto".

El informe muestra el veredicto **junto con las reglas que lo determinan** (qué hallazgos, qué capas). Se calculan dos versiones: **automático** y **tras revisión humana** (los hallazgos `dismissed` no cuentan; los `accepted` sí). Los `critical` descartados quedan registrados con la nota del revisor.

## 6. Reporte y trazabilidad
- `report.html` (jinja2): veredicto, cobertura por rol, resumen por categoría y severidad, lista priorizada con evidencia, mapa estático o enlace a la interfaz, sección **Limitaciones**.
- `findings.json` / `findings.geojson` / `findings.csv`: hallazgos completos.
- **Trazabilidad:** SHA-256 de cada archivo de entrada, `ruleset_version`, fecha de revisión (UTC), versión de la herramienta, fuente y fecha de la referencia OSM, CRS originales, parámetros usados.
- **Determinismo:** hallazgos ordenados por (severidad, rol, regla, `feature_id`); `finding_id` determinista; misma entrada, reglas y referencia cacheada → mismo informe (sin contar la fecha de revisión).

## 7. Evaluación (`src/evaluation/`)
Sin mapas reales etiquetados, se mide con **inyección de errores** sobre mapas limpios, y se complementa con revisión en mapas realistas.

1. **Mapas limpios:** generados por `src/sample_data/` (sintéticos, `synthetic: true`) o productos reales sin hallazgos tras revisión manual.
2. **Inyector** (`inject.py`, semilla fija): aplica errores conocidos y escribe `ground_truth.json`. Tipos iniciales:
   - Geometría: autointersección (moño), colapso de polígono a línea, vértices duplicados, inversión lat/lon, sliver, geometría vacía, solapamiento, pérdida de CRS.
   - Atributos: categoría inválida, nulo en obligatorio, tipo erróneo, ID duplicado, fecha futura.
   - Entre capas: vía transitable dentro de la zona inundada, infraestructura dentro del perímetro sin clasificar.
   - Omisiones: borrar tramos de vía de longitud ≥ `ROAD_MIN_MISSING_M`.
3. **`ground_truth.json`:** lista de `{error_id, category, expected_rule, layer_role, feature_id | geometry, params, seed}`.
4. **Emparejamiento:** un hallazgo acierta (TP) si coincide la categoría y (`feature_id`, o geometría dentro de tolerancia para omisiones). Sin hallazgo → FN. Hallazgo sin error inyectado → FP.
5. **Métricas** (`outputs/eval/metrics.json`): precisión, recall y F1 por regla y por categoría, FP por mapa limpio y tiempo de ejecución.
6. **Anti-circularidad:** separar tipos de error de **desarrollo** y **retenidos** `[A DEFINIR]`; informar ambos por separado. Complementar con revisión manual de falsos positivos en 2–3 mapas realistas. El recall sobre errores inyectados **no** es desempeño en producción.
7. **Calibración:** con los resultados, la confianza de reglas heurísticas (`COM-001`, LLM) pasa de `uncalibrated` a `calibrated`.

## 8. Decisiones de Diseño
- **Reglas como datos** (YAML versionado): severidades, umbrales y catálogos ajustables sin tocar código; la versión viaja en cada informe.
- **Determinismo primero, IA donde aporta:** la mayoría de los errores se detectan con reglas verificables; la IA se reserva para omisiones y texto libre.
- **Controles independientes y puros:** se pueden activar o desactivar por regla y probar de forma aislada.
- **Sin autocorrección:** el revisor solo informa y sugiere.
- **Humano en el circuito:** el veredicto automático es una propuesta; la revisión humana lo recalcula.
- **Salidas abiertas** (GeoJSON, JSON, CSV, HTML) para integrar con otros flujos.

## 9. Validación (tests)
- Un test por regla: caso que dispara y caso que no (fixtures mínimas en `tests/`).
- `hypothesis` para propiedades geométricas (p. ej. un polígono válido nunca dispara `GEO-001`).
- CRS: tolerancias en metros correctas (caso sintético con distancia conocida); sin uso de grados como metros.
- Determinismo: dos ejecuciones sobre `data/sample/` producen informes idénticos, salvo la fecha de revisión.
- Veredicto: tabla de casos que cubre la precedencia (§5) y la imposibilidad de `ACEPTABLE` con críticos o capas requeridas sin analizar.
- Evaluación: el pipeline de evaluación corre sobre `data/sample/` y reproduce `metrics.json`.
- No modificación: los archivos de entrada conservan su SHA-256 tras la revisión.
