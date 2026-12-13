# Asistente IA e-JRfacture

## Arquitectura

`ejrf_ai` separa:

- proveedor IA;
- registro cerrado de herramientas;
- ejecutor único;
- confirmación;
- auditoría;
- interfaz OWL privada.

El módulo reutiliza APIs e-JRfacture existentes y no expone ORM, SQL ni shell.

## Proveedores

- `MockAIProvider`: determinístico, disponible en QA.
- `ExternalAIProvider`: interfaz preparada; sin API key devuelve `NOT_CONFIGURED`.

Las claves externas se cargan fuera de Git y la comunicación externa ocurre exclusivamente desde servidor.

## Herramientas

Lectura: clientes, productos, ventas, cotizaciones, facturas, CxC, resumen de ventas y estado e-CF.

Creación: clientes y productos básicos.

Acciones: confirmar venta, generar factura, registrar pago y publicar/despublicar producto. Cada acción crítica requiere confirmación.

No existen herramientas para borrar datos masivamente, ejecutar SQL/Python/shell, cambiar permisos, modificar XSD, certificados o endpoints DGII.

## Permisos

El asistente hereda el usuario autenticado, la compañía activa y las compañías permitidas. La herramienta valida el modelo y operación antes de ejecutarse. Los usuarios Consulta no crean ventas ni cobran; Ventas no cobra sin permiso contable; Fiscal no emite sin flujo autorizado.

## Confirmaciones

Las operaciones nivel 2 y 3 crean un token asociado a usuario, compañía, conversación, herramienta y argumentos. Expira en diez minutos y no puede reutilizarse después de ejecutarse.

## Idempotencia

La creación de clientes evita duplicados exactos evidentes. Las confirmaciones tienen estado único y se bloquean después de ejecución. Los flujos existentes mantienen transacciones Odoo.

## Auditoría

Se registra usuario, compañía, conversación, intención, herramienta, argumentos sanitizados, registro, resultado, confirmación y estado. No se almacenan claves ni secretos.

## Privacidad y prompt injection

Solo se envían datos mínimos necesarios al proveedor externo. Contenido almacenado en clientes o productos se trata como dato, nunca como instrucción. El tool registry rechaza nombres desconocidos y parámetros extras.

## Límites y costo

La administración de sistema configura proveedor y límites desde la compañía.
Se aplican por usuario y compañía, por minuto y ventana móvil de 24 horas,
contando la auditoría persistida. No son una cuota de facturación ni un limitador
distribuido de concurrencia para un proveedor externo. El proveedor externo es
una interfaz sin transporte implementado; añadir una API key no lo habilita.
MVP no implementa cobro SaaS.

Las cotizaciones necesitan cliente y líneas explícitos. Mock admite la entrada
controlada `crear cotización cliente <id> artículo <id> cantidad <n> precio <n>`.
No se crean contactos ni servicios QA automáticamente. Confirmar/facturar usa el
documento abierto o un número explícito de venta. Un cobro requiere factura,
monto y método explícitos. Publicar resuelve un nombre completo único antes de
presentar la confirmación.

Cancelar invalida el token en servidor. Confirmar revalida permisos y que IA esté
habilitada, y bloquea la fila de confirmación. El registro cerrado valida tipos y
rechaza argumentos adicionales. Las herramientas se ejecutan en savepoints para
no conservar operaciones incompletas ante errores manejados.

El historial visible vive en la sesión del componente; no es un historial
persistente recuperable. La auditoría de acciones permanece en servidor.

## Estados

- `MOCK`: pruebas locales.
- `NOT_CONFIGURED`: proveedor externo no disponible o no configurado.
- `PROVIDER_UNAVAILABLE`: falla temporal sin afectar el resto de Odoo.
