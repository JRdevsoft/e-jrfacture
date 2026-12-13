# Principios UX de e-JRfacture

## Objetivo

La persona usuaria debe poder avanzar en su trabajo sin aprender Odoo ni contabilidad. Usar palabras cotidianas, una accion principal clara y el menor numero de pasos razonable.

## Navegacion

- El area privada empieza en **Inicio** y muestra solo accesos que funcionen.
- Las funciones que aun no estan implementadas se identifican claramente como proximas; no se presentan como enlaces.
- Website y Portal son experiencias publicas distintas del area privada.

## Onboarding y perfil

- Preguntar primero por el negocio y su forma de trabajar; los detalles avanzados se dejan para despues.
- Mostrar progreso, permitir volver atras y explicar brevemente los campos requeridos.
- Guardar el perfil en la compania activa. Solo una persona administradora puede modificar la configuracion global.
- Reutilizar logo, colores, nombre legal y contacto estandar de Odoo cuando sean el dato correcto. No duplicar campos estandar.
- Validar los colores y mantener contraste legible.

## Responsive y accesibilidad

- Usar tarjetas apilables y controles tactiles en pantallas pequenas; evitar scroll horizontal.
- Mantener etiquetas visibles, foco de teclado, estados de carga y mensajes de error comprensibles.
- Reducir o eliminar animaciones cuando la persona prefiera movimiento reducido.

## Estados vacios

No inventar cifras ni actividad. Mostrar cero solo cuando provenga de una consulta real; si una funcion o modelo no esta disponible, indicar que llegara en otra etapa.

## Operaciones comerciales

- Los contactos se buscan por nombre, telefono o email y se crean desde formularios cortos dentro del flujo.
- Los productos y servicios usan un catalogo sencillo; el usuario no necesita conocer tipos internos de Odoo.
- Cotizar y vender muestran cliente, articulos, cantidad, precio, subtotal, impuestos y total. Los totales proceden de `sale.order`.
- La venta rapida evita pasos innecesarios y puede usar Consumidor final.
- Las acciones confirmadas explican el resultado con lenguaje humano y conservan el acceso a cotizaciones y ventas recientes.
- Facturación y cobros tienen acciones operativas; DGII real permanece bloqueada.
  El flujo fiscal MOCK conserva avisos explícitos y permisos propios.

## Facturacion y cobros

- Desde una venta confirmada se ofrece "Facturar". La factura queda emitida y publicada usando el flujo contable de Odoo.
- Desde una factura pendiente se ofrece "Registrar cobro". El usuario elige monto y un metodo configurado en efectivo o banco.
- Los valores visibles son Total, Pagado y Pendiente, provenientes de la factura real.
- Los pagos parciales conservan el residual en cuentas por cobrar. Los filtros permiten todas, pendientes, parciales y vencidas.
- Los estados usan lenguaje simple: Pendiente, Parcialmente cobrada, Cobrada y Vencida.

## Facturación electrónica

- En ambiente MOCK se muestra una alerta visible y el estado se identifica como MOCK. Nunca se presenta como aceptación DGII real.
- El usuario comercial ve únicamente el tipo humano, e-NCF, estado y acciones. Los XML y respuestas técnicas quedan disponibles solo para personas autorizadas.
- Un rechazo muestra una explicación útil y exige corrección antes de un nuevo envío.
- La sección técnica no permite convertir manualmente un rechazo o procesamiento en aceptación.

## Website publico

El contenido indexable debe renderizarse con QWeb en el servidor. OWL se reserva para islas interactivas; no convertir el Website en una SPA.

La presencia publica usa `/ejrfacture` para la portada actual y `/tienda` para el catalogo. El propietario puede publicar productos y servicios, elegir pedido, cotizacion o ambos, y mostrar u ocultar precio desde los datos nativos de `product.template`.

Los formularios publicos solicitan solo nombre, empresa opcional, telefono, WhatsApp opcional, email, cantidad y mensaje opcional. Las respuestas dicen "Pedido recibido" o "Solicitud de cotizacion recibida", sin afirmar pagos ni facturacion.

## Regla para cambios futuros

Toda funcionalidad nueva debe evaluarse desde la perspectiva de un usuario que no conoce Odoo ni contabilidad. No exponer funcionalidad avanzada simplemente porque Odoo la tenga disponible; mostrarla solo cuando aporte valor al perfil del negocio.

## Cierre Mandato 08

- Cotizaciones y pedidos permiten abrir, ajustar y confirmar el documento.
- Confirmar una venta abre su detalle para continuar con factura y cobro.
- Clientes, publicación y perfil tienen accesos dentro de e-JRfacture.
- Los guardados y cobros muestran progreso y evitan envíos simultáneos.
- La navegación móvil se distribuye en varias líneas y conserva espacio inferior.
- La vista previa identifica importes estimados; el servidor calcula los definitivos.
- Plantillas del asistente y SCSS compatibles con este entorno Odoo 20.
