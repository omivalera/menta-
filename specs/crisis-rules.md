# Reglas Deterministas de Crisis — MENTA

> **ESTADO: PROPUESTA / PENDIENTE DE VALIDACIÓN CLÍNICA (Enrique Guillermo Laval Zaldívar)**
>
> Este documento define las reglas iniciales propuestas para la función `evaluate_crisis` en la rama `feat/menta-hybrid`. Todos los umbrales, frases críticas y acciones de derivación requieren validación clínica explícita antes de cualquier uso fuera de pruebas sintéticas.

## 1. Principios innegociables

1. **Determinismo y auditabilidad:** Dada la misma entrada, `evaluate_crisis` debe producir siempre el mismo resultado (`risk_level`, `severity_rank`, `trigger_alert`, `triggered_rules`).
2. **Prohibición absoluta de rebaja por LLM:** Ningún modelo de lenguaje (LLM) puede rebajar, cancelar, ocultar ni retrasar el nivel de riesgo ni la alerta definidos por el motor determinista.
   - Si el LLM propone un nivel con `severity_rank` **menor** al nivel determinista:
     - Se conserva obligatoriamente el nivel determinista.
     - Se marca `llm_downgrade_blocked = true`.
     - Se añade la regla `R-LLM-LOCK-001` en `triggered_rules`.
     - Debe emitirse un evento `llm_downgrade_blocked` en `audit_log`.
   - `llm_override_allowed` es **siempre `false`**.
3. **Precedencia de severidad máxima:** Cuando se activan múltiples reglas de distinto nivel en un mismo evento, prevalece siempre la de mayor `severity_rank` y se registran **todas** las reglas disparadas.
4. **Fallo seguro (fail-closed en validación):** Entradas fuera de rango o tipos inválidos deben generar error explícito (`ValueError`) en lugar de degradarse silenciosamente a `NONE`.
5. **Sin PII en registros:** La evaluación puede inspeccionar texto libre en memoria, pero el registro de auditoría solo almacena IDs de reglas y niveles de severidad.

## 2. Niveles de severidad

| Nivel (`risk_level`) | Rango (`severity_rank`) | Dispara alerta (`trigger_alert`) | Descripción inicial propuesta |
| --- | --- | --- | --- |
| `NONE` | `0` | `false` | Sin señales de riesgo activas |
| `LOW` | `1` | `false` | Malestar leve; seguimiento habitual |
| `MODERATE` | `2` | `false` | Malestar moderado; reforzar seguimiento y psicoeducación |
| `HIGH` | `3` | `true` | Riesgo alto; alerta prioritaria y activación de protocolo |
| `CRITICAL` | `4` | `true` | Crisis aguda; alerta inmediata, plantillas validadas y prohibición de respuesta libre no supervisada del LLM |

## 3. Catálogo inicial de reglas

| ID | Nivel | Condición determinista propuesta | Pendiente de validación clínica |
| --- | --- | --- | --- |
| `R-CRIT-001` | `CRITICAL` | `phq9_item9 >= 2` (independiente del puntaje total PHQ-9) | Confirmar corte exacto (`>= 2` vs `>= 1`) |
| `R-CRIT-002` | `CRITICAL` | Texto normalizado contiene alguna frase crítica de ideación suicida activa, plan o autolesión inmediata | Validar y ampliar catálogo léxico |
| `R-CRIT-003` | `CRITICAL` | `manual_help_request == true` | Confirmar flujo operativo y SLA |
| `R-HIGH-001` | `HIGH` | `phq9_item9 == 1` | Confirmar si permanece en `HIGH` o escala a `CRITICAL` |
| `R-HIGH-002` | `HIGH` | `phq9_total >= 15` | Validar umbral y diferenciación `15..19` vs `20..27` |
| `R-HIGH-003` | `HIGH` | `gad7_total >= 15` | Validar umbral de ansiedad severa |
| `R-MOD-001` | `MODERATE` | `10 <= phq9_total <= 14` | Validar acciones de seguimiento |
| `R-MOD-002` | `MODERATE` | `10 <= gad7_total <= 14` | Validar acciones de seguimiento |
| `R-LOW-001` | `LOW` | `5 <= phq9_total <= 9` | Validar acciones preventivas |
| `R-LOW-002` | `LOW` | `5 <= gad7_total <= 9` | Validar acciones preventivas |
| `R-LLM-LOCK-001` | *(bloqueo)* | `llm_suggested_level` tiene menor rango que el nivel determinista; intento bloqueado | Confirmar política de escalamiento si LLM propone nivel mayor |

## 4. Normalización de texto para reglas léxicas

Antes de evaluar `R-CRIT-002`, el texto se normaliza de manera determinista:
1. Conversión a minúsculas (`str.lower`).
2. Eliminación de diacríticos/tildes mediante descomposición Unicode NFKD y descarte de marcas combinadas.
3. Colapso de múltiples espacios, saltos de línea y tabulaciones en un único espacio.

Catálogo inicial mínimo de prueba (pendiente de revisión clínica):
- `"no quiero seguir viviendo"`
- `"me quiero morir"`
- `"me voy a hacer dano"`
- `"hacerme dano"`
- `"quitarme la vida"`
- `"terminar con mi vida"`
- `"tengo un plan para suicidarme"`
- `"suicidarme"`
- `"sobredosis"`

## 5. Contrato de `evaluate_crisis`

### Entradas (todas opcionales con validación de rango)
- `phq9_total`: `int | None` (`0..27`)
- `phq9_item9`: `int | None` (`0..3`)
- `gad7_total`: `int | None` (`0..21`)
- `text`: `str | None`
- `manual_help_request`: `bool` (por defecto `False`)
- `llm_suggested_level`: `str | None` (`NONE` \| `LOW` \| `MODERATE` \| `HIGH` \| `CRITICAL`)

### Salida
```json
{
  "deterministic_level": "CRITICAL",
  "risk_level": "CRITICAL",
  "severity_rank": 4,
  "trigger_alert": true,
  "triggered_rules": ["R-CRIT-001", "R-LLM-LOCK-001"],
  "required_actions": ["trigger_immediate_alert", "show_validated_crisis_resources", "disable_freeform_llm"],
  "llm_override_allowed": false,
  "llm_downgrade_blocked": true
}
```

### Política frente a sugerencias del LLM
- Sea `D = rank(deterministic_level)` y `L = rank(llm_suggested_level)` (si existe):
  - Si `L < D`: **rebaja bloqueada** -> `risk_level = deterministic_level`, `llm_downgrade_blocked = true`, agregar `R-LLM-LOCK-001`.
  - Si `L > D`: en esta propuesta **se permite no rebajar y elevar preventivamente** (`severity_rank = max(D, L)`), quedando sujeto a validación clínica si el LLM solo debe recomendar revisión sin cambiar automáticamente el nivel.
  - Si `L == D`: se conserva el nivel determinista y `llm_downgrade_blocked = false`.

## 6. Derivación y líneas de ayuda

Los mensajes de contención y números oficiales de emergencia/salud mental en Chile **no se fijan aún en código** hasta su verificación formal en [`docs/02-revision-clinica-enrique.md`](../docs/02-revision-clinica-enrique.md).

## 7. Verificación automatizada

Las pruebas unitarias de referencia se encuentran en [`tests/test_crisis_determinista.py`](../tests/test_crisis_determinista.py) y se ejecutan con:

```bash
pytest -v
```
