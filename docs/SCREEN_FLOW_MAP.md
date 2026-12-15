# Inventario de pantallas y flujos — Mandato 08.1

Revisión: 14 de diciembre de 2026; base autorizada: `ejrf_dev`.
39 pantallas/estados del MVP original, más la consolidación de acceso al final.
Se cuentan por separado los
estados de creación, edición y consulta, aunque compartan componente.

La entrada privada es `ejrf_ui.action_ejrf_home`, etiqueta `ejrf_ui.main`, URL
`/odoo/action-ejrf_ui.action_ejrf_home`. Las vistas OWL internas no tienen URL
independiente. **Inicio** permite regresar al panel desde cualquier sección.

Permisos: I = personal interno autenticado; A = administrador de negocio o de
sistema para el perfil; V = permisos nativos comerciales; C = permisos contables;
F = grupo fiscal; S = administrador de sistema; P = cliente Portal propietario.
Los permisos se comprueban en servidor. La visibilidad de una opción no concede acceso.

Evidencia responsive: V = captura real escritorio/375 px; C = revisión de código;
O = interfaz estándar Odoo, sin auditoría visual completa. Los resultados y las
reservas de ejecución se detallan en `MVP_QA_EVIDENCE.md`.

| # | Pantalla | Ruta/acción y acceso | Acciones → destino | Permiso | Modelo principal | Estado UX | Responsive | Observación |
|---|---|---|---|---|---|---|---|---|
| 1 | Login | `/web/login`, enlace Iniciar sesión | Entrar → panel e-JRfacture | Público | `res.users` | Marca oficial, contraseña visible opcional y recuperación | V | Español/English; sin registro libre |
| 2 | Bienvenida | Inicio, negocio sin configurar | Continuar → actividad | A | `res.company` | Breve | V | No altera datos hasta guardar |
| 3 | Tipo de negocio | Paso 2 | Seleccionar/volver → capacidades | A | `res.company` | Opciones humanas | V | Botones con rol radio |
| 4 | Capacidades | Paso 3 | Seleccionar/volver → identidad | A | `res.company` | Sin contabilidad avanzada | V | Opciones no conceden permisos |
| 5 | Identidad | Paso 4 | Nombre, contacto, logo y colores → resumen | A | `res.company` | Nombre único obligatorio en este paso | V | Logo validado en servidor |
| 6 | Completar | Paso 5 | Guardar → dashboard | A | `res.company` | Persistencia probada | V | No vuelve a aparecer tras completar |
| 7 | Dashboard | Inicio | Clientes, artículos, cotizar, vender, cobrar → sección | I + ACL | Modelos nativos | Métricas reales, errores humanos | V | Métricas contables condicionadas a lectura |
| 8 | Clientes | Navegación Clientes | Buscar/editar/crear → misma sección | I + ACL | `res.partner` | Simplificada | V | Busca nombre, teléfono o correo |
| 9 | Crear cliente | Formulario en Clientes | Guardar → listado actualizado | Crear cliente | `res.partner` | Formulario corto; evita doble envío | V | Sin fusión automática privada |
| 10 | Editar cliente | Botón Editar del listado | Guardar → listado | Escribir cliente | `res.partner` | Corregido: ya existe acceso directo | V | Nombre y contacto; compañía validada |
| 11 | Productos | Artículos | Buscar/crear/publicar → listado | ACL producto | `product.template` | Catálogo único | V | Reutiliza variantes nativas |
| 12 | Crear producto | Nuevo artículo, tipo Producto | Guardar → listado | Crear producto | `product.template` | Campos comerciales | V | Impuestos nativos del entorno |
| 13 | Servicios | Artículos, etiqueta Servicio | Buscar/publicar → listado | ACL producto | `product.template` | Mismo catálogo | V | No activa inventario físico |
| 14 | Crear servicio | Nuevo artículo, tipo Servicio | Guardar → listado | Crear producto | `product.template` | Tipo explícito | V | Facturable por flujo nativo |
| 15 | Cotizaciones/pedidos | Navegación Cotizaciones y pedidos | Abrir → cotización/venta | Leer ventas | `sale.order` | Corregido: historial navegable | V | Incluye solicitudes web |
| 16 | Nueva cotización | Cotizar | Elegir cliente/líneas, guardar/confirmar → cotización/venta | Crear ventas | `sale.order` | Totales definitivos del servidor | V | Estimación previa claramente indicada |
| 17 | Ajustar cotización | Abrir desde historial | Guardar sobre el mismo documento/confirmar → venta | Escribir ventas | `sale.order` | Corregido: no duplica al guardar | V | Solo borradores de la compañía activa |
| 18 | Venta rápida | Nueva venta | Agregar artículos/confirmar → detalle venta | Crear/escribir ventas | `sale.order` | Consumidor final automático | V | Sin selección obligatoria de cliente |
| 19 | Venta confirmada | Ventas o confirmación | Facturar → factura | Leer ventas + crear factura | `sale.order` | Corregido: continuidad directa | V | Lista y detalle comparten sección |
| 20 | Facturas | Detalle de venta, sección Ventas | Consultar factura → detalle/cobro | Leer contabilidad | `account.move` | Integrada en la venta | V | No hay listado propio separado de facturas |
| 21 | Detalle factura | Venta facturada | Ver total/pagado/pendiente → cobro | Leer contabilidad | `account.move` | Lenguaje comercial | V | Montos en moneda de la factura |
| 22 | Registrar cobro | Factura con saldo | Monto/método/confirmar → saldo actualizado | Asistente nativo de pagos | `account.payment.register` | Carga y bloqueo de doble envío | V | Sin diarios disponibles explica requisito |
| 23 | Cuentas por cobrar | Cobros | Filtrar → saldos; Ventas → cobrar | Leer contabilidad | `account.move` | Pendientes/parciales/vencidas | V | Todas significa todos los saldos abiertos |
| 24 | Website negocio | `/negocio` | Catálogo/cotizar/Mi cuenta → destino público | Público | `website`, `res.company` | Marca del negocio | V | QWeb, sin SPA |
| 25 | Catálogo | `/tienda` | Buscar/paginar/abrir → artículo | Público | `product.template` | Publicación y compañía filtradas | V | 12 artículos por página |
| 26 | Producto público | `/tienda/articulo/<id>` | Pedido/cotización → confirmación | Público, artículo publicado | `product.template` | Precio y formulario sencillos | V | Precio no controlable desde navegador |
| 27 | Servicio público | Misma ruta, tipo Servicio | Solicitar → formulario | Público, artículo publicado | `product.template` | Se presenta como servicio | V | Modo pedido/cotización validado |
| 28 | Pedido web | POST `/tienda/pedido` | Enviar → recibido | Público + CSRF | `sale.order` | Evita doble submit | V | Origen `web_order`; aún no es venta confirmada |
| 29 | Solicitud cotización | `/tienda/cotizacion` GET/POST | Elegir artículo/contacto → recibido | Público + CSRF | `sale.order` | Corregida solicitud general sin artículo | V | Solo artículos disponibles para cotización |
| 30 | Solicitud recibida | Respuesta de POST válido | Volver → catálogo | Público | `sale.order` | Mensaje humano | V | No afirma pago ni aceptación fiscal |
| 31 | Portal inicio | `/my`, login del cliente | Documentos → detalle propio | P | `res.partner` | Estándar | O | Autenticación y permisos nativos |
| 32 | Portal cotizaciones/pedidos | `/my/quotes`, `/my/orders`, `/my/orders/<id>` | Leer documentos propios → Portal | P | `sale.order` | Estándar | O | IDOR probado por HTTP con IDs ajenos |
| 33 | Portal facturas | `/my/invoices`, `/my/invoices/<id>` | Leer factura propia → Portal | P | `account.move` | Estándar | O | IDOR probado por HTTP |
| 34 | Configuración negocio | Configuración en navegación privada | Ajustar/cancelar → dashboard | A | `res.company` | Reutiliza asistente breve | V | Administrador negocio sin privilegios sistema |
| 35 | Empleados | Navegación Empleados | Crear con rol → equipo | A | `res.users` | Datos mínimos; roles permitidos | V | Sin privilegios globales; cambios posteriores por operador |
| 36 | Facturación electrónica | Formulario nativo factura, pestaña propia | Preparar/enviar/consultar MOCK → estado | F + ACL factura | `account.move` | Aviso MOCK; resultados protegidos | C | RI por reporte `ejrf_ecf.ejrf_ecf_report` |
| 37 | Asistente IA | Botón flotante | Consultar/proponer/confirmar/cancelar → historial local | I + permiso de herramienta | `ejrf.ai.assistant` | OWL 20 corregido; datos legibles | V | Historial de sesión; auditoría en servidor |
| 38 | Configuración IA | Formulario estándar compañía, grupo propio | Habilitar Mock/límites → guardar | S | `res.company` | Controles explícitos | V | Externo permanece NOT_CONFIGURED |
| 39 | Publicación de artículos | Tarjeta de Artículos | Elegir modo/publicar/retirar → catálogo | Escribir producto | `product.template` | Sin formulario técnico obligatorio | V | No duplica catálogo |

