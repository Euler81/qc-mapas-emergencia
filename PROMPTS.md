# Prompts para el agente

Usar uno por sesión, en orden. Revisar y commitear antes de pasar al siguiente.

## 0. Arranque (sin código)
```text
Leé AGENTS.md y los documentos en el orden que indica. No escribas código.
Resumí el alcance del MVP, listá contradicciones o vacíos que encuentres y proponé el plan de la Fase 1.
Esperá mi aprobación.
```

## 1. Base
```text
Implementá la Fase 1 de TASKS.md. config/rules.yaml ya tiene umbrales iniciales: completá el catálogo sin cambiar valores.
Terminá con `ruff check .` y `pytest tests/` en verde, mostrame la salida y marcá las tareas hechas.
```

## 2. Controles deterministas
```text
Implementá la Fase 2. Trabajá por grupo (GEO, ATT, XLY, COM-002, MET), con un test que dispare y otro que no por regla.
Cada control es una función pura según AGENTS.md. Commit por grupo.
```

## 3. Veredicto e informe
```text
Implementá la Fase 3. Incluí la tabla de tests de precedencia del veredicto, el test de determinismo y el de no modificación de entradas.
Demostrá `review` de punta a punta sobre data/sample/.
```

## 4. Omisiones de vías
```text
Implementá la Fase 4 (COM-001) según ARCHITECTURE.md §4.1. Los tests no usan red: usá la referencia sintética.
La confianza queda `uncalibrated`.
```

## 5. Evaluación
```text
Implementá la Fase 5. Separá tipos de error de desarrollo y retenidos, y proponeme la división antes de codificar.
No ajustes reglas mirando los retenidos. Reportá métricas reales, aunque sean malas.
```

## 6. IA sobre metadatos
```text
Implementá la Fase 6: el LLM contrasta la memoria técnica en texto libre con el mapa.
Preguntame el proveedor antes de empezar. Desactivado por defecto, tests con cliente simulado y
cada número verificado con código antes de crear un hallazgo.
```

## 7. Interfaz y demo
```text
Implementá la Fase 7. La app solo consume la API de src/. Incluí revisión humana y veredicto recalculado.
Prepará el despliegue de la demo con datos sintéticos, pero no publiques sin mi confirmación.
```

## Recordatorio para cualquier sesión
```text
No inventes requisitos, catálogos ni URLs oficiales. Si algo está [A CONFIRMAR] y te bloquea, preguntá.
No debilites ni borres tests para que pasen.
```
