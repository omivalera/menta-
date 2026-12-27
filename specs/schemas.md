# Contratos de Datos Iniciales (Schemas) — MENTA

> **ESTADO: PROPUESTA / PENDIENTE DE VALIDACIÓN CLÍNICA (Enrique Guillermo Laval Zaldívar)**
>
> Estos contratos son definiciones iniciales para la rama `feat/menta-hybrid` (costo `$0`). No contienen ni deben contener datos reales de pacientes, secretos, RUN ni números o imágenes de documentos de identidad.

## Convenciones transversales

- **Identificador de sujeto (`subject_id`):** UUID v4 pseudonimizado. Nunca derivarlo de RUN, correo electrónico ni documento de identidad.
- **Marcas temporales:** ISO-8601 en UTC (ejemplo: `2026-12-27T18:00:00Z`).
- **Versionado:** Campo obligatorio `schema_version` (formato SemVer, inicial `0.1.0-draft`).
- **Prohibición de PII directa:** Prohibido incluir RUN, número de documento de identidad, dirección postal, credenciales o llaves de API en cualquiera de estos objetos.
- **Evaluación de crisis:** Todo evento con carga clínica (`daily_checkin`, `spontaneous_event`) referencia el resultado del motor determinista (`specs/crisis-rules.md`). El LLM nunca puede rebajar dicho resultado.

---

## 1. `initial_profile`

Perfil basal pseudonimizado creado al iniciar el acompañamiento.

| Campo | Tipo | Requerido | Restricciones / Descripción |
| --- | --- | --- | --- |
| `schema_version` | `string` | Sí | SemVer (`"0.1.0-draft"`) |
| `subject_id` | `string` (UUID) | Sí | Identificador pseudonimizado; nunca RUN |
| `created_at` | `string` (ISO-8601) | Sí | Fecha de creación en UTC |
| `locale` | `string` | Sí | Ej.: `"es-CL"` |
| `timezone` | `string` | Sí | Zona horaria IANA (ej.: `"America/Santiago"`) |
| `preferred_checkin_window` | `object` | No | `{ "start_hour": 0..23, "end_hour": 0..23 }` |
| `age_range` | `string` (enum) | No | Rango no identificante (ej.: `"18-24"`, `"25-34"`, `"35-44"`, `"45-54"`, `"55+"`, `"unspecified"`) |
| `support_network_configured` | `boolean` | Sí | Indica si existe red de apoyo configurada externamente, sin almacenar PII en este contrato |
| `baseline_phq9_total` | `integer` | No | Rango `0..27` |
| `baseline_gad7_total` | `integer` | No | Rango `0..21` |
| `emergency_protocol_ack` | `boolean` | Sí | Confirma visualización de instrucciones de emergencia |

```json
{
  "schema_version": "0.1.0-draft",
  "subject_id": "00000000-0000-4000-8000-000000000001",
  "created_at": "2026-12-27T18:00:00Z",
  "locale": "es-CL",
  "timezone": "America/Santiago",
  "preferred_checkin_window": { "start_hour": 19, "end_hour": 21 },
  "age_range": "unspecified",
  "support_network_configured": false,
  "baseline_phq9_total": null,
  "baseline_gad7_total": null,
  "emergency_protocol_ack": true
}
```

---

## 2. `daily_checkin` (PHQ-9 / GAD-7)

Registro estructurado diario/periódico con escalas psicométricas estándar **PHQ-9** y **GAD-7**, más evaluación determinista obligatoria.

| Campo | Tipo | Requerido | Restricciones / Descripción |
| --- | --- | --- | --- |
| `schema_version` | `string` | Sí | SemVer (`"0.1.0-draft"`) |
| `checkin_id` | `string` (UUID) | Sí | Identificador único del check-in |
| `subject_id` | `string` (UUID) | Sí | Identificador pseudonimizado |
| `recorded_at` | `string` (ISO-8601) | Sí | Fecha y hora UTC de registro |
| `phq9` | `object` | Sí | Bloque PHQ-9 (ver subtabla) |
| `gad7` | `object` | Sí | Bloque GAD-7 (ver subtabla) |
| `sleep_hours` | `number` | No | Rango `0..24` |
| `mood_self_report` | `integer` | No | Escala simple `1..5` (pendiente de validación clínica) |
| `free_text` | `string \| null` | No | Texto libre breve para evaluación de señales de crisis (no volcar crudo al `audit_log`) |
| `crisis_evaluation` | `object` | Sí | Salida inmutable del motor determinista (`evaluate_crisis`) |

