"""Modelos Pydantic para hallazgos y MapBundle."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Literal
from uuid import NAMESPACE_URL, uuid5

from pydantic import BaseModel, ConfigDict, Field, field_serializer
from shapely.geometry import mapping
from shapely.geometry.base import BaseGeometry


class FindingCategory(StrEnum):
    """Categorías de hallazgos."""

    GEOMETRY = "geometry"
    ATTRIBUTE = "attribute"
    CROSS_LAYER = "cross_layer"
    COMPLETENESS = "completeness"
    METADATA = "metadata"


class FindingSeverity(StrEnum):
    """Severidad de los hallazgos."""

    CRITICAL = "critical"
    MAJOR = "major"
    MINOR = "minor"
    INFO = "info"


class FindingDetector(StrEnum):
    """Fuente del detector que encontró el hallazgo."""

    RULE = "rule"
    DIFF = "diff"
    CV = "cv"
    LLM = "llm"


class FindingStatus(StrEnum):
    """Estado de revisión humana."""

    OPEN = "open"
    ACCEPTED = "accepted"
    DISMISSED = "dismissed"


class Finding(BaseModel):
    """Hallazgo individual (ARCHITECTURE.md §3)."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    finding_id: str = ""
    rule_id: str
    category: FindingCategory
    severity: FindingSeverity
    layer_role: str
    source_layer: str
    feature_id: str | None = None
    message: str = ""
    evidence: dict[str, Any] = Field(min_length=1)
    location: BaseGeometry | None = None
    geometry: BaseGeometry | None = None
    detector: FindingDetector = FindingDetector.RULE
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    confidence_basis: Literal["deterministic", "calibrated", "uncalibrated"] = (
        "deterministic"
    )
    suggested_fix: str | None = None
    ruleset_version: str = "0.1.0"
    review_status: FindingStatus = FindingStatus.OPEN
    reviewer_note: str | None = None

    def model_post_init(self, context: Any, /) -> None:
        """Generar un finding_id determinista si no se provee."""
        if not self.finding_id:
            parts = [
                self.rule_id,
                self.layer_role,
                self.source_layer,
                self.feature_id or "",
                str(self.evidence.get("campo", "")),
                "" if self.geometry is None else self.geometry.wkt,
            ]
            self.finding_id = str(uuid5(NAMESPACE_URL, "|".join(parts)))

    @field_serializer("location", "geometry", when_used="json")
    def _serialize_geometry(self, value: BaseGeometry | None) -> dict[str, Any] | None:
        return None if value is None else mapping(value)

    def to_json(self) -> str:
        """Convertir a string JSON."""
        return json.dumps(self.model_dump(mode="json"), ensure_ascii=False, indent=2)

    def to_geojson(self) -> dict[str, Any]:
        """Convertir a un Feature GeoJSON."""
        properties = self.model_dump(mode="json")
        geometry = properties.pop("geometry")
        return {
            "type": "Feature",
            "geometry": geometry or properties["location"],
            "properties": properties,
        }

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
            "evidence": json.dumps(self.evidence, ensure_ascii=False, sort_keys=True),
            "confidence": str(self.confidence),
            "confidence_basis": self.confidence_basis,
            "review_status": self.review_status.value,
        }


@dataclass(frozen=True)
class MapBundle:
    """Paquete de mapa: la entrada de los controles, que solo lo leen.

    Las capas se indexan por su nombre original y `roles` indica el rol de cada una,
    porque varias capas pueden compartir rol.
    """

    capas: dict[str, Any]
    roles: dict[str, str | None]
    crs_original: dict[str, str]
    metadatos: dict[str, Any] = field(default_factory=dict)
    hashes: dict[str, str] = field(default_factory=dict)
    referencia: Any | None = None
    synthetic: bool = False

    def get_layers(self, role: str) -> dict[str, Any]:
        """Capas que tienen el rol indicado, por nombre."""
        return {
            name: gdf
            for name, gdf in self.capas.items()
            if self.roles.get(name) == role
        }

    def has_layer(self, role: str) -> bool:
        """Verificar si hay alguna capa con el rol indicado."""
        return role in self.roles.values()
