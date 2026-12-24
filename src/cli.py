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

from src.checks.attributes import run_attribute_checks
from src.checks.geometry import run_geometry_checks
from src.config import load_rules
from src.io.loader import load_map_bundle
from src.sample_data.generate import (
    generate_clean_map,
    generate_map_with_errors,
    generate_reference_roads,
)


def cmd_review(args: argparse.Namespace) -> int:
    """Ejecutar revisión de un mapa."""
    input_path = Path(args.input)
    out_dir = Path(args.out) if args.out else Path("outputs")
    out_dir.mkdir(parents=True, exist_ok=True)

    config = load_rules()
    bundle = load_map_bundle(input_path)

    print(f"Revisando: {input_path}")
    if bundle.synthetic:
        print("DATOS SINTÉTICOS: no representan un evento real")
    for name, digest in bundle.hashes.items():
        print(f"SHA-256 {name}: {digest}")
    print(f"Capas: {list(bundle.capas)}")
    print(f"Roles: {bundle.roles}")
    print(f"CRS: {bundle.crs_original}")
    print(f"Salida: {out_dir}")

    findings_geo, omitted_geo = run_geometry_checks(bundle, config)
    findings_att, omitted_att = run_attribute_checks(bundle, config)
    findings = findings_geo + findings_att
    omitted = {**omitted_geo, **omitted_att}
    print(f"Hallazgos de geometría: {len(findings_geo)}")
    print(f"Hallazgos de atributos: {len(findings_att)}")
    for f in findings:
        print(f"  [{f.severity.value}] {f.rule_id} {f.source_layer}#{f.feature_id}: {f.message}")
    for rule, reason in omitted.items():
        print(f"Omitido {rule}: {reason}")
    print("Solo se revisó geometría y atributos: esto no es un veredicto sobre el mapa.")
    return 0


def cmd_evaluate(args: argparse.Namespace) -> int:
    """Ejecutar evaluación con inyección de errores."""
    print("Evaluación (placeholder - implementar en Fase 5)")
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
    p_review.set_defaults(func=cmd_review)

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
