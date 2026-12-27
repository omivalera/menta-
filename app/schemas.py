"""Esquemas Pydantic v2 iniciales para el backend mínimo de MENTA (Turno 2).

PROPUESTA / PENDIENTE DE VALIDACIÓN CLÍNICA (Enrique Guillermo Laval Zaldívar).
Se usa `extra="forbid"` para evitar la inyección accidental de campos con PII.
Todos los timestamps exigen zona horaria explícita y se normalizan a UTC.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

SchemaVersion = Literal["0.1.0-draft"]
RiskLevel = Literal["NONE", "LOW", "MODERATE", "HIGH", "CRITICAL"]
PHQ9Band = Literal["minimal", "mild", "moderate", "moderately_severe", "severe"]
GAD7Band = Literal["minimal", "mild", "moderate", "severe"]
AgeRange = Literal["18-24", "25-34", "35-44", "45-54", "55+", "unspecified"]
SpontaneousEventType = Literal[
    "free_text_message",
    "distress_signal",
    "panic_episode",
    "manual_help_request",
]
EventChannel = Literal["app", "web", "cli_test", "other"]
ConsentScope = Literal[
    "checkin_storage",
    "llm_supportive_draft",
    "alert_notification",
    "synthetic_testing",
]
ConsentChannel = Literal["app", "web", "assisted_onboarding"]
AuditActorType = Literal[
    "deterministic_engine",
    "llm_assistant",
    "clinician",
    "system",
    "user",
]
AuditAction = Literal[
    "crisis_evaluated",
    "alert_triggered",
    "llm_downgrade_blocked",
    "consent_updated",
    "schema_validation_failed",
]
AuditResourceType = Literal[
    "initial_profile",
    "daily_checkin",
    "spontaneous_event",
    "consent_record",
]

FORBIDDEN_AUDIT_METADATA_KEYS: frozenset[str] = frozenset(
    {
        "free_text",
        "text_payload",
        "text",
        "raw_text",
        "run",
        "rut",
        "dni",
        "passport",
        "email",
        "phone",
        "telefono",
        "address",
        "direccion",
        "password",
        "secret",
        "token",
        "api_key",
    }
)


def _to_utc(value: datetime) -> datetime:
    """Normaliza cualquier datetime con zona horaria a UTC."""
    return value.astimezone(timezone.utc)


def _validate_iana_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Zona horaria IANA inválida: {value}") from exc
    return value


UTCDatetime = Annotated[AwareDatetime, AfterValidator(_to_utc)]
ScaleItem = Annotated[int, Field(ge=0, le=3, strict=True)]
IANATimezone = Annotated[str, Field(min_length=1, max_length=64), AfterValidator(_validate_iana_timezone)]
AuditMetadataValue = str | int | float | bool | None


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


class PreferredCheckinWindow(BaseModel):
    """Ventana horaria preferida para check-in diario (horas locales 0..23)."""

    model_config = ConfigDict(extra="forbid")

    start_hour: int = Field(..., ge=0, le=23, strict=True)
    end_hour: int = Field(..., ge=0, le=23, strict=True)


class InitialProfileCreate(BaseModel):
    """Contrato `initial_profile` (perfil basal pseudonimizado sin PII)."""

    model_config = ConfigDict(extra="forbid")

    schema_version: SchemaVersion = "0.1.0-draft"
    subject_id: UUID
    created_at: UTCDatetime
    locale: str = Field(..., min_length=2, max_length=16, pattern=r"^[a-z]{2}(-[A-Z]{2})?$")
    timezone: IANATimezone
    preferred_checkin_window: PreferredCheckinWindow | None = None
    age_range: AgeRange = "unspecified"
    support_network_configured: bool
    baseline_phq9_total: int | None = Field(default=None, ge=0, le=27, strict=True)
    baseline_gad7_total: int | None = Field(default=None, ge=0, le=21, strict=True)
    emergency_protocol_ack: bool


class InitialProfileResponse(InitialProfileCreate):
    """Respuesta validada del contrato `initial_profile`."""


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


class AuditLogEntry(BaseModel):
    """Registro inmutable (append-only) `audit_log`, sin texto crudo ni PII."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: SchemaVersion = "0.1.0-draft"
    audit_id: UUID
    event_timestamp: UTCDatetime
    actor_type: AuditActorType
    action: AuditAction
    resource_type: AuditResourceType
    resource_id: UUID
    deterministic_level: RiskLevel | None = None
    llm_suggested_level: RiskLevel | None = None
    final_level: RiskLevel | None = None
    downgrade_blocked: bool
    triggered_rules: list[str] = Field(default_factory=list)
    metadata_redacted: dict[str, AuditMetadataValue] = Field(default_factory=dict)

    @field_validator("metadata_redacted")
    @classmethod
    def _reject_sensitive_metadata_keys(
        cls, value: dict[str, AuditMetadataValue]
    ) -> dict[str, AuditMetadataValue]:
        for key in value:
            if key.lower() in FORBIDDEN_AUDIT_METADATA_KEYS:
                raise ValueError(
                    f"metadata_redacted no permite la clave sensible o de texto crudo: {key}"
                )
        return value


