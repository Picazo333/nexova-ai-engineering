# QA del proyecto ejecutado

Build: Next.js 15.5.29, `npm run build` en `uis/backoffice` con `NEXT_PUBLIC_INVENTORY_API_URL=http://127.0.0.1:8000`. La ruta `/reporting` es dinámica.
Entorno: Chrome del sistema, headless, en la VM. API FastAPI en 127.0.0.1:8000 contra Postgres 16.15 local. No es un dispositivo físico ni Firefox ni Safari.

| ID | Regla | Ruta/estado/viewport | Resultado | Evidencia | Defecto/corrección |
| --- | --- | --- | --- | --- | --- |
| QA-01 | Build y typecheck | `npm run build` incluye `tsc` | PASS | La build lista `/reporting` a 4.15 kB, first load 114 kB sin comprimir | |
| QA-02 | Datos reales | `/reporting` éxito | PASS | Valencia 1240,50 EUR, 1 kit, escasez 2, variación 1. Miami 50,00 USD. `evidence/ui/success-1280.png` | |
| QA-03 | 390 | éxito, vacío, error, carga | PASS | `success-390.png`, `empty-390.png`, `error-390.png`, `loading-390.png`. `scrollWidth` 390 | |
| QA-04 | 768 | los cuatro estados | PASS | `*-768.png` | |
| QA-05 | 1280 | los cuatro estados | PASS | `*-1280.png` | |
| QA-06 | Vacío | `?week_start=2020-01-06` | PASS | Título "Esta semana no tiene cifras" y acción "Elegir otra semana" | |
| QA-07 | Error | API detenida, SSR | PASS | "No se pudo leer el informe" y "Reintentar esta semana". axe sin violaciones | |
| QA-08 | Carga | Cambio de semana con la respuesta retenida | PASS | "Actualizando el informe. Las cifras anteriores siguen a la vista." El botón queda deshabilitado | |
| QA-09 | Reduced motion | 1280, `prefers-reduced-motion: reduce` | PASS | `data-motion=reduced`, `animationName=none` en `.kpi-fill`. `reduced-1280.png` | |
| QA-10 | Contraste | tokens sobre superficie | PASS | tinta/blanco 16.40, muted/blanco 6.61, muted/sutil 5.57, blanco/acción 5.86, peligro/blanco 7.20 | |
| QA-11 | axe | éxito, vacío y error | PASS | cero violaciones. `evidence/ui/capture-summary.json` | |
| QA-12 | Teclado | Tab desde el inicio | PASS | skip link, nav, campo Semana. `capture-summary.json` `focused` | |
| QA-13 | 404 | `/reporting/no-existe` | PASS | HTTP 404. h1 "No encontramos esa ruta". `not-found-1280.png` | |
| QA-14 | Lockup | footer | PASS | Horizontal sha256 `85459232bf51e7bf7c94225fd4f2cd6b71a681b6d701cb4ffd6d2a142cf57a81`. Apilado `11314b300284db342bc15a7c7695c23199f65f68178af45586b62d01e9ea133a`. Iguales al MANIFEST del paquete. En 390 se ve el apilado; desde 640, el horizontal | |
| QA-15 | Motion | barra de KPI, 180 ms, solo con `data-motion=full` | PASS | `kpi-grow` en éxito con motion completo. No hay en reduced. No mueve el hit target | |
| QA-16 | Lighthouse | producción, 3 móvil y 3 escritorio | PASS | Móvil mediana LCP 2.052 s, CLS 0, TBT 18 ms (peor 2.054 s, 0, 21 ms). Escritorio mediana LCP 0.473 s, CLS 0, TBT 0 (peor 0.474 s, 0, 0). `evidence/lighthouse-summary.json` | |
| QA-17 | Vídeo | recorrido real | PASS | `evidence/ui/informe-semanal.webm`, 8.08 s | |
| QA-18 | SEO de landing | no es una landing pública | NO APLICA | `robots` noindex en el layout y en la página. No hay sitemap ni schema | |
| QA-19 | Firefox y Safari | no están en la VM | NO EJECUTADO | Solo Chrome | |
| QA-20 | Overflow | 390, 768, 1280 | PASS | `scrollWidth == clientWidth` en `capture-summary.json`. La tabla desplaza dentro de `.table-scroll` | |

La primera pantalla no usa una imagen de LCP. El JS de la ruta es 4.15 kB más el shared de 103 kB que ya trae el backoffice (114 kB sin comprimir en el informe de `next build`). El CSS servido de esta build pesa 11971 bytes sin comprimir.
