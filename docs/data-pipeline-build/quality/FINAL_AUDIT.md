# FINAL AUDIT — 030 pipeline de desempeño

Estado: `PENDIENTE_REVISION_ORQUESTADOR`.

No es `READY_TO_SUBMIT`. No hubo merge ni envío al LMS.

## Base

- Rama: `feature/data-pipeline-build`
- Commit de implementación: `ca895dd718d27c854c580a8981aeafdaf292dc7c`
- Parte de: `feature/data-pipeline-design` @ `bc6c9022b8cb7a905592c3f9b116810bdab275e6`
- Comando: `python data/pipelines/pipeline.py`
- Postgres: 16 local, esquema `telemetry_events` del repo y `services/reporting/sql/001_reporting.sql`

## Conteo

| Estado | Filas |
| --- | --- |
| PASS | 20 (R01–R20) |
| FAIL | 0 |
| HITL_ENVIO_MIGUEL | 1 (H01) |
| BLOCKED_HITL | 1 (H02) |
| NO APLICA | 1 (N01) |

Required que cuentan: 20. 20/20. H01 y H02 no entran en el porcentaje.

## Qué quedó escrito

Flow `weekly_office_program_performance` en `data/pipelines/weekly_office_program.py`. Transformación en `data/process/weekly_office_program.py`. Entrada `data/pipelines/pipeline.py`. Migración `services/reporting/sql/001_reporting.sql`. Endpoints en `services/reporting/router.py`, montados desde `services/api/app/main.py`.

Corrida local del 2026-11-13, ventana `2026-11-02` a `2026-11-16`, `records_read` 16, `records_loaded` 4. Valencia `b2b-sales` semana `2026-11-09`: costo 1240.50 EUR, 1 kit, 2 escaseces, 1 variación. La segunda corrida dejó las mismas 4 filas.

## Suites

| Suite | Resultado |
| --- | --- |
| `pytest tests/pipelines/test_weekly_office_program.py tests/pipelines/test_reporting_api.py` | 17 passed |
| `services/api` pytest completo | No se re-corrió. `analysis.py` y `GET /telemetry/report` no cambian. |
| Jest y Playwright | No se re-corrieron. No hay UI. |

## Límites

1. H02: no se ejecutó contra Supabase. No se leyeron credenciales.
2. `total_cost_minor` no está en el validador de captura. El KPI de costo usa el tag cuando ya está en la fila.
3. Prefect abre un servidor efímero en el proceso hijo. `sitecustomize.py` ajusta `fastapi.Body` para ese arranque.

## Checklist de entrega para Miguel

1. Revisar este audit y el PR.
2. Compartir la URL del PR con el tech lead, o enviarla al LMS, si corresponde. H01.
3. Si el criterio de Supabase se confirma, aplicar `001_reporting.sql` en el proyecto Supabase que ya usa Nexova y correr el flow con el bloque `nexova-postgres`. H02. No crear otro proyecto.
4. No hay merge en esta sesión.

## Autoría

No se añaden nombres de colaboradores. Los ficheros de `source/` conservan el texto de 4Geeks y los SHA256 de `PROVENANCE.json`.