```text
LOGIN → ONBOARDING (solo primera vez) → INICIO
  ├─ CLIENTES → crear/editar → COTIZAR
  ├─ ARTÍCULOS → producto/servicio → publicar → CATÁLOGO
  ├─ COTIZAR → guardar → historial → abrir/ajustar → confirmar
  ├─ NUEVA VENTA → Consumidor final → artículos → confirmar
  ├─ VENTAS → detalle → FACTURAR → COBRAR parcial/completo
  │                              └→ sin pago/saldo → CUENTAS POR COBRAR
  ├─ CONFIGURACIÓN → guardar/cancelar → INICIO
  └─ ASISTENTE → propuesta concreta → confirmar/cancelar → resultado

WEBSITE → CATÁLOGO → PRODUCTO → PEDIDO WEB (borrador)
  → Cotizaciones y pedidos → abrir → confirmar VENTA → FACTURA
WEBSITE → SERVICIO/SOLICITUD GENERAL → COTIZACIÓN WEB
  → Cotizaciones y pedidos → ajustar → confirmar VENTA → FACTURA

PORTAL → documentos propios (IDs ajenos no conceden acceso)
FACTURA → e-CF MOCK → XML → XSD según tipo soportado
  → firma QA → envío MOCK → TrackID MOCK → consulta MOCK → RI QA
```

