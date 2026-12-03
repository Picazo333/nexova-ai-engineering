# Justificación — 028 informe técnico de telemetría

| ID | Estado | Evidencia |
| --- | --- | --- |
| R01 | PASS | `services/telemetry/analysis.py`: `events_per_day`, `error_rate_by_type`, `latency_by_day`. Cada una carga y agrega por su cuenta. |
| R02 | PASS | `load_events` hace el SQL. Después, en cada función: `dropna` o extracción de `tags`, `_convert_timestamp`, `groupby`, `.agg`, `reset_index`. |
| R03 | PASS | `_convert_timestamp` usa `pd.to_datetime(..., utc=True)` y solo entonces crea `date`. `test_timestamps_are_grouped_as_utc_dates`: `2026-11-10T23:30:00-05:00` cae en `2026-11-11` y `2026-11-10T23:30:00Z` en `2026-11-10`. |
| R04 | PASS | `services/telemetry/analysis.py` no tiene sentencias `for` ni `while`. Las agregaciones son `.count`, `.sum` y `.mean`. |
| R05 | PASS | `_json_records` pasa por `json.dumps`. Los tests hacen `json.dumps` del resultado y del cuerpo HTTP. |
| R06 | PASS | `resolve_period` en `services/api/app/telemetry/report.py`. Sin parámetros, con `utcnow` fijado en `2026-11-12T15:04:05Z`, el periodo es `2026-11-05T15:04:05Z` → `2026-11-12T15:04:05Z`. Un periodo invertido o ilegible responde 422. `analysis.py` no aplica `timedelta`. |
| R07 | PASS | `build_report` devuelve `period.from`, `period.to` y `metrics` con `events_per_day`, `error_rate_by_type` y `latency_by_day`. Muestra real: `evidence/report-sample.json`. |
| R08 | PASS | `REPORT_TTL_SECONDS = 60`. `test_report_defaults_to_seven_days_and_caches_for_sixty_seconds`: una sola llamada a `build_report` en t=1000 y t=1059; otra en t=1060. Con Postgres, el segundo `GET` de la misma ventana no vuelve a llamar a `load_events` (`calls["n"]` se queda en 3). |
| R09 | PASS | Volumen por tipo y día, tasa de `level=error` por tipo y día, latencia media de `api_latency_recorded` por ruta y día. No hay ventas, conversión ni ingresos. |
| R10 | PASS | Las claves de grupo son `date` + `event_type`, o `date` + `route_template`. La muestra tiene 19 filas de volumen, no un total único. |
| R11 | PASS | SQL: `timestamp >= :start_date AND timestamp < :end_date AND event_type IN :event_types`. La latencia saca `route_template` de `tags` y descarta las filas sin ruta. El lote de octubre no entra en la ventana de noviembre: la suma de `count` es 24 de 26 filas guardadas. |
| R12 | PASS | Las métricas solo leen. La caché está en `report.py`, no en las funciones. Dos lecturas de la misma ventana devuelven el mismo JSON. |
| R13 | PASS | `POST /telemetry/events` contra uvicorn en Postgres local `nexova_report`: `evidence/post-events.json` es `received=26 stored=26 rejected=0`. `evidence/row-count.txt`: 26 filas, 10 `event_type`, niveles `info`, `warn` y `error` (`api_response_failed`, `frontend_exception_recorded`, `login_failed`). No hubo `INSERT` manual. |
| R14 | PASS | El diff no toca `schemas.py`, `store.py`, `001_telemetry_events.sql`, `docs/telemetry/` ni `uis/`. El test compara `CATALOGUE_EVENT_TYPES` con el enum de `event-schemas.json` (1.1.0). |
| R15 | PASS | `services/api` `uv run pytest`: 201 passed (`evidence/pytest-api.txt`). Incluye los 5 tests nuevos (`evidence/pytest-report.txt`). Validador: `summary pass=300 fail=0` (`evidence/validate-schemas.txt`). |
| R16 | PASS | Los cuerpos de evidencia no llevan URI ni secreto. Los README de `source/` conservan el texto de 4Geeks y el SHA256 de `PROVENANCE.json`. No se añaden colaboradores. `.github/workflows` no cambia. |
| R17 | PASS | Rama local `feature/telemetry-report`. No hay push, ni PR, ni merge, ni force-push, ni envío al LMS, ni deploy. |
| H01 | HITL_MIGUEL | No hay proyecto Supabase en esta ejecución. Postgres local no cierra este criterio. Pasos: 1) Abrir el proyecto Supabase cuya URI ya usa Nexova. No crear otro. 2) Ejecutar `services/api/app/telemetry/sql/001_telemetry_events.sql` si la tabla de 027 aún no está. 3) Arrancar la API de esta rama con ese `DATABASE_URL`. 4) `GET /telemetry/report` y comprobar que `period` y `metrics` salen de esas filas. |
| H02 | HITL_MIGUEL | Las 26 filas locales salieron de un lote HTTP, no del backoffice desplegado ni de Supabase. Pasos: 1) Con la tabla ya creada en el Supabase de Nexova, usar el backoffice desplegado y generar actividad variada, incluido un error o un login fallido, hasta 20 filas o más. 2) Leer `telemetry_events` en el editor de Supabase. 3) Llamar a `GET /telemetry/report` contra esa base. |
| H03 | HITL_ENVIO_MIGUEL | La entrega al LMS o al instructor la hace Miguel. Esta sesión no envía nada. |
| H04 | HITL_MIGUEL | El enunciado pide merge a `main` tras aprobar el PR. Este encargo lo prohíbe. Miguel hace el merge cuando corresponda. |
| H05 | HITL_MIGUEL | El repo privado de 024 en adelante todavía no existe. No se hizo push a `Picazo333/nexova-ai-engineering`. Pasos: 1) Miguel indica la URL del repo privado. 2) Push de la rama local `feature/telemetry-report` a ese remoto, sin force. 3) Abrir el PR contra `feature/telemetry-storage` con el título `feat: telemetry report endpoint`. 4) En la descripción: las tres métricas, `evidence/report-sample.json`, y que no hay métrica de autenticación ni dashboard. |
| N01 | NO APLICA | Miguel recortó el dashboard. No hay página en `uis/backoffice`. |
| N02 | NO APLICA | Sin UI no hay lockup, capturas, vídeo ni axe. |
| N03 | NO APLICA | `auth_failure_rate` es actividad adicional. El catálogo usa `login_failed` y `login_succeeded`, no los nombres genéricos del enunciado. No se implementó. |
