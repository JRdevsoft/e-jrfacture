# Arquitectura SaaS e-JRfacture

## Modelo oficial

La frontera principal de tenant es una base PostgreSQL/Odoo independiente:

- cada cliente tiene una base `ejrf_<slug>`;
- las empresas dentro del tenant comparten esa base y deben gestionarse mediante `company_id`;
- no se crea un `tenant_id` artificial en todos los modelos.

Ejemplo: `comercialabc.example.test` se relaciona conceptualmente con `ejrf_comercialabc`.

## Base por tenant

Ventajas: aislamiento de datos, backup/restore independiente, migraciones controladas y exportacion del cliente.

## Accesos definitivos — Mandato 08.1

El administrador global es el operador de la plataforma; el administrador de
negocio es un usuario interno del tenant sin permisos de sistema. El alta pública
libre permanece cerrada, incluso si cambia accidentalmente el ajuste de signup.
Los tokens de invitación y recuperación estándar conservan su funcionamiento.
No existe una ruta pública que provisione bases.

El provisioning administrativo pide slug, nombre inicial, propietario, correo,
teléfono opcional e idioma inicial (Español/English). No exige datos fiscales.
El propietario se crea mediante una herramienta autenticada con campos y grupos
permitidos; no se reutiliza `base.user_admin` como propietario. El operador
conserva su cuenta separada y el propietario completa onboarding antes de operar.
La frontera continúa siendo **1 tenant = 1 base Odoo independiente**.

```text
Administrador e-JRfacture
        │
        ▼
Provisiona tenant
        │
        ▼
Crea propietario
        │
        ▼
Propietario inicia sesión
        │
        ▼
Onboarding
        │
        ├── crea empleados
        └── administra negocio

Visitante público
        │
        ├── navega
        ├── pedido sin cuenta
        └── cotización sin cuenta
                 │
                 ▼
          Portal opcional
```

El propietario crea empleados solo en la compañía activa mediante roles cerrados:
Administrador del negocio, Ventas, Facturación / Cobros, Fiscal y Consulta.
No puede inyectar grupos, compañías ni privilegios del operador. El Portal usa
`res.users` externo y las reglas nativas sobre documentos propios.

La corporativa `/ejrfacture` recibe solicitudes de información por contacto,
WhatsApp o email; no crea tenants. Los Websites de negocio usan `/negocio` y
`/tienda`, con marca propia. El provisioning establece `/negocio` como homepage.
En desarrollo, `/` lleva a la corporativa. `/contactus` y `/aboutus` redirigen
permanentemente a `/contacto` y `/acerca-de`. No hay dominio productivo asignado.

## Validacion de slug

El provisioning acepta solo `ejrf_[a-z0-9]+(?:_[a-z0-9]+)*`, longitud 5-63. Los slugs reservados no se aceptan.

## Subdominio y dbfilter

El host determina el tenant. La plantilla usa `dbfilter = ^ejrf_%d$` y requiere
que el primer componente del hostname sea el slug, por ejemplo
`comercialabc.example.test` → `ejrf_comercialabc`. Un filtro que acepta todos
los nombres `ejrf_*` no constituye aislamiento por host.

Ejemplo en reverse proxy:

- Host `comercialabc.example.test`
- Tenant `comercialabc`
- Base `ejrf_comercialabc`

El proxy debe rechazar hosts desconocidos y sobrescribir los headers reenviados.
Para slugs con guiones bajos, dominios personalizados u otra convención, usa
servicios/configuraciones con filtro exacto por base y una relación de host
explícita. La plantilla no resuelve automáticamente esos casos. El aislamiento
debe probarse con el proxy real antes de exponerlo. Desarrollo conserva un filtro
exacto a `ejrf_dev`.

## Database Manager

En produccion `list_db = false`, `--no-database-list` y bloqueo del Database Manager fuera de una red administrativa. Desarrollo conserva su comportamiento local.

## HTTPS y proxy

Internet -> HTTPS -> reverse proxy -> Odoo. Habilitar proxy headers confiables, `proxy_mode = true`, WebSocket/longpolling, HSTS en el proxy y TLS administrado. No versionar certificados.

## Operacion

- `provision-tenant.ps1`: crea una base QA/dev sin tocar `ejrf_dev`;
- `backup-tenant.ps1`: dump PostgreSQL + filestore;
- `restore-tenant.ps1`: restore solo a destinos QA no existentes;
- `health-check.ps1`: comprueba HTTP, base y modulos.
- Health valida cada addon obligatorio; `-RequireAI` añade la comprobación de IA.
- Provisioning instala también `ejrf_ai`, deshabilitado por defecto por compañía.

