# Tienda publica

## Publicacion

La tienda usa `website_sale` y `product.template`. Desde el formulario de un producto o servicio:

- marque el articulo como publicado en el Website;
- seleccione el Website adecuado;
- elija venta directa, cotizacion o ambos;
- decida si se muestra el precio.

No se crea otro catalogo ni otro motor de ventas.

## Rutas

- `/ejrfacture`: corporativa e-JRfacture, con contacto y solicitud de información.
- `/negocio`: portada del negocio con su identidad propia.
- `/acerca-de` y `/contacto`: información corporativa real.
- `/mi-cuenta`: entrada de cliente al Portal, con login separado visualmente.
- `/tienda`: catalogo publico, busqueda y categorias.
- `/tienda/articulo/<id>`: detalle publico.
- `/tienda/cotizacion`: solicitud general o por articulo.

En desarrollo se usa la ruta `/tienda`. En una instalacion SaaS posterior puede resolverse a un dominio por tenant sin cambiar el flujo interno.

## Pedidos y cotizaciones

Los pedidos y solicitudes crean `res.partner` y `sale.order`. El campo `ejrf_web_origin` identifica:

- `web_order`: pedido web;
- `web_quote`: solicitud de cotizacion web.

El navegador no fija precios ni puede cambiar estados comerciales. Los totales los calcula Odoo.

## Clientes y Portal

Un visitante puede expresar interes sin iniciar sesion. Los datos existentes se reusan solo por coincidencia exacta de email o telefono dentro de la compania; no se fusionan contactos ambiguos.

Los usuarios autorizados pueden consultar documentos mediante el Portal de Odoo.
