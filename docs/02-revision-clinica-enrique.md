# Acta de Revisión y Validación Clínica — MENTA

> **ESTADO: PROPUESTA / PENDIENTE DE VALIDACIÓN CLÍNICA (Enrique Guillermo Laval Zaldívar)**
>
> Este documento es una **plantilla de trabajo** sin valor clínico definitivo ni firma vigente hasta ser revisado y aprobado formalmente. No incluir RUN, documentos de identidad, datos de contacto personales ni datos reales de pacientes.

## 1. Datos generales de la revisión

| Campo | Valor |
| --- | --- |
| Proyecto | MENTA (arquitectura híbrida con motor determinista de crisis) |
| Rama evaluada | `feat/menta-hybrid` |
| Versión de documentos | `0.1.0-draft` |
| Estado | `PROPUESTA / PENDIENTE DE VALIDACIÓN CLÍNICA` |
| Revisor clínico designado | Enrique Guillermo Laval Zaldívar |
| Fecha de revisión | `[POR COMPLETAR]` |
| Modalidad / instancia | `[POR COMPLETAR]` |
| Datos reales o PII involucrados | Ninguno (solo especificaciones y datos sintéticos) |

## 2. Documentos bajo revisión

- [ ] [`specs/schemas.md`](../specs/schemas.md) — Contratos iniciales: `initial_profile`, `daily_checkin` (PHQ-9/GAD-7), `spontaneous_event`, `consent_record`, `audit_log`.
- [ ] [`specs/crisis-rules.md`](../specs/crisis-rules.md) — Reglas deterministas de crisis, niveles de riesgo y prohibición de rebaja por LLM.
- [ ] [`tests/test_crisis_determinista.py`](../tests/test_crisis_determinista.py) — Pruebas unitarias de `evaluate_crisis`.

## 3. Lista de verificación clínica

### 3.1 Contratos de datos y minimización
- [ ] El perfil inicial (`initial_profile`) contiene únicamente información estrictamente necesaria y pseudonimizada (`subject_id`).
- [ ] Se confirma la exclusión de RUN, número de documento de identidad y datos sensibles innecesarios.
- [ ] Los ítems, rangos y cortes de `PHQ-9` (0–27) y `GAD-7` (0–21) en `daily_checkin` son adecuados para el caso de uso propuesto.
- [ ] El registro `spontaneous_event` cubre los tipos de evento relevantes fuera de los controles programados.
- [ ] El contrato `consent_record` refleja de forma suficiente la trazabilidad del consentimiento y su revocación.
- [ ] El contrato `audit_log` permite auditar decisiones de riesgo sin volcar contenido clínico excesivo ni PII.

### 3.2 Reglas deterministas y manejo de crisis
- [ ] Los niveles de riesgo (`NONE`, `LOW`, `MODERATE`, `HIGH`, `CRITICAL`) son clínicamente coherentes.
- [ ] El manejo del ítem 9 de PHQ-9 (`== 1` como `HIGH`, `>= 2` como `CRITICAL`) es adecuado o se ajusta según criterio clínico.
- [ ] Los umbrales de puntaje total de PHQ-9 y GAD-7 para `LOW`, `MODERATE` y `HIGH` están validados.
- [ ] El catálogo inicial de frases críticas de texto libre es suficiente y define claramente falsos positivos/negativos aceptables.
- [ ] Se confirma la **prohibición absoluta** de que un LLM rebaje, cancele o silencie una alerta generada por el motor determinista.
- [ ] Se define la conducta esperada cuando el LLM sugiere un nivel **más alto** que el motor determinista (escalamiento vs. solo registro para revisión).
- [ ] Se definen los mensajes de contención estáticos y los recursos de ayuda/derivación oficial vigentes `[VALIDAR NÚMEROS, CANALES Y HORARIOS OFICIALES]`.
- [ ] Se define la política de notificación (`ALERT_WEBHOOK_URL` / responsable humano / SLA) para eventos `HIGH` y `CRITICAL`.

### 3.3 Cobertura de pruebas
- [ ] Los escenarios cubiertos en `tests/test_crisis_determinista.py` representan adecuadamente los casos críticos esperados.
- [ ] Se identifican casos borde adicionales que deban incorporarse a la suite de pruebas antes de cualquier piloto.

## 4. Observaciones y cambios solicitados

| ID | Documento / Regla | Severidad (Alta/Media/Baja) | Observación clínica | Acción requerida | Responsable |
| --- | --- | --- | --- | --- | --- |
| OBS-01 | `[POR COMPLETAR]` | `[ ]` | `[POR COMPLETAR]` | `[POR COMPLETAR]` | `[POR COMPLETAR]` |
| OBS-02 | `[POR COMPLETAR]` | `[ ]` | `[POR COMPLETAR]` | `[POR COMPLETAR]` | `[POR COMPLETAR]` |
| OBS-03 | `[POR COMPLETAR]` | `[ ]` | `[POR COMPLETAR]` | `[POR COMPLETAR]` | `[POR COMPLETAR]` |

## 5. Decisión clínica

Marcar una única opción tras completar la revisión:

- [ ] **APROBADO** para avanzar a implementación controlada sin datos reales.
- [ ] **APROBADO CON OBSERVACIONES** (requiere incorporar los ajustes indicados antes de pasar a piloto).
- [ ] **REQUIERE CAMBIOS / NO APROBADO** (mantener en estado `PROPUESTA`).

**Resumen de la decisión y condiciones:**

`[POR COMPLETAR]`

## 6. Conformidad (sin datos personales sensibles)

> **No registrar RUN, cédula, teléfono, correo personal ni domicilio.**

- **Nombre:** Enrique Guillermo Laval Zaldívar
- **Rol:** Validador clínico designado
- **Fecha:** `[POR COMPLETAR]`
- **V°B° / Firma:** `[POR COMPLETAR]`
