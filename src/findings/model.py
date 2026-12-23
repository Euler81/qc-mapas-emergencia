"""Modelos Pydantic para hallazgos y MapBundle."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from pydantic import BaseModel, Field


class FindingCategory(str, Enum):
    """Categorías de hallazgos."""
    GEOMETRY = "geometry"
    ATTRIBUTE = "attribute"
    CROSS_LAYER = "cross_layer"
    COMPLETENESS = "completeness"
    METADATA = "metadata"


class FindingSeverity(str, Enum):
    """Severidad de los hallazgos."""
    CRITICAL = "critical"
    MAJOR = "major"
    MINOR = "minor"
    INFO = "info"


class FindingDetector(str, Enum):
    """Fuente del detector que encontró el hallazgo."""
    RULE = "rule"
    DIFF = "diff"
    CV = "cv"
    LLM = "llm"


class FindingStatus(str, Enum):
    """Estado de revisión humana."""
    OPEN = "open"
    ACCEPTED = "accepted"
    DISMISSED = "dismissed"


class Finding(BaseModel):
    """Modelo Pydantic para un hallazgo individual."""

    finding_id: str = Field(default="")
    rule_id: str
    category: FindingCategory
    severity: FindingSeverity
    layer_role: str
    source_layer: str
    feature_id: str | None = None
    message: str = ""
    evidence: dict[str, Any] = Field(default_factory=dict)
    location: Any = None
    geometry: Any | None = None
    detector: FindingDetector = FindingDetector.RULE
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    confidence_basis: str = "deterministic"
    suggested_fix: str | None = None
    ruleset_version: str = "0.1.0"
    review_status: FindingStatus = FindingStatus.OPEN
    reviewer_note: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    def model_post_init(self, /, __context: Any) -> None:
        """Generar finding_id determinista si no se provee."""
        if not self.finding_id:
            parts = [
                self.rule_id,
                self.layer_role,
                self.source_layer,
                str(self.feature_id or ""),
                str(self.geometry.wkt if self.geometry else ""),
            ]
            seed = "|".join(parts)
            self.finding_id = str(uuid5(NAMESPACE_URL, seed))

    def to_json(self) -> str:
        """Convertir a string JSON."""
        import json
        return json.dumps(self.model_dump(mode="json"), ensure_ascii=False, indent=2)

    def to_geojson(self) -> dict[str, Any]:
        """Convertir a diccionario GeoJSON."""
        from shapely import to_geojson as shapely_to_geojson
        geo_json: dict[str, Any] = {
            "type": "Feature",
            "properties": self.model_dump(mode="json"),
        }
        if self.geometry is not None:
            geo_json["geometry"] = shapely_to_geojson(self.geometry)
        return geo_json

    def to_csv_row(self) -> dict[str, str]:
        """Convertir a fila para CSV."""
        return {
            "finding_id": self.finding_id,
            "rule_id": self.rule_id,
            "category": self.category.value,
            "severity": self.severity.value,
            "layer_role": self.layer_role,
            "source_layer": self.source_layer,
            "feature_id": self.feature_id or "",
            "message": self.message,
            "evidence": str(self.evidence),
            "confidence": str(self.confidence),
            "confidence_basis": self.confidence_basis,
            "review_status": self.review_status.value,
        }


class MapBundle:
    """Contenedor inmutable de un paquete de mapa con sus capas y metadatos.

    Este objeto es la entrada principal para los controles (checks).
    Los controles no modifican el bundle; solo lo leen y devuelven hallazgos.
    """

    def __init__(
        self,
        capas: dict[str, Any],
        crs_original: dict[str, str],
        metadatos: dict[str, Any],
        referencia: Any | None = None,
        hash_entradas: str | None = None,
        synthetic: bool = False,
    ):
        self.capas = capas
        self.crs_original = crs_original
        self.metadatos = metadatos
        self.referencia = referencia
        self.hash_entradas = hash_entradas
        self.synthetic = synthetic

    def __repr__(self) -> str:
        return f"MapBundle(capas={list(self.capas.keys())}, crs={self.crs_original}, synthetic={self.synthetic})"

    def get_layer(self, role: str) -> Any:
        """Obtener una capa por su rol canónico."""
        return self.capas.get(role)

    def has_layer(self, role: str) -> bool:
        """Verificar si tiene una capa con el rol especificado."""
        return role in self.capas

    def get_all_layers(self) -> list[Any]:
        """Obtener todas las capas."""
        return list(self.capas.values())