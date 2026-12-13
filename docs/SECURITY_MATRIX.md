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
| Usuarios | Crea/activa/asigna rol negocio | No | No | No | No |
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

## Asistente IA

El asistente IA hereda esta matriz. Toda herramienta requiere permiso Odoo real y queda limitada a la compañía activa. Nivel 2 y nivel 3 requieren confirmación. El asistente no recibe privilegio superusuario ni acceso a bases SaaS distintas.
