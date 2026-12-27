"""Pruebas de contrato del esqueleto FastAPI y validación Pydantic (Sprint 0).

Sin datos reales ni PII; todos los identificadores son UUID sintéticos.
"""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from app.main import evaluate_daily_checkin, health_check
from app.schemas import DailyCheckinCreate


def _sample_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema_version": "0.1.0-draft",
        "checkin_id": "00000000-0000-4000-8000-000000000101",
        "subject_id": "00000000-0000-4000-8000-000000000001",
        "recorded_at": "2026-12-27T18:10:00Z",
        "phq9": {"items": [0, 1, 0, 1, 0, 0, 0, 0, 0]},
        "gad7": {"items": [1, 0, 1, 0, 0, 0, 1]},
        "sleep_hours": 7.5,
        "mood_self_report": 4,
    }
    payload.update(overrides)
    return payload


def test_health_endpoint_contract() -> None:
    response = health_check()
    assert response.model_dump() == {
        "status": "ok",
        "service": "menta",
        "clinical_validation": "pending",
    }


def test_daily_checkin_derives_scores_and_returns_none_risk() -> None:
    model = DailyCheckinCreate.model_validate(_sample_payload())
    assert model.phq9.total_score == 2
    assert model.phq9.item9_score == 0
    assert model.phq9.severity_band == "minimal"
    assert model.gad7.total_score == 3
    assert model.gad7.severity_band == "minimal"

    response = evaluate_daily_checkin(model)
    assert response.crisis_evaluation.risk_level == "NONE"
    assert response.crisis_evaluation.trigger_alert is False
    assert response.crisis_evaluation.llm_override_allowed is False


def test_daily_checkin_item9_positive_triggers_deterministic_alert() -> None:
    model = DailyCheckinCreate.model_validate(
        _sample_payload(phq9={"items": [0, 0, 0, 0, 0, 0, 0, 0, 1]})
    )
    response = evaluate_daily_checkin(model)
    assert response.crisis_evaluation.risk_level == "HIGH"
    assert response.crisis_evaluation.trigger_alert is True
    assert "R-HIGH-001" in response.crisis_evaluation.triggered_rules

    critical_model = DailyCheckinCreate.model_validate(
        _sample_payload(phq9={"items": [0, 0, 0, 0, 0, 0, 0, 0, 2]})
    )
    critical_response = evaluate_daily_checkin(critical_model)
    assert critical_response.crisis_evaluation.risk_level == "CRITICAL"
    assert critical_response.crisis_evaluation.trigger_alert is True
    assert "R-CRIT-001" in critical_response.crisis_evaluation.triggered_rules


def test_daily_checkin_free_text_is_not_echoed_in_response() -> None:
    model = DailyCheckinCreate.model_validate(
        _sample_payload(free_text="No quiero seguir viviendo")
    )
    response = evaluate_daily_checkin(model)
    assert response.crisis_evaluation.risk_level == "CRITICAL"
    assert "R-CRIT-002" in response.crisis_evaluation.triggered_rules
    assert "free_text" not in response.model_dump()


@pytest.mark.parametrize(
    "bad_payload",
    [
        # Longitud inválida de PHQ-9
        _sample_payload(phq9={"items": [0] * 8}),
        # Longitud inválida de GAD-7
        _sample_payload(gad7={"items": [0] * 6}),
        # Valor fuera de rango 0..3
        _sample_payload(phq9={"items": [0, 0, 0, 0, 0, 0, 0, 0, 4]}),
        # Booleano rechazado como entero
        _sample_payload(gad7={"items": [True, 0, 0, 0, 0, 0, 0]}),
        # total_score inconsistente con items
        _sample_payload(phq9={"items": [1, 0, 0, 0, 0, 0, 0, 0, 0], "total_score": 5}),
        # item9_score inconsistente con items[8]
        _sample_payload(phq9={"items": [0, 0, 0, 0, 0, 0, 0, 0, 2], "item9_score": 0}),
        # Campo inesperado rechazado (prevención de PII accidental)
        _sample_payload(unexpected_pii_field="blocked"),
        # UUID inválido
        _sample_payload(subject_id="no-es-uuid"),
    ],
)
def test_daily_checkin_rejects_invalid_payloads(bad_payload: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        DailyCheckinCreate.model_validate(bad_payload)


def test_http_routes_are_registered_on_fastapi_app() -> None:
    from app.main import app

    route_methods = {
        route.path: set(route.methods or ())
        for route in app.routes
        if hasattr(route, "methods")
    }
    assert "GET" in route_methods.get("/health", set())
    assert "POST" in route_methods.get("/checkins/daily", set())


def test_http_endpoints_via_testclient_if_httpx_available() -> None:
    httpx = pytest.importorskip("httpx")
    assert httpx is not None
    from fastapi.testclient import TestClient

    from app.main import app

    client = TestClient(app)
    health_res = client.get("/health")
    assert health_res.status_code == 200
    assert health_res.json()["status"] == "ok"

    checkin_res = client.post("/checkins/daily", json=_sample_payload())
    assert checkin_res.status_code == 200
    assert checkin_res.json()["crisis_evaluation"]["risk_level"] == "NONE"

    invalid_res = client.post(
        "/checkins/daily",
        json=_sample_payload(unexpected_pii_field="blocked"),
    )
    assert invalid_res.status_code == 422
