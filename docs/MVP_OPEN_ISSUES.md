# Defectos MVP pendientes

Revisión: 13 de diciembre de 2026.

**BLOCKER: 0. HIGH: 0. MEDIUM: 0. LOW: 0. EXTERNAL: 1.**

| ID | Severidad | Defecto real pendiente | Evidencia | Tratamiento |
|---|---|---|---|---|
| ENV-01 | EXTERNAL | Limpieza del filestore Windows lanza `PermissionError [WinError 5]` al terminar clases de prueba | Siete `tearDownClass` en `mvp-regression-verified.log`; un teardown en repetición fiscal | No modificar core ni eliminar archivos desconocidos. Verificar permisos del entorno y repetir en destino autorizado; conservar FAIL funcional separado |

No se contabilizan como bugs MVP la falta de credenciales/certificados productivos,
DNS/TLS/SMTP, proveedor IA externo o pasarela de pago. Los gates y verificaciones
no ejecutadas se registran en aceptación y checklist, sin convertirlas en PASS.
La cobertura fiscal queda limitada explícitamente a MOCK E31; no hay compromiso
de emisión real o generación certificada 32-47 en este cierre.

Se corrigieron los defectos comprobados de renderizado OWL/SCSS del asistente,
historial sin apertura, edición de clientes, publicación sin acceso simple,
perfil inaccesible al administrador de negocio, envíos repetidos, cobros del
dashboard con estado obsoleto, resolución IA sin destino explícito, permisos de
productos y de Consulta, acceso a XML, escritura directa de estados fiscales,
formularios públicos y validación incompleta de health. No se abren tareas
post-MVP automáticamente.
