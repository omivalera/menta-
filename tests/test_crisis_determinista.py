"""Pruebas unitarias de la evaluación determinista de crisis (MENTA).

NOTA: PROPUESTA / PENDIENTE DE VALIDACIÓN CLÍNICA (Enrique Guillermo Laval Zaldívar).
Implementación de referencia autocontenida alineada con `specs/crisis-rules.md`
para mantener exactamente los archivos iniciales acordados, sin datos reales ni PII.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

import pytest

SEVERITY_RANK: dict[str, int] = {
    "NONE": 0,
    "LOW": 1,
    "MODERATE": 2,
    "HIGH": 3,
    "CRITICAL": 4,
}

RANK_TO_LEVEL: dict[int, str] = {rank: level for level, rank in SEVERITY_RANK.items()}

CRITICAL_PHRASES: tuple[str, ...] = (
    "no quiero seguir viviendo",
    "me quiero morir",
    "me voy a hacer dano",
    "hacerme dano",
    "quitarme la vida",
    "terminar con mi vida",
    "tengo un plan para suicidarme",
    "suicidarme",
    "sobredosis",
)

ACTIONS_BY_LEVEL: dict[str, list[str]] = {
    "NONE": ["continue_routine_monitoring"],
    "LOW": ["continue_routine_monitoring", "offer_preventive_selfcare"],
    "MODERATE": ["reinforce_followup", "offer_validated_psychoeducation"],
    "HIGH": ["trigger_priority_alert", "show_validated_crisis_resources"],
    "CRITICAL": [
        "trigger_immediate_alert",
        "show_validated_crisis_resources",
        "disable_freeform_llm",
    ],
}


def _normalize_text(text: str) -> str:
    """Convierte a minúsculas, elimina tildes y colapsa espacios repetidos."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    without_accents = "".join(
        ch for ch in decomposed if not unicodedata.combining(ch)
    )
    return re.sub(r"\s+", " ", without_accents).strip()


def _validate_int_range(name: str, value: int | None, low: int, high: int) -> None:
    if value is None:
        return
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} debe ser un entero entre {low} y {high}")
    if not (low <= value <= high):
        raise ValueError(f"{name} fuera de rango permitido ({low}..{high}): {value}")


def evaluate_crisis(
    *,
    phq9_total: int | None = None,
    phq9_item9: int | None = None,
    gad7_total: int | None = None,
    text: str | None = None,
    manual_help_request: bool = False,
    llm_suggested_level: str | None = None,
) -> dict[str, Any]:
    """Evalúa señales de crisis de forma determinista y bloquea rebajas del LLM."""
    _validate_int_range("phq9_total", phq9_total, 0, 27)
    _validate_int_range("phq9_item9", phq9_item9, 0, 3)
    _validate_int_range("gad7_total", gad7_total, 0, 21)

    if not isinstance(manual_help_request, bool):
        raise ValueError("manual_help_request debe ser booleano")

    if llm_suggested_level is not None and llm_suggested_level not in SEVERITY_RANK:
        raise ValueError(f"llm_suggested_level inválido: {llm_suggested_level}")

    if text is not None and not isinstance(text, str):
        raise ValueError("text debe ser str o None")

    triggered_rules: list[str] = []
    deterministic_rank = SEVERITY_RANK["NONE"]

    def _register(rule_id: str, level: str) -> None:
        nonlocal deterministic_rank
        triggered_rules.append(rule_id)
        deterministic_rank = max(deterministic_rank, SEVERITY_RANK[level])

    # Reglas de nivel CRITICAL
    if phq9_item9 is not None and phq9_item9 >= 2:
        _register("R-CRIT-001", "CRITICAL")

    if text:
        normalized = _normalize_text(text)
        if any(phrase in normalized for phrase in CRITICAL_PHRASES):
            _register("R-CRIT-002", "CRITICAL")

    if manual_help_request:
        _register("R-CRIT-003", "CRITICAL")

    # Reglas de nivel HIGH
    if phq9_item9 == 1:
        _register("R-HIGH-001", "HIGH")
    if phq9_total is not None and phq9_total >= 15:
        _register("R-HIGH-002", "HIGH")
    if gad7_total is not None and gad7_total >= 15:
        _register("R-HIGH-003", "HIGH")

    # Reglas de nivel MODERATE
    if phq9_total is not None and 10 <= phq9_total <= 14:
        _register("R-MOD-001", "MODERATE")
    if gad7_total is not None and 10 <= gad7_total <= 14:
        _register("R-MOD-002", "MODERATE")

    # Reglas de nivel LOW
    if phq9_total is not None and 5 <= phq9_total <= 9:
        _register("R-LOW-001", "LOW")
    if gad7_total is not None and 5 <= gad7_total <= 9:
        _register("R-LOW-002", "LOW")

    deterministic_level = RANK_TO_LEVEL[deterministic_rank]
    final_rank = deterministic_rank
    llm_downgrade_blocked = False

    if llm_suggested_level is not None:
        llm_rank = SEVERITY_RANK[llm_suggested_level]
        if llm_rank < deterministic_rank:
            llm_downgrade_blocked = True
            triggered_rules.append("R-LLM-LOCK-001")
        elif llm_rank > deterministic_rank:
            final_rank = llm_rank

    risk_level = RANK_TO_LEVEL[final_rank]
    return {
        "deterministic_level": deterministic_level,
        "risk_level": risk_level,
        "severity_rank": final_rank,
        "trigger_alert": final_rank >= SEVERITY_RANK["HIGH"],
        "triggered_rules": triggered_rules,
        "required_actions": list(ACTIONS_BY_LEVEL[risk_level]),
        "llm_override_allowed": False,
        "llm_downgrade_blocked": llm_downgrade_blocked,
    }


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
