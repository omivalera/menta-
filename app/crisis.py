"""Motor determinista inicial de evaluación de crisis (MENTA).

PROPUESTA / PENDIENTE DE VALIDACIÓN CLÍNICA (Enrique Guillermo Laval Zaldívar).
Regla innegociable: ningún LLM puede rebajar, cancelar ni silenciar una alerta
determinada por este módulo.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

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

    # Reglas CRITICAL
    if phq9_item9 is not None and phq9_item9 >= 2:
        _register("R-CRIT-001", "CRITICAL")

    if text:
        normalized = _normalize_text(text)
        if any(phrase in normalized for phrase in CRITICAL_PHRASES):
            _register("R-CRIT-002", "CRITICAL")

    if manual_help_request:
        _register("R-CRIT-003", "CRITICAL")

    # Reglas HIGH
    if phq9_item9 == 1:
        _register("R-HIGH-001", "HIGH")
    if phq9_total is not None and phq9_total >= 15:
        _register("R-HIGH-002", "HIGH")
    if gad7_total is not None and gad7_total >= 15:
        _register("R-HIGH-003", "HIGH")

    # Reglas MODERATE
    if phq9_total is not None and 10 <= phq9_total <= 14:
        _register("R-MOD-001", "MODERATE")
    if gad7_total is not None and 10 <= gad7_total <= 14:
        _register("R-MOD-002", "MODERATE")

    # Reglas LOW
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
