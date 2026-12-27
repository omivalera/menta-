"""Pruebas de contrato del backend mínimo FastAPI y validación Pydantic.

Cubre `initial_profile`, `daily_checkin`, `spontaneous_event`, `consent_record`,
`audit_log` y regresiones H-01/H-02/H-03. Sin datos reales ni PII.
"""

from __future__ import annotations

from datetime import timezone
from typing import Any

import pytest
from pydantic import ValidationError

from app.main import (
    app,
    evaluate_daily_checkin,
    evaluate_spontaneous_event,
    health_check,
    register_consent,
    validate_initial_profile,
)
from app.schemas import (
    AuditLogEntry,
    ConsentRecordCreate,
    DailyCheckinCreate,
    DailyCheckinResponse,
    InitialProfileCreate,
    SpontaneousEventCreate,
)


def _sample_checkin(**overrides: Any) -> dict[str, Any]:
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


def _sample_profile(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema_version": "0.1.0-draft",
        "subject_id": "00000000-0000-4000-8000-000000000001",
        "created_at": "2026-12-27T18:00:00Z",
        "locale": "es-CL",
        "timezone": "America/Santiago",
        "preferred_checkin_window": {"start_hour": 19, "end_hour": 21},
        "age_range": "unspecified",
        "support_network_configured": False,
        "baseline_phq9_total": None,
        "baseline_gad7_total": None,
        "emergency_protocol_ack": True,
    }
    payload.update(overrides)
    return payload


def _sample_event(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema_version": "0.1.0-draft",
        "event_id": "00000000-0000-4000-8000-000000000201",
        "subject_id": "00000000-0000-4000-8000-000000000001",
        "occurred_at": "2026-12-27T18:20:00Z",
        "event_type": "manual_help_request",
        "channel": "cli_test",
        "text_payload": None,
        "manual_help_request": True,
    }
    payload.update(overrides)
    return payload


def _sample_consent(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema_version": "0.1.0-draft",
        "consent_id": "00000000-0000-4000-8000-000000000301",
        "subject_id": "00000000-0000-4000-8000-000000000001",
        "consent_version": "0.1.0-draft",
        "scopes": ["checkin_storage", "alert_notification"],
        "granted": True,
        "granted_at": "2026-12-27T18:00:00Z",
        "revoked_at": None,
        "channel": "web",
    }
    payload.update(overrides)
    return payload


