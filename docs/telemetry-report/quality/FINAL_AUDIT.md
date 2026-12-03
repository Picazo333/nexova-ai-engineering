# FINAL AUDIT — 028 informe técnico de telemetría

Estado: `PENDIENTE_REVISION_ORQUESTADOR`.

No es `READY_TO_SUBMIT`. No hubo merge, ni push, ni PR, ni envío al LMS.

## Base

- Rama local: `feature/telemetry-report`
- Parte de: `feature/telemetry-storage` @ `df0f5988c03b0af75ca69ec453ab8603719a1859`
- Ese remoto no avanzó durante la ejecución
- PR: no abierto. El repo privado de destino no existe

## Conteo

| Estado | Filas |
| --- | --- |
| PASS | 17 (R01–R17) |
| FAIL | 0 |
| HITL | 5 (H01, H02, H04, H05 = HITL_MIGUEL; H03 = HITL_ENVIO_MIGUEL) |
| NO APLICA | 3 (N01, N02, N03) |

Required que cuentan: 17. 17/17. HITL no entra en el porcentaje.

## Suites

| Suite | Resultado |
| --- | --- |
| `services/api` `uv run pytest` con `NEXOVA_TEST_DATABASE_URL` | 201 passed |
| Tests nuevos `tests/test_telemetry_report.py` | 5 passed, incluidos en las 201 |
| Validador de `event-schemas.json` | 300 pass, 0 fail |
| Jest portal | No se re-corrió. `uis/portal` no cambia. |
| Jest backoffice | No se re-corrió. `uis/backoffice` no cambia. |
| Playwright portal | No se re-corrió. No hay cambio de UI. |
| Pytest de la raíz (`tests/`) | No se re-corrió. Esos tests no cambian. |

La base 027, en este directorio, era 196 passed. Las 5 pruebas nuevas son las del informe.

El check `rag-tests.yml` no se toca y no se vigiló. Ya falla en las ramas base por una ruta `tests/api` que no existe.

## Límites

1. Supabase no tiene las filas. H01 y H02 quedan en HITL_MIGUEL.
2. No hay dashboard ni `auth_failure_rate`.
3. La caché vive 60 segundos en el proceso y no se invalida con el `INSERT`.
4. El push y el PR esperan el repo privado. H05.
5. No se hizo push a `Picazo333/nexova-ai-engineering`.

## Autoría

No se añaden nombres de colaboradores. Los ficheros de origen conservan el texto de 4Geeks. Los commits de esta rama los firma el agente de la sesión.
