# Guía de administración

La operación local autorizada en esta auditoría utiliza exclusivamente `ejrf_dev`.
No ejecutes provisioning o restore a otra base sin autorización operativa expresa.

## Usuarios y roles

El operador global e-JRfacture provisiona cada tenant y su propietario inicial.
El propietario administra su negocio y crea empleados desde **Empleados** con
nombre, correo, rol, idioma y contraseña inicial fuerte entregada en privado.
No recibe `base.group_system`, `base.group_erp_manager` ni acceso al Database
Manager. La API de empleados acepta exclusivamente esos campos y restringe la
cuenta a la compañía activa; no concede escritura general sobre `res.users`.

Asigna solo las compañías y el rol necesarios: Ventas, Facturación y cobros,
Consulta o Administrador del negocio. Fiscal requiere además sus grupos propios
y permisos sobre la factura. Los permisos se suman: Consulta junto con un rol
de operación conserva la operación concedida por ese otro rol. Consulta por sí
solo tiene lectura comercial y contable y no permite crear/editar contactos.
Odoo 20 usa `ir.access` para permisos y restricciones por dominio.

## Negocio y Website

Completa el asistente inicial. En **Configuración** puedes cambiar el perfil sin
alterar la configuración contable o fiscal. Productos y servicios se publican
desde **Artículos**; elige el modo comercial y verifica la tienda anónima.
Los pedidos web son solicitudes pendientes de revisión, no ventas ni pagos.

La administración técnica de impuestos, diarios, cambios de acceso y Portal utiliza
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

## Acceso, idioma y marca — Mandato 08.1

El alta es controlada: ningún formulario público crea negocios ni empleados.
El operador registra slug, nombre inicial, propietario, correo, teléfono opcional
e idioma. `provision-tenant.ps1` separa al propietario del operador, conserva el
onboarding pendiente y deja el Website del cliente en `/negocio`. El bootstrap
HTTP escucha únicamente en loopback, autentica al operador y llama una herramienta
fija validada; no ejecuta código/modelos arbitrarios mediante Odoo shell. La clave
del operador se rota y queda referenciada en un archivo local ignorado. Este
provisioning no se ejecutó contra otras bases en este mandato.

`/web/login` es el acceso del equipo; `/mi-cuenta` abre el acceso de cliente y
continúa a `/my`. El propietario llega al panel e-JRfacture y completa el asistente
si su compañía aún no está configurada. El cliente solo ve documentos permitidos
por Portal. Cerrar sesión lleva a la página pública; no concede nuevos permisos.

Español es el idioma público inicial; English está disponible en el selector.
Los empleados tienen idioma inicial y selector privado mediante el idioma nativo
de `res.users`. Los textos usan QWeb, `_()`/`_t()` y catálogos PO estándar.
Cambiar la contraseña y recuperar acceso conserva los mecanismos de Odoo.
La entrega de recuperación e invitaciones requiere SMTP configurado y probado.

Tras una solicitud anónima, **Crear acceso de cliente** permite solicitar una
invitación al negocio. El aviso queda en el documento de esa misma sesión;
no se vinculan documentos por un correo escrito sin verificar. Una persona
autorizada concede Portal mediante la invitación estándar. El pedido/cotización
ya existe y no depende de que se active Portal.

La marca oficial usa `branding/e-jrfacture-logo.webp`; `prepare-branding.py`
genera variantes sin redibujar ni deformar. La página corporativa es
`/ejrfacture`, con `/acerca-de` y `/contacto`. `/negocio` y `/tienda` conservan
la marca de la compañía. No se ha asignado dominio productivo.

Restore requiere un destino QA nuevo y autorización específica. El drill histórico
está en `SAAS_QA_DRILL.md`; su resultado no demuestra una instalación nueva de IA.
No restaures sobre `ejrf_dev` ni elimines una base para repetir una prueba.

## Logs e incidentes

Conserva los errores funcionales separados de los errores de limpieza del filestore
Windows. Un `PermissionError` de teardown no convierte una aserción fallida en PASS.
No modifiques el core. En un incidente, aísla el entorno afectado, conserva evidencia,
rota secretos expuestos y aplica el procedimiento de despliegue/rollback aprobado.

## Administrar acceso SaaS — Mandato 09

El operador autorizado abre **Acceso SaaS**, selecciona el negocio y pulsa
**Gestionar acceso comercial**. Ve propietario, estado, tipo, inicio, fin y días
restantes. En el diálogo elige prueba personalizada, extender, activar, suspender
o reactivar prueba, indica fechas cuando correspondan y un motivo opcional.
Convertir a activo no exige vencimiento. Extender exige un fin posterior al actual
y vigente; reactivar una suspensión como prueba permite acordar nuevas fechas.
El historial muestra quién cambió el acceso, cuándo y las fechas anteriores/nuevas.

El propietario y empleados no ven este control ni pueden modificarlo por RPC.
Suspender o vencer limita operaciones, preservando datos, usuarios y archivos.
No desactives usuarios ni borres documentos para suspender el contrato.
La tarea nativa **e-JRfacture: expire trials** ejecuta el vencimiento diario.
Para QA el operador puede ejecutar la misma tarea con la herramienta registrada
`ejrf_run_expiry_scheduler`; no ejecuta código arbitrario.

Ejemplo de provisioning con fechas libres (adaptar a fechas vigentes):

```powershell
scripts/provision-tenant.ps1 -Slug ejrf_qa_tenant02 -BusinessName 'Negocio QA Tenant 02' -OwnerName 'Propietario QA' -OwnerEmail 'qa@example.test' -AccessType trial -TrialStart 2026-12-14 -TrialEnd 2027-02-02 -HttpPort 8070
```

Un cliente activo usa `-AccessType active` sin fechas. Las contraseñas se generan
en memoria y quedan en archivos locales privados; no se imprimen ni se pasan
como argumentos. No repetir bootstrap sobre un tenant listo. El health acepta
`-RequireSaaS` además de `-RequireAI`, apuntando explícitamente a la base y URL.
El Mandato 09 autoriza únicamente dev y tenant02 para esta validación.
