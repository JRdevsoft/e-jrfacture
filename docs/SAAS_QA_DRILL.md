# Drill QA SaaS

Fecha: 13 de diciembre de 2026.

## Resultado

PASS:

- provisioning del tenant `ejrf_qa_tenant01`;
- segundo provisioning idempotente sin modificaciones;
- rechazo de slug con path traversal;
- instalación de módulos `ejrf_core`, `ejrf_commerce`, `ejrf_ui`, `ejrf_website` y `ejrf_ecf`;
- creación de Empresa A y Empresa B dentro del tenant;
- creación de clientes, productos, 2 ventas y 2 facturas QA;
- aislamiento exacto de `Cliente A QA`, `Cliente B QA`, `Producto A QA` y `Producto B QA` frente a `ejrf_dev`;
- backup PostgreSQL + filestore;
- restore a `ejrf_qa_restore01`;
- restauración de 2 clientes, 2 productos, 2 ventas y 2 facturas;
- health check HTTP, PostgreSQL y módulos críticos.

Las bases QA, sus filestores, configuraciones temporales y backups de prueba se eliminarán después del registro del drill. No se modificó `ejrf_dev`.