### Subestructura `phq9`
| Campo | Tipo | Requerido | Restricciones |
| --- | --- | --- | --- |
| `items` | `integer[9]` | Sí | Exactamente 9 ítems (`q1..q9`), cada uno en `0..3` |
| `total_score` | `integer` | Sí | Suma exacta de `items` (`0..27`) |
| `item9_score` | `integer` | Sí | Igual a `items[8]` (`0..3`); regla crítica independiente del total |
| `severity_band` | `string` (enum) | Sí | `minimal` (0–4), `mild` (5–9), `moderate` (10–14), `moderately_severe` (15–19), `severe` (20–27) |

### Subestructura `gad7`
| Campo | Tipo | Requerido | Restricciones |
| --- | --- | --- | --- |
| `items` | `integer[7]` | Sí | Exactamente 7 ítems (`q1..q7`), cada uno en `0..3` |
| `total_score` | `integer` | Sí | Suma exacta de `items` (`0..21`) |
| `severity_band` | `string` (enum) | Sí | `minimal` (0–4), `mild` (5–9), `moderate` (10–14), `severe` (15–21) |

```json
{
  "schema_version": "0.1.0-draft",
  "checkin_id": "00000000-0000-4000-8000-000000000101",
  "subject_id": "00000000-0000-4000-8000-000000000001",
  "recorded_at": "2026-12-27T18:10:00Z",
  "phq9": {
    "items": [0, 1, 0, 1, 0, 0, 0, 0, 0],
    "total_score": 2,
    "item9_score": 0,
    "severity_band": "minimal"
  },
  "gad7": {
    "items": [1, 0, 1, 0, 0, 0, 1],
    "total_score": 3,
    "severity_band": "minimal"
  },
  "sleep_hours": 7.5,
  "mood_self_report": 4,
  "free_text": null,
  "crisis_evaluation": {
    "risk_level": "NONE",
    "severity_rank": 0,
    "trigger_alert": false,
    "triggered_rules": [],
    "llm_override_allowed": false,
    "llm_downgrade_blocked": false
  }
}
```

---

## 3. `spontaneous_event`

Evento iniciado fuera de la ventana del check-in diario (mensaje libre, episodio agudo reportado o solicitud manual de ayuda).

| Campo | Tipo | Requerido | Restricciones / Descripción |
| --- | --- | --- | --- |
| `schema_version` | `string` | Sí | SemVer (`"0.1.0-draft"`) |
| `event_id` | `string` (UUID) | Sí | Identificador único del evento |
| `subject_id` | `string` (UUID) | Sí | Identificador pseudonimizado |
| `occurred_at` | `string` (ISO-8601) | Sí | Fecha y hora UTC del evento |
| `event_type` | `string` (enum) | Sí | `free_text_message` \| `distress_signal` \| `panic_episode` \| `manual_help_request` |
| `channel` | `string` (enum) | Sí | `app` \| `web` \| `cli_test` \| `other` |
| `text_payload` | `string \| null` | No | Texto para evaluación determinista de riesgo; no persistir en `audit_log` |
| `manual_help_request` | `boolean` | Sí | `true` si la persona activó explícitamente solicitud de ayuda urgente |
| `crisis_evaluation` | `object` | Sí | Salida inmutable del motor determinista (`evaluate_crisis`) |