class DailyCheckinCreate(BaseModel):
    """Contrato de entrada `daily_checkin` (PHQ-9 / GAD-7).

    Nota: `manual_help_request` se mantiene como bandera defensiva opcional;
    pendiente de alinear explícitamente en `specs/schemas.md` vía `risk_gate`.
    """

    model_config = ConfigDict(extra="forbid")

    schema_version: SchemaVersion = "0.1.0-draft"
    checkin_id: UUID
    subject_id: UUID
    recorded_at: UTCDatetime
    phq9: PHQ9Payload
    gad7: GAD7Payload
    sleep_hours: float | None = Field(default=None, ge=0, le=24, allow_inf_nan=False)
    mood_self_report: int | None = Field(default=None, ge=1, le=5, strict=True)
    free_text: str | None = Field(default=None, max_length=2000)
    manual_help_request: bool = False


class DailyCheckinResponse(BaseModel):
    """Respuesta del endpoint de check-in diario (no devuelve `free_text`)."""

    model_config = ConfigDict(extra="forbid")

    schema_version: SchemaVersion
    checkin_id: UUID
    subject_id: UUID
    recorded_at: UTCDatetime
    phq9: PHQ9Payload
    gad7: GAD7Payload
    sleep_hours: float | None = Field(default=None, ge=0, le=24, allow_inf_nan=False)
    mood_self_report: int | None = Field(default=None, ge=1, le=5, strict=True)
    crisis_evaluation: CrisisEvaluation
    audit_log: AuditLogEntry


class SpontaneousEventCreate(BaseModel):
    """Contrato de entrada `spontaneous_event`."""

    model_config = ConfigDict(extra="forbid")

    schema_version: SchemaVersion = "0.1.0-draft"
    event_id: UUID
    subject_id: UUID
    occurred_at: UTCDatetime
    event_type: SpontaneousEventType
    channel: EventChannel
    text_payload: str | None = Field(default=None, max_length=2000)
    manual_help_request: bool

    @model_validator(mode="after")
    def _validate_manual_help_consistency(self) -> SpontaneousEventCreate:
        if self.event_type == "manual_help_request" and not self.manual_help_request:
            raise ValueError(
                "manual_help_request debe ser true cuando event_type es manual_help_request"
            )
        return self


class SpontaneousEventResponse(BaseModel):
    """Respuesta de `spontaneous_event` (no devuelve `text_payload`)."""

    model_config = ConfigDict(extra="forbid")

    schema_version: SchemaVersion
    event_id: UUID
    subject_id: UUID
    occurred_at: UTCDatetime
    event_type: SpontaneousEventType
    channel: EventChannel
    manual_help_request: bool
    crisis_evaluation: CrisisEvaluation
    audit_log: AuditLogEntry


class ConsentRecordCreate(BaseModel):
    """Contrato `consent_record` sin RUN ni documentos de identidad."""

    model_config = ConfigDict(extra="forbid")

    schema_version: SchemaVersion = "0.1.0-draft"
    consent_id: UUID
    subject_id: UUID
    consent_version: str = Field(..., min_length=1, max_length=32)
    scopes: list[ConsentScope] = Field(..., min_length=1)
    granted: bool
    granted_at: UTCDatetime
    revoked_at: UTCDatetime | None
    channel: ConsentChannel

    @model_validator(mode="after")
    def _validate_consent_state(self) -> ConsentRecordCreate:
        if len(set(self.scopes)) != len(self.scopes):
            raise ValueError("scopes no debe contener duplicados")
        if self.granted and self.revoked_at is not None:
            raise ValueError("revoked_at debe ser null cuando granted es true")
        if not self.granted and self.revoked_at is None:
            raise ValueError("revoked_at es obligatorio cuando granted es false")
        if self.revoked_at is not None and self.revoked_at < self.granted_at:
            raise ValueError("revoked_at no puede ser anterior a granted_at")
        return self


class ConsentRecordResponse(ConsentRecordCreate):
    """Respuesta validada de `consent_record` con entrada de auditoría."""

    audit_log: AuditLogEntry


class HealthResponse(BaseModel):
    """Respuesta mínima del endpoint `GET /health`."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"]
    service: Literal["menta"]
    clinical_validation: Literal["pending"]
