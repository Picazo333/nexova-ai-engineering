# Rúbrica — 029 diseño del pipeline de desempeño

Required = sí cuenta para el cierre. HITL no resta. El texto oficial está en `source/OFFICIAL_README.md`. El BRIEFING de Nexova fija la tabla `reporting.weekly_office_program_performance`.

| ID | Required | Criterio |
| --- | --- | --- |
| R01 | sí | `data/pipelines/PIPELINE_DESIGN.md` existe y está en Markdown legible. |
| R02 | sí | Hay una sección Current State: eventos capturados, dónde se guardan y qué responde el informe técnico. |
| R03 | sí | Hay una sección de brecha: la pregunta de negocio que ese informe no responde. |
| R04 | sí | El formato de extracción nombra la tabla origen, la forma del payload y la cadencia. |
| R05 | sí | El propósito es una frase concreta con el entregable y los KPI del BRIEFING de Nexova, no un KPI genérico ni técnico. |
| R06 | sí | No se modifica `services/telemetry/analysis.py` ni `GET /telemetry/report`. La salida no se escribe en `telemetry_events`. Vive en el esquema `reporting` y se expone en `services/reporting/`. |
| R07 | sí | El diagrama Mermaid separa extracción, transformación y carga, con los nombres reales de tabla y de tarea. |
| R08 | sí | La estrategia ante registros que cambian es un mecanismo concreto. |
| R09 | sí | La idempotencia describe la segunda corrida después de un fallo en la carga. |
| R10 | sí | El log de ejecución tiene al menos cinco campos, con nombre, tipo y por qué hacen falta para auditar. |
| R11 | sí | Hay un flow principal de Prefect y tres tasks con nombre, más los estados Running, Completed y Failed. |
| R12 | sí | La conexión a la base queda en un bloque de Prefect. |
| R13 | sí | La tabla de destino es exactamente `reporting.weekly_office_program_performance`. |
| R14 | sí | Hay tres endpoints en `services/reporting/` (estado, disparo manual y consulta de KPI) y cada uno nombra la función de `data/pipelines/` que importa. |
| R15 | sí | El diseño usa los eventos obligatorios y el vocabulario de oficina, programa y moneda del monorepo. |
| R16 | sí | Pregunta 1. Duplicados en el origen: clave `eventId` y capa. |
| R17 | sí | Pregunta 2. Reejecución tras un fallo de carga. |
| R18 | sí | Pregunta 3. Evento tardío y recálculo sin inflar el número. |
| R19 | sí | Pregunta 4. Silencio frente a ausencia real, con señales mínimas. |
| R20 | sí | Pregunta 5. Trazabilidad del evento al reporte. |
| R21 | sí | Pregunta 6. Crecimiento frente a pérdida o duplicado de mediciones. |
| R22 | sí | Pregunta 7. Caída de la base y checkpoint. |
| R23 | sí | Pregunta 8. Buffer del navegador: dueño y riesgo. |
| R24 | sí | Pregunta 9. Reintento de `POST /telemetry` sin romper la idempotencia. |
| R25 | sí | Pregunta 10. Corrida programada y disparo manual a la vez. |
| R26 | sí | Un chequeo automático verifica secciones, tabla, tres endpoints y el bloque Mermaid, y se ejecutó. |
| R27 | sí | Sin secretos, sin autoría inventada. La procedencia del enunciado se conserva. |
| R28 | sí | No hay código de orquestación. El costo aditivo de `inbound_order_created` queda especificado. |
| R29 | sí | El commit del diseño usa el mensaje del enunciado. |
| H01 | HITL | Compartir la URL con el tech lead o enviarla al LMS. |
| N01 | no | Lockup, capturas 390/768/1280, vídeo, Lighthouse y `DESIGN-QA.md`. No hay UI. |
| N02 | no | Segundo flow de backfill. El enunciado lo deja opcional en la parte 1. |
