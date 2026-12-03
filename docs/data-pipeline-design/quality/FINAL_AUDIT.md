# FINAL AUDIT — 029 diseño del pipeline de desempeño

Estado: `PENDIENTE_REVISION_ORQUESTADOR`.

No es `READY_TO_SUBMIT`. No hubo merge ni envío al LMS.

## Base

- Rama: `feature/data-pipeline-design`
- Parte de: `feature/telemetry-report` @ `ffa52c4839dd15c7503068d73e0e2db347f5a334`
- Entregable: `data/pipelines/PIPELINE_DESIGN.md`
- Commit del diseño: `c24942278bd598024358e6ee52e43cd24ad0d932`
- Mensaje: `feat: add business performance pipeline design document`

## Conteo

| Estado | Filas |
| --- | --- |
| PASS | 29 (R01–R29) |
| FAIL | 0 |
| HITL | 1 (H01 = HITL_ENVIO_MIGUEL) |
| NO APLICA | 2 (N01, N02) |

Required que cuentan: 29. 29/29. HITL no entra en el porcentaje.

## Qué quedó escrito

El diseño cubre el estado real de la telemetría de 025–028, la brecha del reporte semanal de Laura y Elena, extracción desde `telemetry_events`, transformación al grano semanal, carga por upsert en `reporting.weekly_office_program_performance`, el log `reporting.pipeline_runs`, el mapeo a un flow y tres tasks de Prefect, y los tres endpoints de `services/reporting/`. Las diez preguntas de diseño están respondidas con el vocabulario de Nexova.

## Suites

| Suite | Resultado |
| --- | --- |
| `python3 -m pytest tests/pipelines/test_pipeline_design.py` | 2 passed |
| `services/api` pytest | No se re-corrió. `services/telemetry/analysis.py` y `GET /telemetry/report` no cambian. |
| Jest y Playwright | No se re-corrieron. No hay cambio de UI. |

## Límites

1. No hay código de orquestación ni migración aplicada.
2. `total_cost_minor` está especificado y no está en el allowlist. Sin esa propiedad el KPI de costo no tiene de dónde sumar, y el log lo cuenta como salto.
3. Supabase no se consulta. El bloque de Prefect no lleva secreto.
4. H01 queda para Miguel: compartir la URL con el tech lead o enviarla al LMS.

## Checklist de entrega para Miguel

1. Revisar este audit y el PR.
2. Compartir la URL del PR o del archivo con el tech lead, o enviarla al LMS, si corresponde. H01.
3. No hay merge en esta sesión.

## Autoría

No se añaden nombres de colaboradores. Los ficheros de `source/` conservan el texto de 4Geeks y los SHA256 de `PROVENANCE.json`.
