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

Cada compañía puede configurar proveedor, modelo lógico, solicitudes por minuto/día y tamaño máximo de mensaje. MVP no implementa cobro SaaS.

## Estados

- `MOCK`: pruebas locales.
- `NOT_CONFIGURED`: proveedor externo no disponible o no configurado.
- `PROVIDER_UNAVAILABLE`: falla temporal sin afectar el resto de Odoo.
