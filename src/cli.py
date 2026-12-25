"""CLI del proyecto IA Control Calidad Mapas de Emergencia.

Comandos:
- review <ruta> --out <dir>: revisar un mapa y generar informe
- evaluate: ejecutar evaluación con inyección de errores
- generate-sample [--dir dir]: generar mapas sintéticos de muestra
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src.evaluation.evaluate import evaluate
from src.llm.client import configured_client
from src.reference.osm import fetch_roads
from src.reporting.report import write_reports
from src.review import review_map
from src.sample_data.generate import (
    generate_clean_map,
    generate_map_with_errors,
    generate_reference_roads,
)


def cmd_review(args: argparse.Namespace) -> int:
    """Revisar un mapa y escribir los informes."""
    memo = Path(args.memo).read_text(encoding="utf-8-sig") if args.memo else None
    client = configured_client() if memo else None
    reference = Path(args.referencia) if args.referencia else None
    result = review_map(Path(args.input), memo=memo, llm=client, reference=reference)
    target = write_reports(result, Path(args.out))

    if result["sintetico"]:
        print("DATOS SINTÉTICOS: no representan un evento real")
    verdict = result["veredicto"]
    print(f"Veredicto: {verdict['estado']}")
    for reason in verdict["motivos"]:
        print(f"  - {reason}")
    print(f"Hallazgos: {len(result['hallazgos'])}")
    for f in result["hallazgos"]:
        element = f"#{f.feature_id}" if f.feature_id else ""
        layer = f.source_layer or f.layer_role
        print(f"  [{f.severity.value}] {f.rule_id} {layer}{element}: {f.message}")
    for row in result["cobertura"]:
        print(f"Cobertura {row['capa'] or row['rol']}: {row['estado']}")
    for rule, reason in result["omitidos"].items():
        if rule.startswith("MET-004"):
            print(f"{rule}: {reason}")
    print(f"Informes: {target}")
    return 0


def cmd_fetch_roads(args: argparse.Namespace) -> int:
    """Descargar la referencia de vías de OpenStreetMap para un mapa."""
    target = fetch_roads(Path(args.input))
    print(f"Referencia: {target} (© colaboradores de OpenStreetMap, ODbL)")
    return 0


def cmd_evaluate(args: argparse.Namespace) -> int:
    """Evaluar con inyección de errores."""
    metrics = evaluate()
    print(metrics["advertencia"])
    for group, m in metrics["por_grupo"].items():
        print(
            f"{group}: {m['detectados']}/{m['errores']} detectados, "
            f"recall {m['recall']}, precisión {m['precision']}, F1 {m['f1']}"
        )
    missed = sorted({c["error"] for c in metrics["casos"] if not c["detectado"]})
    print(f"No detectados: {', '.join(missed) or 'ninguno'}")
    print(f"Hallazgos por mapa limpio: {metrics['hallazgos_por_mapa_limpio']}")
    print(f"Tiempo: {metrics['segundos']} s. Detalle en outputs/eval/")
    return 0


def cmd_generate_sample(args: argparse.Namespace) -> int:
    """Generar mapas sintéticos de muestra."""
    output_dir = Path(args.dir) if args.dir else Path("data/sample")
    clean = generate_clean_map(output_dir)
    errors = generate_map_with_errors(output_dir)
    ref = generate_reference_roads(output_dir)
    print(f"Mapa limpio: {clean}")
    print(f"Mapa con errores: {errors}")
    print(f"Referencia vías: {ref}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description="IA para Control de Calidad en Mapas de Emergencia"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # review
    p_review = subparsers.add_parser("review", help="Revisar un mapa")
    p_review.add_argument("input", help="Ruta al mapa (.gpkg, .geojson, .shp)")
    p_review.add_argument("--out", default="outputs", help="Directorio de salida")
    p_review.add_argument("--memo", help="Memoria técnica (.txt o .md); se envía a la IA")
    p_review.add_argument("--referencia", help="Vías de referencia (.gpkg o .geojson)")
    p_review.set_defaults(func=cmd_review)

    p_roads = subparsers.add_parser("fetch-roads", help="Descargar vías de OpenStreetMap")
    p_roads.add_argument("input", help="Mapa que delimita la zona de búsqueda")
    p_roads.set_defaults(func=cmd_fetch_roads)

    # evaluate
    p_eval = subparsers.add_parser("evaluate", help="Evaluar con inyección de errores")
    p_eval.set_defaults(func=cmd_evaluate)

    # generate-sample
    p_sample = subparsers.add_parser("generate-sample", help="Generar mapas sintéticos")
    p_sample.add_argument("--dir", default="data/sample", help="Directorio de salida")
    p_sample.set_defaults(func=cmd_generate_sample)

    args = parser.parse_args()
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
