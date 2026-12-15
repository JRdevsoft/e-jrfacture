# Evidencia Mandato 08.1

Fecha: 14 de diciembre de 2026, America/Santo_Domingo.
Partida: `acc5026`. No se reconstruyó el MVP, no se modificó el core de Odoo
ni se operaron bases distintas de `ejrf_dev`. No hubo despliegue ni push.
El cambio previo de la plantilla productiva se conservó en un parche local
privado y se restauró la versión del checkpoint, con autorización del propietario.

## Identidad y rutas

Logo original provisional versionado sin rediseño. Variantes WebP transparentes
de 900×300, 540×180 y 360×120; favicon PNG de 128×128 con la marca proporcional.
Conversión reproducible con `scripts/prepare-branding.py`.

La corporativa usa `/ejrfacture`, `/acerca-de` y `/contacto`, con el eslogan y
contacto oficiales. Acerca de incluye el crédito José Rijo; el login no lo muestra.
El sitio del negocio conserva su marca en `/negocio` y `/tienda`. `/` redirige a
la homepage configurada. `/shop`, `/contactus` y `/aboutus` redirigen al destino
consolidado. El entorno es local; no hay un dominio productivo asignado.

`/web/login` distingue acceso de negocio y acceso de cliente según el destino.
`/mi-cuenta` conduce al acceso Portal y `/my` a documentos propios. La autenticación,
CSRF, invitaciones y recuperación reutilizan Odoo. El alta libre queda cerrada.

## Pruebas automatizadas

Log de cierre: `logs/m081-regression-final.log` (local, ignorado por Git).
Resultado final: 58 métodos, cero fallos y cero errores, salida 0.

| Suite | Métodos |
|---|---:|
| Core / onboarding | 4 |
| Comercio / cuentas / roles | 20 |
| Website / acceso / Portal | 11 |
| e-CF existente | 9 |
| IA Mock / permisos / HTTP | 14 |
| Total | 58 |

Se comprobó provisioning mínimo dentro de una transacción de `ejrf_dev`,
propietario sin grupos de sistema, cinco roles de empleados, rechazo de campos
o grupos inyectados, aislamiento de compañía y denegación de gestión a Portal.
El grupo Fiscal se identifica como Fiscal aunque implique Facturación / Cobros.
El propietario nuevo recibe onboarding pendiente; no se exige información fiscal.

Portal se probó por HTTP con cuenta temporal transaccional: pedidos y facturas
propios, IDs ajenos rechazados, acceso administrativo y herramientas de empleados
denegados, cierre de sesión y nuevo acceso correctos. Signup libre devuelve 404;
formularios públicos sin CSRF devuelven 400. Login incorrecto muestra un mensaje
humano en español. No se modificaron reglas ni esquemas fiscales.

Los recorridos intermedios identificaron incompatibilidades de API de Odoo 20,
referencias/marcadores de PO perdidos durante generación, idioma del mensaje de
error y contexto Website de logout. Se corrigieron y se repitieron los casos
afectados. La última regresión completa es la referencia de cierre.

## Navegador y revisión visual

Edge/Chromium mediante Playwright, backend real. Evidencia local en
`logs/m081-browser/report.json` y capturas ignoradas. Se revisaron imágenes reales
de login, landing, header y Acerca de en 1440 px y 375 px, además del área privada.
La última consolidación visual incorpora la interfaz del asistente en ambos idiomas.
Resultado consolidado: 21 recorridos PASS, 52 capturas/verificaciones en 1440/375 px,
cero overflow horizontal del documento y cero errores de componentes registrados.
El control adicional de altura reducida conserva el botón de acceso alcanzable.
HTTP final: ocho rutas públicas verificadas, cuatro redirects verificados,
rol QA correcto y artículos QA retirados. Health con `-Database ejrf_dev -RequireAI`:
PASS. Odoo local queda funcionando sobre `ejrf_dev`.

Cuenta QA principal: acceso al panel, configuración guardada, empleados y cinco
roles, cambio de idioma de ida y vuelta, clientes, producto/servicio, cotización,
venta, factura y venta rápida. El rol se verificó mediante la herramienta de acceso:
propietario, sin administración de sistema ni de usuarios globales.

Visitante anónimo: catálogo → producto → pedido; servicio → cotización; recepción
confirmada y Portal opcional después de la operación. Solicitar invitación deja
una nota en el documento de esa misma sesión; no concede acceso por un correo
sin verificar. Los dos artículos QA se retiraron de la web después del smoke.
Los documentos comerciales de prueba se conservaron como evidencia.

Se verificaron geometría sin overflow horizontal, mostrar/ocultar contraseña,
tabulación y desplazamiento con altura reducida de 375×450. Esa altura simula un
área reducida; no se probó teclado de un dispositivo físico ni se declara auditoría
WCAG completa. El asistente permaneció deshabilitado en el negocio; Mock y sus
permisos se probaron en la suite transaccional/HTTP. Su interfaz usa PO estándar;
el comportamiento y las sugerencias del proveedor Mock se conservan.

## Internacionalización y seguridad

Español predeterminado y English seleccionable en login, Website y panel privado.
Textos fuente canónicos en inglés y PO estándar, con referencias y marcadores
`odoo-python`/`odoo-javascript`. La interfaz opcional del asistente también está
localizada; no hay condicionales de traducción por idioma en el producto.

Los placeholders de identidad/contacto públicos se retiraron. El onboarding
sustituye el nombre genérico de compañía únicamente cuando sigue siendo un
placeholder; conserva nombres legales existentes. No se reemplazó marca de cliente.
El archivo humano de acceso no se usa para startup, configuración ni funcionamiento.

Auditoría de fuentes, XML, secretos actuales e historial; comprobación exacta de
que los datos privados de acceso no aparecen en contenido versionado ni historial.
Las variantes y el logo original se incluyen en Git; los artefactos QA quedan fuera.

## Límites reales

No se ejecutó provisioning en otra base por la restricción de `AGENTS.md`.
El transporte local autenticado del script se revisó y su herramienta de negocio
se probó transaccionalmente; no equivale a un drill nuevo de tenant independiente.
SMTP no configurado/verificado: recuperación e invitaciones conservan el flujo
estándar, pero no se afirma entrega real de correos. Sin despliegue/DNS/TLS nuevo.

En Windows persisten mensajes INFO de GC de adjuntos sobre archivos de solo lectura.
Se quitó ese atributo a un upload temporal que impedía el teardown y se ejecutó con
acceso al directorio protegido de sesiones; no se alteraron permisos de sesiones
ni código core. El resultado final de pruebas es cero errores, sin ocultar esos logs.
