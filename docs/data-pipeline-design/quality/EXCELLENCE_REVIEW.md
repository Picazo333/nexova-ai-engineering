# EXCELLENCE REVIEW — 029

No hay UI. No hay `DESIGN-QA.md` ni lockup.

## IMPLEMENT

1. Visible. La sección Worked grain de `data/pipelines/PIPELINE_DESIGN.md` toma el ejemplo JSON del BRIEFING (`valencia`, `b2b-sales`, semana `2026-07-13`) y lo pone al lado de la columna y del `event_type` que lo alimenta. El diagrama Mermaid es requisito; esta tabla es la lectura extra.
2. Técnico. `tests/pipelines/test_pipeline_design.py` comprueba las secciones, la tabla exacta, los tres endpoints, el bloque Mermaid y que `services/telemetry/analysis.py`, el router y `GET /telemetry/report` no cambian respecto a `ffa52c4`. `evidence/pytest-design.txt`: 2 passed.

## REJECT

1. Implementar el flow de Prefect en esta parte. El enunciado pide el diseño antes del código de orquestación.
2. Añadir `total_cost_minor` al allowlist ahora. Ningún emisor puede rellenarlo: el esquema de `unit_cost_minor` dice que la columna de inventario no existe. Un campo vacío no produce el KPI y obliga a tocar el validador del catálogo.

## DEFER

El flow `backfill_weekly_office_program_performance`. El enunciado lo deja opcional en la parte 1. Queda nombrado en Prefect mapping, sin código.

## Límites

1. El costo de material sale 0 mientras `inbound_order_created` no traiga `total_cost_minor`. El log cuenta esos eventos como `missing_total_cost_minor`.
2. `telemetry_events` hoy puede guardar dos filas con el mismo `eventId`. El diseño deduplica en la transformación y deja la regla de ingesta para la parte de implementación.
3. La conexión real a Supabase no se abre. El bloque `nexova-postgres` no tiene valor en el repo.

## Revisión

No es aprobación del dueño. Estado: pendiente de orquestador. No es `READY_TO_SUBMIT`.