```json
{
  "schema_version": "0.1.0-draft",
  "event_id": "00000000-0000-4000-8000-000000000201",
  "subject_id": "00000000-0000-4000-8000-000000000001",
  "occurred_at": "2026-12-27T18:20:00Z",
  "event_type": "manual_help_request",
  "channel": "cli_test",
  "text_payload": null,
  "manual_help_request": true,
  "crisis_evaluation": {
    "risk_level": "CRITICAL",
    "severity_rank": 4,
    "trigger_alert": true,
    "triggered_rules": ["R-CRIT-003"],
    "llm_override_allowed": false,
    "llm_downgrade_blocked": false
  }
}
```

---

## 4. `consent_record`

Registro auditable de otorgamiento o revocación de consentimiento informado, sin documentos de identidad ni RUN.

| Campo | Tipo | Requerido | Restricciones / Descripción |
| --- | --- | --- | --- |
| `schema_version` | `string` | Sí | SemVer (`"0.1.0-draft"`) |
| `consent_id` | `string` (UUID) | Sí | Identificador único del registro |
| `subject_id` | `string` (UUID) | Sí | Identificador pseudonimizado |
| `consent_version` | `string` | Sí | Versión del texto de consentimiento informado |
| `scopes` | `string[]` | Sí | Subconjunto de: `checkin_storage`, `llm_supportive_draft`, `alert_notification`, `synthetic_testing` |
| `granted` | `boolean` | Sí | `true` si el consentimiento está vigente |
| `granted_at` | `string` (ISO-8601) | Sí | Fecha/hora UTC de otorgamiento |
| `revoked_at` | `string \| null` | Sí | Fecha/hora UTC de revocación o `null` |
| `channel` | `string` (enum) | Sí | `app` \| `web` \| `assisted_onboarding` |

```json
{
  "schema_version": "0.1.0-draft",
  "consent_id": "00000000-0000-4000-8000-000000000301",
  "subject_id": "00000000-0000-4000-8000-000000000001",
  "consent_version": "0.1.0-draft",
  "scopes": ["checkin_storage", "alert_notification"],
  "granted": true,
  "granted_at": "2026-12-27T18:00:00Z",
  "revoked_at": null,
  "channel": "web"
}
```

---

## 5. `audit_log`

Registro *append-only* (solo inserción) para trazabilidad técnica y clínica de evaluaciones, alertas y bloqueos de rebaja del LLM. **No debe incluir texto libre crudo, secretos ni PII.**

| Campo | Tipo | Requerido | Restricciones / Descripción |
| --- | --- | --- | --- |
| `schema_version` | `string` | Sí | SemVer (`"0.1.0-draft"`) |
| `audit_id` | `string` (UUID) | Sí | Identificador único e inmutable |
| `event_timestamp` | `string` (ISO-8601) | Sí | Fecha/hora UTC |
| `actor_type` | `string` (enum) | Sí | `deterministic_engine` \| `llm_assistant` \| `clinician` \| `system` \| `user` |
| `action` | `string` (enum) | Sí | `crisis_evaluated` \| `alert_triggered` \| `llm_downgrade_blocked` \| `consent_updated` \| `schema_validation_failed` |
| `resource_type` | `string` (enum) | Sí | `initial_profile` \| `daily_checkin` \| `spontaneous_event` \| `consent_record` |
| `resource_id` | `string` (UUID) | Sí | ID del recurso evaluado |
| `deterministic_level` | `string \| null` | No | `NONE` \| `LOW` \| `MODERATE` \| `HIGH` \| `CRITICAL` |
| `llm_suggested_level` | `string \| null` | No | Nivel propuesto por LLM, si existió |
| `final_level` | `string \| null` | No | Nivel efectivo tras aplicar bloqueo anti-rebaja |
| `downgrade_blocked` | `boolean` | Sí | `true` si se bloqueó un intento del LLM de rebajar la alerta |
| `triggered_rules` | `string[]` | Sí | Lista de IDs de reglas (`specs/crisis-rules.md`) |
| `metadata_redacted` | `object` | No | Metadatos técnicos mínimos sin texto clínico crudo ni PII |

```json
{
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
  "downgrade_blocked": true,
  "triggered_rules": ["R-CRIT-003", "R-LLM-LOCK-001"],
  "metadata_redacted": {
    "text_length": 0,
    "llm_override_allowed": false
  }
}
```
