# Arquitectura tecnica

## Proposito

e-JRfacture debe presentar una experiencia comercial simple a propietarios y clientes, mientras reutiliza los modelos y procesos de Odoo 20.

## Stack

- Odoo 20
- PostgreSQL
- Python
- OWL
- QWeb/XML
- JavaScript
- SCSS/CSS
- Odoo Website y Portal

No se permite que interfaces externas accedan directamente a PostgreSQL. La logica comercial, fiscal critica y contable permanece en el backend de Odoo.

## Modulos propios

| Modulo | Responsabilidad |
|---|---|
| `ejrf_core` | Configuracion compartida, perfil del negocio, capacidades y modelos base propios |
| `ejrf_commerce` | Extension del flujo comercial usando los modelos nativos de Odoo |
| `ejrf_ui` | Componentes OWL y recursos privados simplificados |
| `ejrf_website` | Catalogo, experiencia publica y portal de clientes |
| `ejrf_ecf` | Capa aislada para futura facturacion electronica dominicana |
| `ejrf_ai` | Proveedor opcional, herramientas registradas, confirmación y auditoría |

Las dependencias deben ser aciclicas y minimas. Los modulos no deben duplicar modelos de venta, clientes, productos, contabilidad o inventario cuando los modelos nativos son suficientes.

## Separacion frontend/backend

- `ejrf_commerce` contiene y extiende logica comercial server-side.
- `ejrf_ui` implementa la aplicacion privada OWL y registra sus recursos en `web.assets_backend`.
- `ejrf_website` usa controladores HTTP y QWeb server-side, con `web.assets_frontend`, para contenido publico y Portal.
- Website publico no es una SPA: el HTML inicial debe ser indexable y estable. OWL se reserva para interacciones puntuales que aporten valor.
- Ningun calculo fiscal, contable o de seguridad debe depender del navegador.

## Perfil, onboarding y marca

- `res.company` es la fuente del perfil de cada negocio; no se crea un modelo paralelo de empresa.
- Se reutilizan `res.company` y `res.partner` para nombre legal, logo, datos de contacto y colores estandar. Los campos e-JRfacture se limitan a nombre comercial, descripcion, mensaje breve, WhatsApp, tipo de negocio, capacidades y estado del onboarding.
- El perfil y el onboarding usan `env.company`. El administrador de negocio o
  de sistema puede guardar exclusivamente los campos de perfil validados por
  `ejrf_save_onboarding`; la escritura elevada se limita a esa compañía accesible.
  No se concede permiso genérico para editar compañías ni configuración fiscal.
- Las capacidades se guardan como un objeto JSON de claves controladas, extensible por addons. Los clientes no determinan permisos ni reglas del servidor.
- Los colores son hexadecimales de seis digitos validados; la interfaz elige texto de contraste para el color principal.
- `ejrf_ui` ofrece un asistente OWL breve y un panel con conteos reales según
  permisos. Catálogo, crédito y comercio web ya tienen accesos funcionales.
- La corporativa se sirve desde `/ejrfacture`; `/negocio` presenta la identidad
  de la compañía y `/tienda` su catálogo. Las tres rutas usan QWeb.
- El login usa autenticación nativa y plantillas heredadas propias. Español es
  el idioma inicial; textos fuente en inglés y traducciones PO estándar para
  Español/English, sin condicionales por idioma. Las variantes del logo viven
  en `ejrf_core/static/img`, compartidas sin introducir dependencias circulares.
- El propietario crea empleados mediante herramientas de cuentas explícitas,
  con roles y compañía validados; no obtiene escritura genérica sobre usuarios.

## Flujo comercial simplificado

- `ejrf_commerce` reutiliza `res.partner`, `product.template`, `product.product`, `sale.order` y `sale.order.line`; no crea documentos comerciales paralelos.
- Las operaciones privadas se exponen mediante metodos RPC validados en el backend. La interfaz OWL presenta estos metodos sin duplicar el motor de calculo de Odoo.
- Los totales e impuestos se leen de los registros nativos de `sale.order` y `sale.order.line`; el navegador solo presenta los valores calculados por el servidor.
- Las cotizaciones se confirman con `sale.order.action_confirm()`. Las facturas y
  pagos siguen sus acciones separadas y la aceptación fiscal es independiente.
