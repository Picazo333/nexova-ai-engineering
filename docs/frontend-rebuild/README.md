# Reconstrucción del frontend: actividades 33 y 45

**Orden de origen.** Miguel, 16 nov 2026: reconstruir el frontend tomando como base la página de la actividad 8 (el sitio público de este repo, `index.html` y `assets/css/site.source.css`) y el lockup de colaboración (4Geeks × Divinivid). El 3 dic 2026 Miguel precisó que **las actividades ya entregadas no se rehacen**. Solo se rehacen las que siguen pendientes.

| N | Actividad del LMS | Estado en el LMS (3 dic) | Qué cambia en este PR |
|---|---|---|---|
| 33 | ai-eng-user-authentication-restore | PENDING (la entrega Miguel) | Pantallas de recuperar, restablecer y cambiar contraseña del portal |
| 45 | ai-eng-telemetry-capture | PENDING | Aviso de estado de la telemetría del backoffice (`TelemetryStatus`, visible solo en desarrollo) |

Las actividades 24, 32, 41 y 42 ya están entregadas, así que este PR no las toca. Sus enlaces del LMS apuntan a commits fijos.

## Cómo está hecho
- La identidad del sitio se aplica solo dentro de `[data-brand="nexova-site"]`. No se tocan los tokens globales SIGNAL. Así, login, registro, incidentes, proveedores e inventario quedan exactamente igual.
- Portal: `uis/portal/app/marca-sitio.css` (archivo nuevo). Paleta marfil, tinta y terracota, con Newsreader para los títulos e Inter para el texto. Las fuentes se copian de `assets/fonts` y van con sus licencias OFL.
- Backoffice: `uis/backoffice/app/telemetria-marca-sitio.css` (archivo nuevo).
- Contrastes AA: tinta sobre marfil claro 13.35:1, mineral 5.8:1, blanco sobre terracota 700 6.56:1 y borde de control 4.03:1.

## Verificación
- Portal: `tsc` correcto, jest 23/23 y `next build` correcto.
- Backoffice: `tsc` correcto, jest 29/29 y `next build` correcto.
- Capturas en `evidence/`. `32_login_sin-cambios_*` sirve de control: la pantalla entregada no cambia.

Este PR es un borrador. No se hace merge sin la orden de Miguel.
