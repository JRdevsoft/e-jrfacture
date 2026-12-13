# Guía de administración

La operación local autorizada en esta auditoría utiliza exclusivamente `ejrf_dev`.
No ejecutes provisioning o restore a otra base sin autorización operativa expresa.

## Usuarios y roles

Una persona administradora de sistema gestiona las cuentas desde Usuarios de
Odoo. El administrador de negocio no recibe `base.group_system` ni acceso al
Database Manager. Puede configurar el perfil de su compañía desde e-JRfacture.
La invitación de nuevos usuarios sigue siendo una operación estándar de sistema;
no hay una pantalla propia de autoservicio.

Asigna solo las compañías y el rol necesarios: Ventas, Facturación y cobros,
Consulta o Administrador e-JRfacture. Fiscal requiere además sus grupos propios
y permisos sobre la factura. Los permisos se suman: Consulta junto con un rol
de operación conserva la operación concedida por ese otro rol. Consulta por sí
solo tiene lectura comercial y contable y no permite crear/editar contactos.
Odoo 20 usa `ir.access` para permisos y restricciones por dominio.

## Negocio y Website

Completa el asistente inicial. En **Configuración** puedes cambiar el perfil sin
alterar la configuración contable o fiscal. Productos y servicios se publican
desde **Artículos**; elige el modo comercial y verifica la tienda anónima.
Los pedidos web son solicitudes pendientes de revisión, no ventas ni pagos.

La administración técnica de impuestos, diarios, usuarios y acceso Portal utiliza
las pantallas estándar autorizadas. No asignes permisos globales para evitar un
mensaje de acceso denegado. No cambies impuestos dominicanos sin fuentes DGII
oficiales actuales y revisión autorizada.

## Cobros y fiscal

Configura métodos de efectivo/banco en la compañía correspondiente. Los cobros
usan el asistente contable nativo y los saldos de las facturas.

El entorno fiscal debe permanecer MOCK. Prepara, envía y consulta desde la pestaña
Facturación electrónica de la factura con un usuario fiscal autorizado. XML,
XML firmado y respuestas requieren grupo fiscal. Los resultados no pueden
marcarse manualmente como aceptados. Una firma QA efímera no es un certificado
productivo. Consulta `DGII_COMPLIANCE.md` y `DGII_XSD_STATUS.md`.

## Asistente IA

La persona administradora de sistema abre la compañía y el grupo **Asistente
e-JRfacture**. Puede habilitar Mock local y configurar límites por usuario/minuto,
por día móvil y tamaño del mensaje. La interfaz externa está preparada pero no
implementa una conexión real: permanece `NOT_CONFIGURED`.

El módulo es opcional; las dependencias comerciales no lo requieren. Deshabilitar
el asistente impide también confirmar propuestas pendientes. No hace falta
desinstalarlo para operar el negocio. No coloques API keys en campos visibles,
archivos versionados, prompts o argumentos de herramientas.

## Backup y health

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/health-check.ps1 -Database ejrf_dev -RequireAI
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/backup-tenant.ps1 -Database ejrf_dev
```

Health comprueba cada módulo obligatorio y las rutas HTTP. `-RequireAI` comprueba
también `ejrf_ai`; omítelo si el módulo se excluyó deliberadamente del tenant.
Backup incluye dump y filestore. Para una copia consistente detén escrituras
durante todo el backup; la copia tomada con el servidor activo es solo un smoke.
Los backups contienen datos privados y deben cifrarse, restringirse y probarse.
Nunca se incluyen en Git.

Restore requiere un destino QA nuevo y autorización específica. El drill histórico
está en `SAAS_QA_DRILL.md`; su resultado no demuestra una instalación nueva de IA.
No restaures sobre `ejrf_dev` ni elimines una base para repetir una prueba.

## Logs e incidentes

Conserva los errores funcionales separados de los errores de limpieza del filestore
Windows. Un `PermissionError` de teardown no convierte una aserción fallida en PASS.
No modifiques el core. En un incidente, aísla el entorno afectado, conserva evidencia,
rota secretos expuestos y aplica el procedimiento de despliegue/rollback aprobado.
