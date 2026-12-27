"""Esqueleto mínimo FastAPI de MENTA (Sprint 0, costo $0).

Sin persistencia, sin llamadas a LLM y sin lógica de crisis fuera de `app.crisis`.
PROPUESTA / PENDIENTE DE VALIDACIÓN CLÍNICA (Enrique Guillermo Laval Zaldívar).
"""

from __future__ import annotations

from fastapi import FastAPI

from app.crisis import evaluate_crisis
from app.schemas import (
    CrisisEvaluation,
    DailyCheckinCreate,
    DailyCheckinResponse,
    HealthResponse,
)

app = FastAPI(
    title="MENTA — Sprint 0 API",
    version="0.1.0-draft",
    description=(
        "Esqueleto mínimo sin costo ($0) con validación Pydantic de daily_checkin "
        "y evaluación determinista de crisis. Pendiente de validación clínica "
        "(Enrique Guillermo Laval Zaldívar)."
    ),
)


@app.get("/health", response_model=HealthResponse, tags=["system"])
def health_check() -> HealthResponse:
    """Verificación mínima de vida del servicio (sin PII ni secretos)."""
    return HealthResponse(
        status="ok",
        service="menta",
        clinical_validation="pending",
    )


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
    return DailyCheckinResponse(
        schema_version=payload.schema_version,
        checkin_id=payload.checkin_id,
        subject_id=payload.subject_id,
        recorded_at=payload.recorded_at,
        phq9=payload.phq9,
        gad7=payload.gad7,
        sleep_hours=payload.sleep_hours,
        mood_self_report=payload.mood_self_report,
        crisis_evaluation=CrisisEvaluation.model_validate(raw_eval),
    )
