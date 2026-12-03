# 028 — ai-eng-telemetry-report

## Estado de preparación
- Repositorio destino: NO CREADO / NO NUEVA RAMA en esta preparación (solo fuentes y notas)
- Tipo: pipeline Pandas + GET /telemetry/report (+ cache)
- Alcance SIGNAL: parcial API; extra dashboard UI opcional
- Independiente de la cadena serial Nexova 011→012→013/014→021…: **no**
- Fuente oficial: sí
- Documentos: source/OFFICIAL_README.md, source/OFFICIAL_README.es.md, source/PROVENANCE.json, source/ASSETS.md

## Base oficial / template
Monorepo is_template=true.
Conservar licencias/procedencia del código base, sin inventar colaboradores ni firmas de autoría.
Si la fuente exige monorepo existente, un repo separado no elimina esa obligación.

## Keys o servicios externos necesarios
Supabase lectura telemetry_events. Sin LLM.
Nunca buscar/imprimir credenciales; no usar FOURGEEKS_API_TOKEN para proveedores externos.
Si falta key/servicio real: mock explícito solo para pruebas; criterios de integración real → BLOCKED/NO EJECUTADO, no PASS por mock.
No crear cuentas de pago ni acciones externas sin autorización específica de Miguel.

## Extras propuestos (subordinados a rúbrica)
- Visible: (Extra oficial) dashboard simple de métricas técnicas.
- Técnico: Caché del report endpoint + tests de agregaciones con fixtures.

## Restricciones / bloqueos de lanzamiento
≥20 filas variadas en telemetry_events. No reescribir captura/storage. Dimensiones técnicas del catálogo 025.

## Ruta de entrega
(b) rama + PR sobre Picazo333/nexova-ai-engineering — Nexova — feature/telemetry-report
Sin merge automático. Sin envío al LMS. Autoría/envío LMS solo Miguel.

## Dependencias
025–027.

## Handoff y aceptación
Aplicar /workspace/ejecucion/SIGNAL_BRIEF.md y SIGNAL_PACKAGE.zip según alcance.
UI: evidencia capturas 390/768/1280 + video corto real, loading/empty/error, AA y reduced-motion. Sin UI: evidencias CLI/API/docs/notebook, lockup no aplica.
Extraer TODOS los criterios del enunciado; RUBRIC_JUSTIFICATION.md con PASS/FAIL y vínculo de evidencia,
TELEMETRY con tokens reales o null si no disponibles, tiempo real, EVAL→REPAIR, fallos y comparación estimación.
EVIDENCE_MANIFEST.yaml, EXCELLENCE_REVIEW.md y DESIGN-QA.md; límites explícitos y revisión por Orquestador antes de READY_TO_SUBMIT.
No lanzar agentes desde esta preparación; no merge; no LMS; no inventar autoría.

