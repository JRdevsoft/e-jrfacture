# Motor fiscal e-CF

## Arquitectura

El motor está separado en:

- `models/fiscal.py`: metadatos fiscales sobre `account.move` y configuración por `res.company`;
- `ecf_builder.py`: generador QA determinístico;
- `ecf_validator.py`: validación XML local y carga futura de XSD oficiales;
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

El módulo modela los tipos oficiales 31, 32, 33, 34, 41, 43, 44, 45, 46 y 47 sin afirmar que su XML está listo hasta disponer del XSD oficial correspondiente.

## Estados

Pendiente, validación local, listo, enviado, procesando, aceptado, aceptado condicionalmente, rechazado, rechazo MOCK y contingencia. La publicación contable no implica aceptación fiscal.

## Flujo MOCK

Factura publicada -> preparar -> XML QA -> firma QA -> envío MOCK -> TrackID MOCK -> consulta -> estado MOCK.

Las respuestas mock nunca se muestran como aceptación real DGII.
