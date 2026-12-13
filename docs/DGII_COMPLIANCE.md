# Cumplimiento y modelo SaaS DGII

## Alcance seguro

El módulo `ejrf_ecf` proporciona preparación técnica, separación fiscal, firma QA, auditoría y Mock DGII. No afirma certificación DGII ni aceptación fiscal real.

La generación oficial de e-CF queda bloqueada hasta que existan:

- XSD oficiales vigentes cargados y compilables en el motor principal;
- documentación técnica oficial versionada;
- autorización/certificación del emisor;
- certificado o servicio remoto autorizado;
- credenciales de pre-certificación/certificación o producción.

## Certificados

No se almacenan certificados privados ni contraseñas en archivos versionados. El modo QA genera una llave RSA 2048 y certificado X.509 efímero de un solo uso, claramente marcado como TEST/Development. No representa un certificado DGII real.

El modelo SaaS futuro puede usar:

- **Modelo A:** firma dentro de infraestructura del titular del certificado;
- **Modelo B:** servicio remoto autorizado compatible con el reglamento aplicable.

La custodia o manipulación de certificados de clientes debe revisarse contra el Reglamento 587-24 y requerimientos vigentes antes de habilitar producción.