- La venta rapida reutiliza `sale.order` y usa un unico contacto controlado por compania llamado "Consumidor final" cuando no se selecciona cliente.
- Los listados buscan remotamente en el servidor con limite acotado. Las operaciones comprueban compania activa, permiso de lectura/escritura y acceso a los modelos nativos.
- `ejrf_website` usa `website_sale`, `product.template`, `sale.order` y Portal sin crear catalogos, carritos ni cotizaciones paralelos.
- Las rutas publicas `/tienda` y `/tienda/articulo/<id>` renderizan QWeb y filtran siempre por Website y compania. La publicacion usa `is_published`, `website_id`, `sale_ok` y los mecanismos nativos de `website_sale`.
- Los articulos pueden configurarse con modos comerciales `ejrf_web_mode`: pedido directo, cotizacion o ambos. `ejrf_show_web_price` controla la presentacion sin alterar la lista de precios de Odoo.
- Los pedidos y cotizaciones publicos crean `res.partner` y `sale.order` mediante un metodo restringido del backend. El origen se conserva en `ejrf_web_origin` y en `sale.order.origin`.
- La coincidencia conservadora de contactos usa email o telefono exacto dentro de la compania; ante ambiguedad se crea una relacion nueva sin fusionar registros.

## Facturacion, cobros y cuentas por cobrar

- `ejrf_commerce` usa `account.move` para facturas de venta y `account.payment.register` para registrar cobros sobre facturas existentes.
- Las facturas se crean desde `sale.order` mediante el flujo oficial de facturacion de Odoo y se publican con el metodo oficial `action_post`.
- Los pagos parciales y completos se registran mediante el asistente contable estandar. El saldo residual proviene de `account.move.amount_residual_signed`.
- Las cuentas por cobrar consultan facturas de cliente publicadas y sus estados de pago nativos; no mantienen estados paralelos.
- Los metodos de cobro se obtienen de diarios `cash` y `bank` de la compania activa. El navegador no crea diarios ni metodos contables.
- Los metodos RPC verifican compania, permisos y modelo contable antes de crear, publicar o cobrar.

## Estrategia SaaS y tenants

El modelo objetivo utiliza una base de datos independiente de Odoo por tenant. Dentro de un tenant, Odoo puede gestionar varias empresas y sucursales. El entorno local inicial puede usar una sola base de desarrollo.

Los scripts de operaciones provisionan bases independientes e incluyen los seis
addons propios. El Mandato 08 no ejecuta provisioning fuera de `ejrf_dev`, por la
restricción vigente de `AGENTS.md`; el drill anterior tiene alcance explícito.

## Filosofia UX

La interfaz debe evitar tecnicismos internos de Odoo y priorizar objetivos humanos: vender, cobrar, cotizar, entregar y facturar. Los modulos inactivos no deben aparecer como opciones disponibles para el negocio.

## Seguridad

- Usar ACL y reglas de registro donde exista un modelo propio.
- Respetar multi-company y evitar consultas que crucen tenant o compania sin permiso.
- No almacenar secretos en Git.
- No modificar el core de Odoo salvo una excepcion excepcional documentada.
- Mantener la trazabilidad de cambios fiscales y comerciales.

## Principios de desarrollo

- Reutilizar modelos y flujos Odoo existentes.
- Implementar migraciones compatibles y actualizables.
- Mantener modulos y dependencias claros.
- Detectar el entorno real antes de ejecutar.
- No borrar bases o repositorios.
- No representar datos de demostracion como datos productivos.

## Facturacion electronica Dominicana

- `ejrf_ecf` extiende `account.move` y `res.company`; no crea facturas comerciales paralelas.
- Los metadatos fiscales, XML, XML firmado, TrackID, respuestas y contingencias estan separados del estado contable.
- La preparacion y firma oficiales quedan bloqueadas sin XSD oficiales vigentes y configuracion autorizada.
- `MOCK` es el ambiente predeterminado y no puede confundirse con una respuesta DGII real.
- El transporte futuro se implementa mediante adaptadores reemplazables; no se realizan llamadas reales en este repositorio.

## Asistente IA

- `ejrf_ai` es independiente de los módulos comerciales y fiscales.
- El proveedor IA se ejecuta desde servidor.
- La IA solo puede invocar herramientas explícitas registradas.
- Permisos, compañía, confirmación e idempotencia se aplican fuera del proveedor.
- Las propuestas necesitan destinos concretos antes de confirmar; se revalidan
  permisos y se bloquea la confirmación contra ejecuciones concurrentes.
- Odoo 20 usa OWL con `proxy` y `this` en plantillas, e `ir.access` para permisos
  y restricciones por dominio. No se añaden modelos eliminados del core.

