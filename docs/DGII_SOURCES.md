# Fuentes DGII

Fecha de revisión: 13 de diciembre de 2026.

Fuente principal: https://dgii.gov.do/cicloContribuyente/facturacion/comprobantesFiscalesElectronicosE-CF/Paginas/documentacionSobreE-CF.aspx

| Archivo oficial | Versión | SHA-256 |
|---|---|---|
| e-CF 31 v.1.0.xsd | v1.0 | 6f2909a93d84919518d2ae3c77fead4b35c3e8c95996b8af67b0040c2e2be298 |
| e-CF 32 v.1.0.xsd | v1.0 | 151676df03c61335b4ac1eca97f99395488d57ea92793b49353602871e651f3c |
| e-CF 33 v.1.0.xsd | v1.0 | 087cd71beba11c19cf548e22b96363cb4aa210dc6f5c3c8a62122a42c88d2866 |
| e-CF 34 v.1.0.xsd | v1.0 | 6c62ebabdea9a6f6d62ae85d9e1c2eb788f44f3f0b61945fe116700c4eaac2da |
| e-CF 41 v.1.0.xsd | v1.0 | eae1993c637375bc1cbe80932411d87f5680cd54e77e4d1b2752d72a6c8b2ab3 |
| e-CF 43 v.1.0.xsd | v1.0 | 776f030980c2c50cf0221e9263c55f367c8631727adff00ab45e2c7c1abafc52 |
| e-CF 44 v.1.0.xsd | v1.0 | 19834f37a9f0e2db40f00c80d07c2bf92f9019f23474480f32cef1ba06af4e67 |
| e-CF 45 v.1.0.xsd | v1.0 | 030492cc8ef7d1a09a89b16b241f8e5c4920dfd09c0b629b1db8e68406ecd6ca |
| e-CF 46 v.1.0.xsd | v1.0 | e7f8613ade25c7efb88e84d34d7c0ad330d1b22238ad9ef90c80aed01911d67b |
| e-CF 47 v.1.0.xsd | v1.0 | 14daf18f52f63dd80e439a18fb60a102d74e71243ee90ee253367f61ce8e1994 |
| RFCE 32 v.1.0.xsd | v1.0 | 6aad535875661b05eef072963295202fc94b3b320b257791feb8d3c39a5f8ee6 |
| ARECF v1.0.xsd | v1.0 | c6d186167159110959eb3f54706ecc7462ad9128fc2c3e03440c8352b1c66f10 |
| ANECF v.1.0.xsd | v1.0 | af2e6a16c2900dfa55264d6ebec58ccbbbb25c1eb9821ee18ccc44fc142d0e78 |
| ACECF v.1.0.xsd | v1.0 | 072f65de202df8ec136a8d4493e0592172690a4e181047245401cc2e7b23c095 |
| Semilla v.1.0.xsd | v1.0 | bebef2033c930a30c8cef45b513db00403423125a7f3f48e100a73e3e355f67e |

## Diagnóstico técnico exacto

Los 15 esquemas fueron compilados con lxml/libxml2. Ningún archivo contiene `xs:import`, `xs:include`, `xs:redefine` ni `schemaLocation`; no existe una dependencia faltante que resolver.

e-CF 31, RFCE 32 y ACECF contienen defectos internos que impiden la compilación con el motor principal. Los archivos oficiales originales se conservaron sin modificación y sus hashes no cambiaron.

Los nueve e-CF 32-47 restantes compilan con el motor principal; ARECF, ANECF y
Semilla también. El diagnóstico completo está en `DGII_XSD_STATUS.md`.

Mandato 08: se volvió a leer la página oficial y se descargaron en memoria sus
15 enlaces XSD; los 15 SHA-256 coinciden con este inventario, sin reemplazar
archivos. El portal identifica E31/E32 como v1.0 modificados el 16/10/2025,
RFCE el 20/06/2023 y ACECF el 21/12/2022. La comprobación local reproducible es
`scripts/audit-xsd.py`; la comparación en red se conserva en
`logs/mvp-official-xsd.json`. No se cambiaron reglas, tasas ni cálculos fiscales.

| Documento | Estado | Origen oficial | Uso en e-JRfacture |
|---|---|---|---|
| Portal de Certificación DGII | Consultado | https://ecf.dgii.gov.do/certecf/portalcertificacion/ | Confirma que la certificación requiere credenciales autorizadas; no se accedió con datos reales. |
| Facturador Gratuito DGII | Consultado | https://fg.dgii.gov.do/ecf/portalfg | Identifica la herramienta oficial de referencia; no sustituye especificaciones técnicas ni XSD. |
| Sitio institucional DGII | Consultado | https://www.dgii.gov.do/ | Se verificó disponibilidad institucional. Los enlaces técnicos públicos exactos no estuvieron disponibles sin autenticación. |

La indisponibilidad de enlaces documentada en una fase inicial quedó superada
para los XSD: existen 15 originales oficiales verificados. Esto no implica
certificación del generador, de la firma QA ni del transporte MOCK.

Antes de activar producción, el responsable autorizado debe descargar desde el portal oficial vigente los documentos requeridos y registrar versión, fecha de publicación/modificación y licencia de uso.
