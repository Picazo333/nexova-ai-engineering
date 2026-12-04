# Excellence review — 031

La rúbrica obligatoria es el piso. Los extras no cambian el ETL ni los nombres de los KPI.

## Visible — IMPLEMENT

Lectura "Qué mirar esta semana" en `/reporting`. Señala la fila con más Shortage Frequency y el Material Cost per Office/Programme más alto de cada moneda, sin sumar EUR y USD. El campo Semana abre un lunes concreto o, vacío, la última semana calculada.

Evidencia: `evidence/ui/success-1280.png`. El texto sale de las filas reales de `reporting.weekly_office_program_performance` (Valencia b2b-sales 1240,50 EUR; Miami 50,00 USD; escasez 2 en Valencia).

## Técnico — IMPLEMENT

1. El subflow `transform_weekly_office_program_kpis` no devuelve el grano si las cuatro tasks de KPI no describen las mismas cifras que la task cacheada. Una divergencia falla la corrida antes de la carga.
2. `uis/backoffice/__tests__/reporting.test.ts`: lunes inválido, periodo, formato de dinero, conservación de filas al fallar, y la lectura que no mezcla monedas. Seis tests en verde.
3. La primera respuesta HTML de `/reporting` ya incluye las cifras. El navegador solo vuelve a pedir el endpoint al cambiar de semana o al reintentar.

Evidencia: `data/pipelines/weekly_office_program.py` (`_require_kpi_agreement`). `uis/backoffice/__tests__/reporting.test.ts`. El HTML servido contiene `1240,50`.

## REJECT

- Otra alarma o un candado nuevo. Ya están en la parte 2. El enunciado pide no inventarlos.
- Una librería de gráficos. Las barras son CSS. El peso de la página se queda en el JS que ya tenía el backoffice más 4.15 kB de la ruta.

## DEFER

- Proyecto Supabase alojado. El enunciado de 031 no lo exige. No se buscaron credenciales.
