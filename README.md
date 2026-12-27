# MENTA

Repositorio base limpio de **MENTA** para el diseño y validación de un prototipo híbrido de acompañamiento y seguimiento en salud mental, combinando reglas clínicas deterministas con apoyo generativo estrictamente acotado.

> **Rama de trabajo activa:** `feat/menta-hybrid`
> **Estado clínico:** Los contratos y reglas clínicas están marcados como **PROPUESTA / PENDIENTE DE VALIDACIÓN CLÍNICA (Enrique Guillermo Laval Zaldívar)**.
> **Política de repositorio:** No realizar `push` ni `merge` directo a `main`.

## Principios obligatorios

1. **Costo $0:** El diseño, las pruebas y la ejecución local deben operar sin servicios pagos obligatorios (uso de herramientas locales, código abierto y, cuando aplique, capas gratuitas).
2. **Lógica determinista en crisis:** La detección, clasificación de severidad y activación de alertas de crisis se ejecutan exclusivamente mediante reglas deterministas auditables (`evaluate_crisis`). **Un modelo LLM nunca puede rebajar, cancelar ni silenciar una alerta determinista.**
3. **Privacidad y cero PII en el repositorio:** No se almacenan datos reales de pacientes, secretos, credenciales, RUN ni números o copias de documentos de identidad. Todos los identificadores de ejemplo son sintéticos y pseudonimizados.
4. **Validación clínica previa:** Ninguna regla de crisis, umbral psicométrico ni esquema de datos se considera definitivo hasta su aprobación formal por Enrique Guillermo Laval Zaldívar.

## Estructura del repositorio

```text
.
├── .env.example
├── .gitignore
├── README.md
├── docs/
│   └── 02-revision-clinica-enrique.md
├── specs/
│   ├── crisis-rules.md
│   └── schemas.md
└── tests/
    └── test_crisis_determinista.py
```

| Archivo | Propósito | Estado |
| --- | --- | --- |
| `.gitignore` | Bloquea `.env`, secretos, datos/CSV/DB y cachés de Python/Node (conserva `!.env.example`) | Activo |
| `.env.example` | Plantilla de variables sin valores sensibles (`APP_ENV`, `DATABASE_URL`, `GEMINI_API_KEY`, `ALERT_WEBHOOK_URL`) | Activo |
| `docs/02-revision-clinica-enrique.md` | Plantilla de acta de validación clínica sin datos personales | PROPUESTA / PENDIENTE DE VALIDACIÓN CLÍNICA |
| `specs/schemas.md` | Contratos iniciales de datos (`initial_profile`, `daily_checkin` PHQ-9/GAD-7, `spontaneous_event`, `consent_record`, `audit_log`) | PROPUESTA / PENDIENTE DE VALIDACIÓN CLÍNICA |
| `specs/crisis-rules.md` | Reglas deterministas de crisis y prohibición de rebaja por LLM | PROPUESTA / PENDIENTE DE VALIDACIÓN CLÍNICA |
| `tests/test_crisis_determinista.py` | Pruebas unitarias de `evaluate_crisis` con `pytest` | Base inicial |

## Ejecución de pruebas

No requiere credenciales ni servicios externos (costo `$0`):

```bash
pytest -v
```

## Configuración local

Copia `.env.example` a `.env` solo si necesitas probar variables locales. Nunca subas `.env`, claves reales, bases de datos locales ni datos reales de personas al control de versiones.
