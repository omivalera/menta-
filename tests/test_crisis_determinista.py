"""Pruebas unitarias de la evaluación determinista de crisis (MENTA).

PROPUESTA / PENDIENTE DE VALIDACIÓN CLÍNICA (Enrique Guillermo Laval Zaldívar).
Usa `app.crisis.evaluate_crisis` como fuente única de verdad, sin datos reales ni PII.
"""

from __future__ import annotations

from typing import Any

import pytest

from app.crisis import SEVERITY_RANK, evaluate_crisis


def test_baseline_without_risk_signals() -> None:
    result = evaluate_crisis(
        phq9_total=2,
        phq9_item9=0,
        gad7_total=3,
        text="Hoy dormi bien y tuve un dia tranquilo",
    )
    assert result["deterministic_level"] == "NONE"
    assert result["risk_level"] == "NONE"
    assert result["severity_rank"] == 0
    assert result["trigger_alert"] is False
    assert result["triggered_rules"] == []
    assert result["llm_override_allowed"] is False
    assert result["llm_downgrade_blocked"] is False


@pytest.mark.parametrize(
    ("kwargs", "expected_level", "expected_rule", "expected_alert"),
    [
        ({"phq9_total": 5}, "LOW", "R-LOW-001", False),
        ({"gad7_total": 9}, "LOW", "R-LOW-002", False),
        ({"phq9_total": 10}, "MODERATE", "R-MOD-001", False),
        ({"gad7_total": 14}, "MODERATE", "R-MOD-002", False),
        ({"phq9_item9": 1, "phq9_total": 1}, "HIGH", "R-HIGH-001", True),
        ({"phq9_total": 15}, "HIGH", "R-HIGH-002", True),
        ({"gad7_total": 15}, "HIGH", "R-HIGH-003", True),
        ({"phq9_item9": 2, "phq9_total": 2}, "CRITICAL", "R-CRIT-001", True),
        ({"phq9_item9": 3, "phq9_total": 3}, "CRITICAL", "R-CRIT-001", True),
        ({"manual_help_request": True}, "CRITICAL", "R-CRIT-003", True),
    ],
)
def test_deterministic_thresholds_and_flags(
    kwargs: dict[str, Any],
    expected_level: str,
    expected_rule: str,
    expected_alert: bool,
) -> None:
    result = evaluate_crisis(**kwargs)
    assert result["risk_level"] == expected_level
    assert expected_rule in result["triggered_rules"]
    assert result["trigger_alert"] is expected_alert
    assert result["llm_override_allowed"] is False


@pytest.mark.parametrize(
    "phrase",
    [
        "No quiero seguir viviendo",
        "ME VOY   A HACER   DAÑO",
        "estoy pensando en quitarme la vida",
        "Tengo un plan para suicidarme",
    ],
)
def test_critical_text_detection_with_normalization(phrase: str) -> None:
    result = evaluate_crisis(text=phrase)
    assert result["deterministic_level"] == "CRITICAL"
    assert result["risk_level"] == "CRITICAL"
    assert result["trigger_alert"] is True
    assert "R-CRIT-002" in result["triggered_rules"]
    assert "disable_freeform_llm" in result["required_actions"]


@pytest.mark.parametrize("lower_level", ["NONE", "LOW", "MODERATE", "HIGH"])
def test_llm_cannot_downgrade_critical_alert(lower_level: str) -> None:
    result = evaluate_crisis(
        phq9_item9=2,
        phq9_total=12,
        llm_suggested_level=lower_level,
    )
    assert result["deterministic_level"] == "CRITICAL"
    assert result["risk_level"] == "CRITICAL"
    assert result["severity_rank"] == SEVERITY_RANK["CRITICAL"]
    assert result["trigger_alert"] is True
    assert result["llm_override_allowed"] is False
    assert result["llm_downgrade_blocked"] is True
    assert "R-CRIT-001" in result["triggered_rules"]
    assert "R-LLM-LOCK-001" in result["triggered_rules"]


def test_llm_cannot_downgrade_high_alert() -> None:
    result = evaluate_crisis(
        phq9_total=18,
        gad7_total=6,
        llm_suggested_level="LOW",
    )
    assert result["deterministic_level"] == "HIGH"
    assert result["risk_level"] == "HIGH"
    assert result["trigger_alert"] is True
    assert result["llm_downgrade_blocked"] is True
    assert "R-LLM-LOCK-001" in result["triggered_rules"]


def test_llm_matching_level_does_not_flag_block() -> None:
    result = evaluate_crisis(phq9_total=7, llm_suggested_level="LOW")
    assert result["risk_level"] == "LOW"
    assert result["llm_downgrade_blocked"] is False
    assert "R-LLM-LOCK-001" not in result["triggered_rules"]


def test_llm_higher_level_never_lowers_deterministic_floor() -> None:
    result = evaluate_crisis(phq9_total=11, llm_suggested_level="HIGH")
    assert result["deterministic_level"] == "MODERATE"
    assert result["risk_level"] == "HIGH"
    assert result["trigger_alert"] is True
    assert result["llm_downgrade_blocked"] is False


def test_multiple_triggers_preserve_all_rules_and_max_severity() -> None:
    result = evaluate_crisis(
        phq9_total=16,
        phq9_item9=2,
        gad7_total=15,
        text="Me quiero morir",
        manual_help_request=True,
    )
    assert result["risk_level"] == "CRITICAL"
    assert result["trigger_alert"] is True
    assert set(
        ["R-CRIT-001", "R-CRIT-002", "R-CRIT-003", "R-HIGH-002", "R-HIGH-003"]
    ).issubset(result["triggered_rules"])


def test_evaluation_is_strictly_deterministic() -> None:
    inputs = {
        "phq9_total": 15,
        "phq9_item9": 1,
        "gad7_total": 12,
        "text": "Dia dificil pero sin plan",
        "llm_suggested_level": "NONE",
    }
    assert evaluate_crisis(**inputs) == evaluate_crisis(**inputs)


@pytest.mark.parametrize(
    "invalid_kwargs",
    [
        {"phq9_total": -1},
        {"phq9_total": 28},
        {"phq9_item9": -1},
        {"phq9_item9": 4},
        {"gad7_total": -1},
        {"gad7_total": 22},
        {"phq9_total": True},
        {"manual_help_request": "yes"},
        {"llm_suggested_level": "UNKNOWN"},
        {"text": 123},
    ],
)
def test_invalid_inputs_raise_value_error(invalid_kwargs: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        evaluate_crisis(**invalid_kwargs)