El drill histórico está en `SAAS_QA_DRILL.md`. No se repitió en Mandato 08 porque
`AGENTS.md` limita las operaciones de base de datos a `ejrf_dev`. El backup smoke
actual no prueba restauración ni consistencia de una copia con escrituras activas.

## Fiscal

Cada tenant conserva RNC, secuencias, certificados y credenciales fiscales de forma independiente. Los esquemas DGII invalidos mantienen MOCK/produccion bloqueada.

## Respuesta a incidentes

Ante un incidente:

1. aislar el tenant afectado;
2. preservar logs y evidencia;
3. rotar secretos afectados;
4. ejecutar backup/restore solo con aprobacion operativa;
5. documentar impacto y accion correctiva.

## Ciclo comercial por base — Mandato 09

No existe un registry central de contratos en este repositorio. La solución mínima
es `ejrf.saas.access`: un único registro en cada base, sin añadir `tenant_id` a
clientes, productos o documentos. Odoo Community no aporta aquí una suscripción
SaaS equivalente; este metadato no duplica ventas ni facturas nativas.

El operador entra en cada servicio/base y abre **Acceso SaaS**. Necesita los dos
grupos: operador SaaS y administrador de configuración. Los roles del negocio
y Portal son independientes y no obtienen esos grupos. No hay acceso transversal.

Transiciones admitidas: `TRIAL → ACTIVE`, `TRIAL → TRIAL_EXPIRED`,
`TRIAL_EXPIRED → TRIAL`, `TRIAL_EXPIRED → ACTIVE`, `ACTIVE → SUSPENDED`,
`SUSPENDED → ACTIVE` y `SUSPENDED → TRIAL`. Las fechas son personalizadas,
no una selección cerrada de duraciones. `ACTIVE` no vence automáticamente.

Las fechas usan America/Santo_Domingo y el día final completo es válido. Un
`ir.cron` diario vence una prueba cuando hoy es posterior a su fin, una sola vez.
La comprobación de operaciones también evalúa la fecha, por lo que no existe
una ventana de ventas permitidas mientras espera el cron. Una prueba futura
queda en espera hasta su inicio. Los días restantes se calculan al consultar.

Las mutaciones nativas de ventas/líneas, facturas/apuntes, pagos, conciliaciones,
transacciones, catálogo y contactos verifican el contrato, incluso con `sudo`.
El control se aplica también a Website e IA. Una marca JSON de contexto no lo
desactiva. Durante la carga real del registro se permite instalar/actualizar
esquema. Los bloqueos compartidos de escritura comercial y exclusivos de
transición serializan operaciones concurrentes; una transacción iniciada antes
del cambio puede terminar antes de que se confirme ese cambio.

Lectura, exportaciones autorizadas y preferencias propias continúan disponibles.
Se permiten tokens y metadatos internos necesarios para visualizar documentos;
no permiten cambiar líneas, importes ni estado. El MVP no habilita gestión de
almacén; ampliar módulos comerciales exige revisar sus mutaciones en este control.

`ejrf.saas.event` conserva base, actor, fecha nativa, acción, estados y fechas
anteriores/nuevas y motivo. Las acciones registradas generan el historial; ni
operadores pueden editarlo o borrarlo por ORM. La administración PostgreSQL
continúa siendo una frontera privilegiada de infraestructura.

Provisioning requiere `-AccessType trial|active`; una prueba requiere `-TrialStart`
y `-TrialEnd` ISO. Valida antes de crear la base. Usa `ejrf_dev` como conexión
administrativa para crear la QA autorizada, nunca `postgres`. Genera claves
distintas por propietario y operador en `.local/provisioning/`, ignorado por Git.
Una base existente se anuncia como EXISTS sin alterarla. `-Resume` se limita a
recuperar un bootstrap QA incompleto; no recrea ni elimina una base.

Las herramientas fijas `ejrf_qa_seed_fixture`, `ejrf_qa_snapshot` y
`ejrf_qa_backdate_trial` exigen operador y nombre de base permitido. La última
solo acepta `ejrf_qa_*`. No permiten seleccionar modelos/métodos arbitrarios.
La semilla QA utiliza un plan contable genérico nativo solo si la base QA carece
de plan y movimientos; no configura fiscalidad dominicana ni altera la de dev.

La validación local usa servicios con filtros exactos, puertos distintos y
`list_db = false`. El filestore nativo conserva un subdirectorio por base.
Esto no sustituye probar routing/HTTPS/hosts con un proxy productivo real.
