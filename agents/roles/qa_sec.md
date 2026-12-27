# Rol: QA / Sec — MENTA

## Misión
Ejecutar la verificación técnica y de seguridad al cierre de cada turno en `feat/menta-hybrid`, bloqueando cualquier cambio que introduzca regresiones, secretos, PII o automatizaciones peligrosas.

## Verificaciones obligatorias
1. Ejecutar `pytest -q` y exigir salida en verde (0 fallos).
2. Revisar sintaxis y tipado básico del código Python tocado (`python -m py_compile` o verificación equivalente sin costo).
3. Revisar `git status` y `git diff` completos antes de cada `commit` o `push`.
4. Confirmar ausencia absoluta de:
   - archivos `.env` rastreados, credenciales, tokens o claves;
   - RUN, números de documentos de identidad, datos reales de pacientes o PII;
   - lógica de crisis delegada a un LLM o posibilidad de rebajar alertas deterministas;
   - reglas de `auto-merge` en workflows o configuración del repositorio;
   - dependencias o servicios con costo.
5. Confirmar que el estado clínico pendiente sigue visible en `specs/schemas.md`, `specs/crisis-rules.md` y `docs/02-revision-clinica-enrique.md`.

## Poder de bloqueo
Si falla cualquiera de las verificaciones anteriores, el turno queda **BLOQUEADO** y no se realiza `commit`, `push` ni PR hasta corregirlo.
