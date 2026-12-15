# Ciclo SaaS y validación de tenants — Mandato 09

## Estado comercial

Cada base conserva un único contrato `ejrf.saas.access`, sin un `tenant_id`
repetido en los datos comerciales:

- `TRIAL`: período personalizado, sujeto a fecha inicial y final.
- `ACTIVE`: cliente comercialmente habilitado.
- `TRIAL_EXPIRED`: consulta, exportación autorizada y configuración propia;
  nuevas operaciones comerciales bloqueadas.
- `SUSPENDED`: acceso limitado por suspensión administrativa.

El propietario y sus empleados conservan sus roles; el estado SaaS no reemplaza
los permisos de negocio ni los roles de Portal.

## Transiciones

- `TRIAL -> ACTIVE`
- `TRIAL -> TRIAL_EXPIRED`
- `TRIAL_EXPIRED -> TRIAL`
- `TRIAL_EXPIRED -> ACTIVE`
- `ACTIVE -> SUSPENDED`
- `SUSPENDED -> ACTIVE`
- `SUSPENDED -> TRIAL`

Solo el operador SaaS con privilegio administrativo puede ejecutar estas
transiciones. El propietario no puede ampliar ni extender su prueba.

## Fechas y vencimiento

Las fechas son acordadas libremente en ISO `YYYY-MM-DD`. La validación rechaza
fechas inversas, formato inválido y Trial sin final. El cron diario vence una
prueba únicamente cuando el día actual en `America/Santo_Domingo` es posterior
a `trial_end`. El límite efectivo también se verifica al operar, antes de esperar
el cron.

## Operaciones protegidas

El límite aplica a ventas, cotizaciones, facturas, pagos, conciliaciones,
catálogo y contactos comerciales. Los documentos existentes pueden consultarse
y exportarse según permisos. El Portal conserva lectura propia. El Website
permanece informativo y bloquea pedidos/cotizaciones vencidos o suspendidos.

## Auditoría

Cada transición genera `ejrf.saas.event` con base, actor, acción, estados,
fechas anteriores/nuevas y motivo opcional. El operador no puede editar ni
borrar ese historial mediante ORM.

## Provisioning y aislamiento

`provision-tenant.ps1` admite `trial|active`, valida fechas y crea una base
independiente. Las credenciales temporales se conservan únicamente bajo
`.local/provisioning/`, excluido de Git.

El tenant QA real se identificó como `ejrf_qa_tenant02`, con propietario y
Portal QA distintos de `ejrf_dev`. La base usa `dbfilter` exacto, `list_db=false`
en su configuración local y filestore nativo separado por base.

## Evidencia técnica

- Suite dirigida: 21 métodos POST_TEST ejecutados, 25 casos registrados por
  Odoo, cero fallos y cero errores.
- Health: `ejrf_dev` y `ejrf_qa_tenant02` pasaron la comprobación de DB,
  módulos críticos, SaaS y HTTP local.
- Snapshot fijo QA: tenant 02 quedó en `TRIAL`, con final personalizado
  `2027-02-02`, datos de prueba, factura, pago parcial y Portal propios.
- Recorrido real tenant 02: la transición controlada pasó por
  `TRIAL_EXPIRED`, `TRIAL`, `ACTIVE`, `SUSPENDED` y terminó nuevamente en
  `TRIAL` con fecha futura `2027-03-14`; los conteos de usuarios, clientes,
  productos, ventas, facturas y pagos permanecieron intactos.
- No se probó routing HTTPS/DNS productivo ni proxies reales.
