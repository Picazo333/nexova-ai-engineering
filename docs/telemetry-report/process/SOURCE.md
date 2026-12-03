# SOURCE — 028 informe técnico de telemetría

Fecha de lectura: 2026-11-12.

## Enunciado

Syllabus `ai-eng-telemetry-report` @ `fd2da034894ba93ba738559280ccde074ab1d953`.

| Archivo | SHA256 | Contra PROVENANCE |
| --- | --- | --- |
| `source/OFFICIAL_README.md` | `74a56b8540a9bdf972ce14f82973a441e3314ceedffb499b8532bc8e3a81ee00` | Coincide |
| `source/OFFICIAL_README.es.md` | `7fb95e1e96a007e387b9d9666357898ba598e9a90532f24cfc843ca972cb9d66` | Coincide |
| `source/learn.json` | `9483a850eb9cdd3f131e26cda9f746a15e42496c1815582ba799d669195c9904` | Coincide |

## Base

`feature/telemetry-storage` @ `df0f5988c03b0af75ca69ec453ab8603719a1859`. Durante la ejecución ese remoto no avanzó.

## Alcance de esta ejecución

Pipeline Pandas y `GET /telemetry/report` con caché de 60 segundos. Sin dashboard. Sin `auth_failure_rate`. Sin push al repo público y sin PR: el destino privado todavía no existe.

## Cláusula anti-IA

Se buscó en los dos README y en `learn.json`: «No utilices herramientas de IA», «Do not use AI tools», «write each one yourself», «escrito por ti». No aparece.

## Autoridad

El enunciado pide el PR contra `main` y el merge tras la aprobación. Este encargo pide la rama `feature/telemetry-report` contra `feature/telemetry-storage`, Postgres local, y HITL cuando el criterio exige Supabase, el LMS o el merge. El push queda en HITL hasta que exista el repo privado.
