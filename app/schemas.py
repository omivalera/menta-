"""Esquemas Pydantic v2 iniciales para el backend mínimo de MENTA (Sprint 0).

PROPUESTA / PENDIENTE DE VALIDACIÓN CLÍNICA (Enrique Guillermo Laval Zaldívar).
Se usa `extra="forbid"` para evitar la inyección accidental de campos con PII.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

SchemaVersion = Literal["0.1.0-draft"]
RiskLevel = Literal["NONE", "LOW", "MODERATE", "HIGH", "CRITICAL"]
PHQ9Band = Literal["minimal", "mild", "moderate", "moderately_severe", "severe"]
GAD7Band = Literal["minimal", "mild", "moderate", "severe"]

ScaleItem = Annotated[int, Field(ge=0, le=3, strict=True)]


def _phq9_band(total: int) -> PHQ9Band:
    if total <= 4:
        return "minimal"
    if total <= 9:
        return "mild"
    if total <= 14:
        return "moderate"
    if total <= 19:
        return "moderately_severe"
    return "severe"


def _gad7_band(total: int) -> GAD7Band:
    if total <= 4:
        return "minimal"
    if total <= 9:
        return "mild"
    if total <= 14:
        return "moderate"
    return "severe"


class PHQ9Payload(BaseModel):
    """Subestructura PHQ-9 (9 ítems, cada uno en 0..3)."""

    model_config = ConfigDict(extra="forbid")

    items: list[ScaleItem] = Field(..., min_length=9, max_length=9)
    total_score: int | None = Field(default=None, ge=0, le=27, strict=True)
    item9_score: int | None = Field(default=None, ge=0, le=3, strict=True)
    severity_band: PHQ9Band | None = None

    @model_validator(mode="after")
    def _validate_and_derive(self) -> PHQ9Payload:
        computed_total = sum(self.items)
        computed_item9 = self.items[8]
        computed_band = _phq9_band(computed_total)

        if self.total_score is not None and self.total_score != computed_total:
            raise ValueError("total_score no coincide con la suma de items PHQ-9")
        if self.item9_score is not None and self.item9_score != computed_item9:
            raise ValueError("item9_score no coincide con items[8] de PHQ-9")
        if self.severity_band is not None and self.severity_band != computed_band:
            raise ValueError("severity_band no coincide con el total PHQ-9")

        self.total_score = computed_total
        self.item9_score = computed_item9
        self.severity_band = computed_band
        return self


class GAD7Payload(BaseModel):
    """Subestructura GAD-7 (7 ítems, cada uno en 0..3)."""

    model_config = ConfigDict(extra="forbid")

    items: list[ScaleItem] = Field(..., min_length=7, max_length=7)
    total_score: int | None = Field(default=None, ge=0, le=21, strict=True)
    severity_band: GAD7Band | None = None

    @model_validator(mode="after")
    def _validate_and_derive(self) -> GAD7Payload:
        computed_total = sum(self.items)
        computed_band = _gad7_band(computed_total)

        if self.total_score is not None and self.total_score != computed_total:
            raise ValueError("total_score no coincide con la suma de items GAD-7")
        if self.severity_band is not None and self.severity_band != computed_band:
            raise ValueError("severity_band no coincide con el total GAD-7")

        self.total_score = computed_total
        self.severity_band = computed_band
        return self


class DailyCheckinCreate(BaseModel):
    """Contrato de entrada `daily_checkin` (PHQ-9 / GAD-7)."""

    model_config = ConfigDict(extra="forbid")

    schema_version: SchemaVersion = "0.1.0-draft"
    checkin_id: UUID
    subject_id: UUID
    recorded_at: datetime
    phq9: PHQ9Payload
    gad7: GAD7Payload
    sleep_hours: float | None = Field(default=None, ge=0, le=24)
    mood_self_report: int | None = Field(default=None, ge=1, le=5, strict=True)
    free_text: str | None = Field(default=None, max_length=2000)
    manual_help_request: bool = False


class CrisisEvaluation(BaseModel):
    """Resultado determinista de `evaluate_crisis`."""

    model_config = ConfigDict(extra="forbid")

    deterministic_level: RiskLevel
    risk_level: RiskLevel
    severity_rank: int = Field(..., ge=0, le=4, strict=True)
    trigger_alert: bool
    triggered_rules: list[str]
    required_actions: list[str]
    llm_override_allowed: Literal[False]
    llm_downgrade_blocked: bool


class DailyCheckinResponse(BaseModel):
    """Respuesta del endpoint de check-in diario con evaluación determinista."""

    model_config = ConfigDict(extra="forbid")

    schema_version: SchemaVersion
    checkin_id: UUID
    subject_id: UUID
    recorded_at: datetime
    phq9: PHQ9Payload
    gad7: GAD7Payload
    sleep_hours: float | None = None
    mood_self_report: int | None = None
    crisis_evaluation: CrisisEvaluation


class HealthResponse(BaseModel):
    """Respuesta mínima del endpoint `GET /health`."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"]
    service: Literal["menta"]
    clinical_validation: Literal["pending"]
