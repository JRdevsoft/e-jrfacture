# Matriz de permisos e-JRfacture

La interfaz humana se apoya en grupos Odoo reales. Los grupos no sustituyen ACL ni reglas de registros.

| Accion | Admin negocio | Ventas | Facturacion/Cobros | Fiscal | Consulta |
|---|---|---|---|---|---|
| Clientes | Administra | Crea/edita | Crea/edita facturable | Consulta | Lee |
| Productos | Administra | Crea/edita comercial | Lee/edita precio segun permisos | Lee | Lee |
| Cotizaciones | Administra | Crea/aprueba | Consulta | Consulta | Lee |
| Ventas | Administra | Crea/confirma | Confirma/factura segun permisos | Consulta | Lee |
| Facturas | Administra | Crea desde venta segun permisos | Crea/confirma/paga | Consulta/operacion autorizada | Lee |
| Pagos | Administra | Limitado | Administra | No | Lee |
| CxC | Administra | Consulta permitida | Administra | No | Lee |
| Configuracion negocio | Administra | No | No | Solo fiscal autorizado | Lee permitida |
| Usuarios | Crea empleados con roles permitidos | No | No | No | No |
| e-CF | Administra | No | Prepara segun permiso | Opera/reintenta | Lee XML permitido |
| XML fiscal restringido | Administra fiscal autorizado | No | No | Solo permiso fiscal | No |
| Reenvio fiscal | Administra fiscal autorizado | No | No | Solo permiso fiscal | No |
| Website | Administra | Publica catalogo segun permisos | No | No | Lee |

## Grupos existentes

- `ejrf_commerce.group_ejrf_commercial`: capa comercial base.
- `ejrf_commerce.group_ejrf_administrator`: administrador comercial.
- `ejrf_ecf.group_ecf_billing`: facturacion electronica.
- `ejrf_ecf.group_ecf_admin`: administrador fiscal, implica facturacion electronica.

Los privilegios `base.group_system`, `base.group_erp_manager` y acceso a bases no se conceden a administradores de negocio.

El administrador de negocio crea empleados mediante una API explícita: valida
rol, campos, idioma y contraseña y fija la compañía activa. No recibe ACL general
de escritura sobre usuarios. Cambios posteriores de roles/desactivaciones y la
administración técnica permanecen en las pantallas estándar del operador.
`ejrf_provision_owner` y `ejrf_provision_business` exigen usuario de sistema
autenticado; ningún propietario puede invocarlos con éxito.

Consulta obtiene lectura explícita y restricciones globales de mutación en
`ir.access` de Odoo 20. Omitir permisos de creación no basta, pues el grupo interno
ya concede operaciones sobre contactos. Combinado con un rol operativo conserva
las operaciones de ese otro rol; no asignes roles adicionales a una cuenta que
deba mantenerse estrictamente de consulta.

XML, XML firmado y respuesta fiscal requieren grupo fiscal incluso por RPC. El
estado, TrackID y resultados fiscales solo cambian mediante los métodos privados
del flujo autorizado. La compañía activa se valida también en e-CF.

## Asistente IA

El asistente IA hereda esta matriz. Toda herramienta requiere permiso Odoo real y queda limitada a la compañía activa. Nivel 2 y nivel 3 requieren confirmación. El asistente no recibe privilegio superusuario ni acceso a bases SaaS distintas.
