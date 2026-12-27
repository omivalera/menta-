"""Esqueleto mínimo FastAPI de MENTA (Turno 2, costo $0).

Sin persistencia, sin llamadas a LLM y sin lógica de crisis fuera de `app.crisis`.
PROPUESTA / PENDIENTE DE VALIDACIÓN CLÍNICA (Enrique Guillermo Laval Zaldívar).
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import FastAPI

from app.crisis import evaluate_crisis
from app.schemas import (
    AuditAction,
    AuditLogEntry,
    AuditResourceType,
    ConsentRecordCreate,
    ConsentRecordResponse,
    CrisisEvaluation,
    DailyCheckinCreate,
    DailyCheckinResponse,
    HealthResponse,
    InitialProfileCreate,
    InitialProfileResponse,
    SpontaneousEventCreate,
    SpontaneousEventResponse,
)

app = FastAPI(
    title="MENTA — Sprint 0/1 API",
    version="0.1.0-draft",
    description=(
        "Esqueleto mínimo sin costo ($0) con validación Pydantic de contratos "
        "iniciales y evaluación determinista de crisis. Pendiente de validación "
        "clínica (Enrique Guillermo Laval Zaldívar)."
    ),
)


def _crisis_audit_action(evaluation: CrisisEvaluation) -> AuditAction:
    if evaluation.llm_downgrade_blocked:
        return "llm_downgrade_blocked"
    if evaluation.trigger_alert:
        return "alert_triggered"
    return "crisis_evaluated"


def _build_crisis_audit_log(
    *,
    resource_type: AuditResourceType,
    resource_id: UUID,
    evaluation: CrisisEvaluation,
    text_length: int,
) -> AuditLogEntry:
    return AuditLogEntry(
        audit_id=uuid4(),
        event_timestamp=datetime.now(timezone.utc),
        actor_type="deterministic_engine",
        action=_crisis_audit_action(evaluation),
        resource_type=resource_type,
        resource_id=resource_id,
        deterministic_level=evaluation.deterministic_level,
        llm_suggested_level=None,
        final_level=evaluation.risk_level,
        downgrade_blocked=evaluation.llm_downgrade_blocked,
        triggered_rules=list(evaluation.triggered_rules),
        metadata_redacted={
            "text_length": text_length,
            "llm_override_allowed": False,
        },
    )


@app.get("/health", response_model=HealthResponse, tags=["system"])
def health_check() -> HealthResponse:
    """Verificación mínima de vida del servicio (sin PII ni secretos)."""
    return HealthResponse(
        status="ok",
        service="menta",
        clinical_validation="pending",
    )


@app.post("/profiles/initial", response_model=InitialProfileResponse, tags=["profiles"])
def validate_initial_profile(payload: InitialProfileCreate) -> InitialProfileResponse:
    """Valida el perfil basal pseudonimizado sin almacenar datos."""
    return InitialProfileResponse.model_validate(payload.model_dump())


@app.post("/checkins/daily", response_model=DailyCheckinResponse, tags=["checkins"])
def evaluate_daily_checkin(payload: DailyCheckinCreate) -> DailyCheckinResponse:
    """Valida `daily_checkin` y ejecuta únicamente el motor determinista de crisis."""
    raw_eval = evaluate_crisis(
        phq9_total=payload.phq9.total_score,
        phq9_item9=payload.phq9.item9_score,
        gad7_total=payload.gad7.total_score,
        text=payload.free_text,
        manual_help_request=payload.manual_help_request,
    )
    evaluation = CrisisEvaluation.model_validate(raw_eval)
    audit_log = _build_crisis_audit_log(
        resource_type="daily_checkin",
        resource_id=payload.checkin_id,
        evaluation=evaluation,
        text_length=len(payload.free_text) if payload.free_text else 0,
    )
    return DailyCheckinResponse(
        schema_version=payload.schema_version,
        checkin_id=payload.checkin_id,
        subject_id=payload.subject_id,
        recorded_at=payload.recorded_at,
        phq9=payload.phq9,
        gad7=payload.gad7,
        sleep_hours=payload.sleep_hours,
        mood_self_report=payload.mood_self_report,
        crisis_evaluation=evaluation,
        audit_log=audit_log,
    )


@app.post(
    "/events/spontaneous",
    response_model=SpontaneousEventResponse,
    tags=["events"],
)
def evaluate_spontaneous_event(
    payload: SpontaneousEventCreate,
) -> SpontaneousEventResponse:
    """Valida `spontaneous_event` y ejecuta únicamente el motor determinista."""
    raw_eval = evaluate_crisis(
        text=payload.text_payload,
        manual_help_request=payload.manual_help_request,
    )
    evaluation = CrisisEvaluation.model_validate(raw_eval)
    audit_log = _build_crisis_audit_log(
        resource_type="spontaneous_event",
        resource_id=payload.event_id,
        evaluation=evaluation,
        text_length=len(payload.text_payload) if payload.text_payload else 0,
    )
    return SpontaneousEventResponse(
        schema_version=payload.schema_version,
        event_id=payload.event_id,
        subject_id=payload.subject_id,
        occurred_at=payload.occurred_at,
        event_type=payload.event_type,
        channel=payload.channel,
        manual_help_request=payload.manual_help_request,
        crisis_evaluation=evaluation,
        audit_log=audit_log,
    )


@app.post("/consents", response_model=ConsentRecordResponse, tags=["consents"])
def register_consent(payload: ConsentRecordCreate) -> ConsentRecordResponse:
    """Valida `consent_record` y emite entrada redactada de auditoría."""
    audit_log = AuditLogEntry(
        audit_id=uuid4(),
        event_timestamp=datetime.now(timezone.utc),
        actor_type="user",
        action="consent_updated",
        resource_type="consent_record",
        resource_id=payload.consent_id,
        downgrade_blocked=False,
        triggered_rules=[],
        metadata_redacted={
            "granted": payload.granted,
            "scope_count": len(payload.scopes),
        },
    )
    return ConsentRecordResponse(
        **payload.model_dump(),
        audit_log=audit_log,
    )
