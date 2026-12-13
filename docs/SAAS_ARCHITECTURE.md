# Arquitectura SaaS e-JRfacture

## Modelo oficial

La frontera principal de tenant es una base PostgreSQL/Odoo independiente:

- cada cliente tiene una base `ejrf_<slug>`;
- las empresas dentro del tenant comparten esa base y deben gestionarse mediante `company_id`;
- no se crea un `tenant_id` artificial en todos los modelos.

Ejemplo: `comercialabc.example.test` se relaciona conceptualmente con `ejrf_comercialabc`.

## Base por tenant

Ventajas: aislamiento de datos, backup/restore independiente, migraciones controladas y exportacion del cliente.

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
