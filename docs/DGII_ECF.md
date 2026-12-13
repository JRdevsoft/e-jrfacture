# Motor fiscal e-CF

## Arquitectura

El motor está separado en:

- `models/fiscal.py`: metadatos fiscales sobre `account.move` y configuración por `res.company`;
- `ecf_builder.py`: generador QA determinístico;
- `ecf_validator.py`: validación XML estructural, compilación XSD y bloqueo explícito de esquemas oficiales no compilables;
- `ecf_signer.py`: firma QA efímera;
- `dgii_client.py`: adaptador MOCK reemplazable;
- reportes: representación QWeb/PDF y QR QA.

No duplica `account.move`, ni crea una factura contable paralela.

## Ambientes

- `MOCK`: predeterminado, seguro y claramente identificado.
- `PRE-CERTIFICACIÓN`: reservado.
- `CERTIFICACIÓN`: reservado.
- `PRODUCCIÓN`: bloqueado hasta configuración oficial autorizada.

Nunca existe fallback automático a producción.

## Tipos

El módulo modela los tipos oficiales 31, 32, 33, 34, 41, 43, 44, 45, 46 y 47.

Ante un XSD compilable, la validación XSD es obligatoria. Ante e-CF 31, cuyo XSD oficial no compila con lxml/libxml2, el motor solo permite MOCK/desarrollo con una marca técnica explícita de `official-xsd-unavailable-mock`; nunca afirma validación XSD real ni habilita producción fiscal.

## Estados

Pendiente, validación local, listo, enviado, procesando, aceptado, aceptado condicionalmente, rechazado, rechazo MOCK y contingencia. La publicación contable no implica aceptación fiscal.

## Flujo MOCK

Factura publicada -> preparar -> XML QA -> firma QA -> envío MOCK -> TrackID MOCK -> consulta -> estado MOCK.

Las respuestas mock nunca se muestran como aceptación real DGII.