## Consolidación 08.1 — 14 de diciembre de 2026

| Pantalla | Ruta | Flujo y alcance |
|---|---|---|
| Corporativa | `/ejrfacture` | Inicio, Soluciones, Acerca de, Contacto, Iniciar sesión; CTA a contacto |
| Acerca de | `/acerca-de` | Descripción, eslogan, contacto y crédito José Rijo |
| Contacto | `/contacto` | WhatsApp, teléfono y email oficiales; sin dominio inventado |
| Cliente | `/mi-cuenta` → `/web/login?redirect=/my` | Mi cuenta; documentos propios mediante Portal nativo |
| Invitación opcional | `/mi-cuenta/solicitar` | Tras solicitud, aviso en el documento de esa sesión; invitación gestionada por negocio/operador |
| Recuperación | `/web/reset_password` | Flujo estándar; entrega SMTP pendiente de infraestructura |
| Idiomas | Selector público / selector privado | Website estándar y preferencia `res.users.lang` |

`/` redirige a la homepage configurada: corporativa en desarrollo y `/negocio`
en tenants provisionados. `/tienda` es catálogo y no una segunda portada.
Los antiguos `/contactus` y `/aboutus` tienen redirect 301.
El diagrama completo de acceso controlado está en `SAAS_ARCHITECTURE.md`.

## Ciclo SaaS — Mandato 09

| Entrada | Estado | Resultado |
| --- | --- | --- |
| Login del negocio | TRIAL | Panel habitual y aviso discreto al propietario con fecha exacta |
| Panel | TRIAL, 7/3/1 días | Visibilidad progresiva del aviso; operación normal |
| Login del negocio | TRIAL_EXPIRED / SUSPENDED | Consulta, documentos, exportaciones permitidas y contacto de reactivación |
| Venta/cotización/factura/cobro | Limitado | Acción deshabilitada y validación de servidor con mensaje humano |
| Tienda del negocio | Limitado | Catálogo visible; formularios comerciales ocultos y POST bloqueado |
| Portal | Cualquier estado | Consulta de documentos propios con reglas nativas |
| Acceso SaaS, solo operador | Cualquier estado | Contrato local, diálogo de gestión e historial inmutable |

Activar o extender devuelve las funciones al mismo usuario y documentos sin
recrear tenant. La corporativa, branding, login e idiomas aprobados se conservan.