def _sample_audit(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema_version": "0.1.0-draft",
        "audit_id": "00000000-0000-4000-8000-000000000401",
        "event_timestamp": "2026-12-27T18:20:01Z",
        "actor_type": "deterministic_engine",
        "action": "llm_downgrade_blocked",
        "resource_type": "spontaneous_event",
        "resource_id": "00000000-0000-4000-8000-000000000201",
        "deterministic_level": "CRITICAL",
        "llm_suggested_level": "LOW",
        "final_level": "CRITICAL",
        "downgrade_blocked": True,
        "triggered_rules": ["R-CRIT-003", "R-LLM-LOCK-001"],
        "metadata_redacted": {"text_length": 0, "llm_override_allowed": False},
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
    model = DailyCheckinCreate.model_validate(_sample_checkin())
    assert model.phq9.total_score == 2
    assert model.phq9.item9_score == 0
    assert model.phq9.severity_band == "minimal"
    assert model.gad7.total_score == 3
    assert model.gad7.severity_band == "minimal"

    response = evaluate_daily_checkin(model)
    assert response.crisis_evaluation.risk_level == "NONE"
    assert response.crisis_evaluation.trigger_alert is False
    assert response.crisis_evaluation.llm_override_allowed is False
    assert response.audit_log.action == "crisis_evaluated"
    assert response.audit_log.resource_type == "daily_checkin"
    assert response.audit_log.metadata_redacted["text_length"] == 0


def test_daily_checkin_item9_positive_triggers_deterministic_alert() -> None:
    model = DailyCheckinCreate.model_validate(
        _sample_checkin(phq9={"items": [0, 0, 0, 0, 0, 0, 0, 0, 1]})
    )
    response = evaluate_daily_checkin(model)
    assert response.crisis_evaluation.risk_level == "HIGH"
    assert response.crisis_evaluation.trigger_alert is True
    assert "R-HIGH-001" in response.crisis_evaluation.triggered_rules
    assert response.audit_log.action == "alert_triggered"

    critical_model = DailyCheckinCreate.model_validate(
        _sample_checkin(phq9={"items": [0, 0, 0, 0, 0, 0, 0, 0, 2]})
    )
    critical_response = evaluate_daily_checkin(critical_model)
    assert critical_response.crisis_evaluation.risk_level == "CRITICAL"
    assert critical_response.crisis_evaluation.trigger_alert is True
    assert "R-CRIT-001" in critical_response.crisis_evaluation.triggered_rules


def test_daily_checkin_free_text_is_not_echoed_in_response_or_audit() -> None:
    secret_phrase = "No quiero seguir viviendo"
    model = DailyCheckinCreate.model_validate(_sample_checkin(free_text=secret_phrase))
    response = evaluate_daily_checkin(model)
    dumped = response.model_dump()
    assert response.crisis_evaluation.risk_level == "CRITICAL"
    assert "R-CRIT-002" in response.crisis_evaluation.triggered_rules
    assert "free_text" not in dumped
    assert secret_phrase not in str(dumped)
    assert response.audit_log.metadata_redacted["text_length"] == len(secret_phrase)


def test_daily_checkin_normalizes_offset_timestamp_to_utc() -> None:
    model = DailyCheckinCreate.model_validate(
        _sample_checkin(recorded_at="2026-12-27T15:10:00-03:00")
    )
    assert model.recorded_at.tzinfo == timezone.utc
    assert model.recorded_at.hour == 18


@pytest.mark.parametrize(
    "bad_payload",
    [
        _sample_checkin(phq9={"items": [0] * 8}),
        _sample_checkin(gad7={"items": [0] * 6}),
        _sample_checkin(phq9={"items": [0, 0, 0, 0, 0, 0, 0, 0, 4]}),
        _sample_checkin(gad7={"items": [True, 0, 0, 0, 0, 0, 0]}),
        _sample_checkin(phq9={"items": [1, 0, 0, 0, 0, 0, 0, 0, 0], "total_score": 5}),
        _sample_checkin(phq9={"items": [0, 0, 0, 0, 0, 0, 0, 0, 2], "item9_score": 0}),
        _sample_checkin(unexpected_pii_field="blocked"),
        _sample_checkin(subject_id="no-es-uuid"),
        # H-02: timestamp naive sin zona horaria
        _sample_checkin(recorded_at="2026-12-27T18:10:00"),
        # H-03: NaN / inf rechazados en sleep_hours
        _sample_checkin(sleep_hours=float("nan")),
        _sample_checkin(sleep_hours=float("inf")),
    ],
)
def test_daily_checkin_rejects_invalid_payloads(bad_payload: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        DailyCheckinCreate.model_validate(bad_payload)


def test_daily_checkin_response_enforces_mood_range() -> None:
    base = evaluate_daily_checkin(
        DailyCheckinCreate.model_validate(_sample_checkin())
    ).model_dump()
    base["mood_self_report"] = 6
    with pytest.raises(ValidationError):
        DailyCheckinResponse.model_validate(base)


def test_initial_profile_contract_and_validations() -> None:
    model = InitialProfileCreate.model_validate(_sample_profile())
    response = validate_initial_profile(model)
    assert response.subject_id == model.subject_id
    assert response.timezone == "America/Santiago"
    assert response.created_at.tzinfo == timezone.utc

    for bad in [
        _sample_profile(timezone="Invalid/Zone"),
        _sample_profile(created_at="2026-12-27T18:00:00"),
        _sample_profile(baseline_phq9_total=28),
        _sample_profile(baseline_gad7_total=22),
        _sample_profile(unexpected_field="x"),
        _sample_profile(locale="spanish"),
    ]:
        with pytest.raises(ValidationError):
            InitialProfileCreate.model_validate(bad)


def test_spontaneous_event_contract_and_privacy() -> None:
    manual = SpontaneousEventCreate.model_validate(_sample_event())
    response = evaluate_spontaneous_event(manual)
    assert response.crisis_evaluation.risk_level == "CRITICAL"
    assert response.crisis_evaluation.trigger_alert is True
    assert "R-CRIT-003" in response.crisis_evaluation.triggered_rules
    assert response.audit_log.action == "alert_triggered"
    assert response.audit_log.resource_type == "spontaneous_event"

    text_event = SpontaneousEventCreate.model_validate(
        _sample_event(
            event_type="free_text_message",
            manual_help_request=False,
            text_payload="Me quiero morir",
        )
    )
    text_response = evaluate_spontaneous_event(text_event)
    assert text_response.crisis_evaluation.risk_level == "CRITICAL"
    assert "R-CRIT-002" in text_response.crisis_evaluation.triggered_rules
    assert "text_payload" not in text_response.model_dump()
    assert "Me quiero morir" not in str(text_response.model_dump())

    for bad in [
        _sample_event(event_type="manual_help_request", manual_help_request=False),
        _sample_event(occurred_at="2026-12-27T18:20:00"),
        _sample_event(unexpected_field="blocked"),
    ]:
        with pytest.raises(ValidationError):
            SpontaneousEventCreate.model_validate(bad)


def test_consent_record_contract_and_state_rules() -> None:
    granted = ConsentRecordCreate.model_validate(_sample_consent())
    granted_res = register_consent(granted)
    assert granted_res.granted is True
    assert granted_res.audit_log.action == "consent_updated"
    assert granted_res.audit_log.resource_type == "consent_record"

    revoked = ConsentRecordCreate.model_validate(
        _sample_consent(granted=False, revoked_at="2026-12-27T19:00:00Z")
    )
    assert revoked.revoked_at is not None
    assert revoked.revoked_at.tzinfo == timezone.utc

    for bad in [
        _sample_consent(scopes=[]),
        _sample_consent(scopes=["checkin_storage", "checkin_storage"]),
        _sample_consent(granted=False, revoked_at=None),
        _sample_consent(granted=True, revoked_at="2026-12-27T19:00:00Z"),
        _sample_consent(granted=False, revoked_at="2026-12-27T17:00:00Z"),
        _sample_consent(granted_at="2026-12-27T18:00:00"),
    ]:
        with pytest.raises(ValidationError):
            ConsentRecordCreate.model_validate(bad)


def test_audit_log_is_immutable_and_rejects_sensitive_keys() -> None:
    entry = AuditLogEntry.model_validate(_sample_audit())
    with pytest.raises(ValidationError):
        entry.downgrade_blocked = False  # type: ignore[misc]

    for bad_key in ("free_text", "text_payload", "RUN", "email", "api_key"):
        with pytest.raises(ValidationError):
            AuditLogEntry.model_validate(
                _sample_audit(metadata_redacted={bad_key: "forbidden"})
            )

    with pytest.raises(ValidationError):
        AuditLogEntry.model_validate(_sample_audit(event_timestamp="2026-12-27T18:20:01"))


def test_http_routes_are_registered_on_fastapi_app() -> None:
    route_methods = {
        route.path: set(route.methods or ())
        for route in app.routes
        if hasattr(route, "methods")
    }
    assert "GET" in route_methods.get("/health", set())
    assert "POST" in route_methods.get("/profiles/initial", set())
    assert "POST" in route_methods.get("/checkins/daily", set())
    assert "POST" in route_methods.get("/events/spontaneous", set())
    assert "POST" in route_methods.get("/consents", set())


def test_http_endpoints_via_testclient_if_httpx_available() -> None:
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    client = TestClient(app)
    assert client.get("/health").status_code == 200
    assert client.post("/profiles/initial", json=_sample_profile()).status_code == 200
    assert client.post("/checkins/daily", json=_sample_checkin()).status_code == 200
    assert client.post("/events/spontaneous", json=_sample_event()).status_code == 200
    assert client.post("/consents", json=_sample_consent()).status_code == 200
    assert (
        client.post(
            "/checkins/daily",
            json=_sample_checkin(unexpected_pii_field="blocked"),
        ).status_code
        == 422
    )
