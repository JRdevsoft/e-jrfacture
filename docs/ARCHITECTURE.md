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

Las dependencias deben ser aciclicas y minimas. Los modulos no deben duplicar modelos de venta, clientes, productos, contabilidad o inventario cuando los modelos nativos son suficientes.

## Separacion frontend/backend

- `ejrf_commerce` contiene y extiende logica comercial server-side.
- `ejrf_ui` usa OWL y `web.assets_backend` para el cliente privado.
- `ejrf_website` usa QWeb y `web.assets_frontend` para Website y Portal.
- Ningun calculo fiscal, contable o de seguridad debe depender del navegador.

## Estrategia SaaS y tenants

El modelo objetivo utiliza una base de datos independiente de Odoo por tenant. Dentro de un tenant, Odoo puede gestionar varias empresas y sucursales. El entorno local inicial puede usar una sola base de desarrollo.

La provision automatica de tenants no se implementa en esta fase. Los modulos deben mantenerse sin supuestos de una sola empresa o base compartida, de modo que una capa de provisioning posterior pueda aprovisionar y activar addons sin cambios estructurales mayores.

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

