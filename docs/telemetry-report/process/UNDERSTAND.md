# UNDERSTAND — 028 informe técnico de telemetría

La tabla y el `POST /telemetry/events` son los de 027. Este cambio solo lee.

Tres métricas, las de la fase obligatoria:

| Función | Pregunta | SQL | Grupo |
| --- | --- | --- | --- |
| `events_per_day` | Qué tipos ocurren, y cuántos, cada día | `event_type` del catálogo 1.1.0 y el rango de `timestamp` | `date`, `event_type`, `count` |
| `error_rate_by_type` | Qué parte de cada tipo es `level=error` | Los mismos tipos, porque la tasa necesita el total | `date`, `event_type`, `errors / events` |
| `latency_by_day` | Qué rutas tardan, en media | Solo `api_latency_recorded` | `date`, `route_template`, media de `value` |

`route_template` sale de `tags` en Pandas. Las filas sin esa clave no entran en la media. No se prefiltra una sola ruta.

El endpoint calcula el periodo una vez. Si no hay fechas, son siete días hasta ahora, en UTC, inicio inclusivo y fin exclusivo. Las funciones no repiten esa ventana.

La caché es un diccionario del proceso, clave `from`+`to`, TTL 60 segundos. Un `INSERT` nuevo no la invalida: dentro del minuto la respuesta puede ir un minuto por detrás. Es lo que pide el enunciado.

`services/telemetry/analysis.py` es el archivo del enunciado. `services/api/app/telemetry/analysis.py` lo carga por ruta para que la API lo importe.

No hay Supabase. Los 26 eventos de la evidencia entraron por HTTP al Postgres local `nexova_report`.
