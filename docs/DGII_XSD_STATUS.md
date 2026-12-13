# Estado de validacion XSD oficial DGII

Fecha de revision: 13 de diciembre de 2026.

Motor principal: lxml 6.2.1 con libxml2 2.11.9.
Validador independiente: .NET 10 XML `XmlSchemaSet` con `XmlSchemaSet.Compile()`.

## Matriz final

| Esquema | Version DGII | SHA-256 | Compila | XML fixture valida | Estado | Motivo |
|---|---|---|---|---|---|---|
| e-CF 31 | v1.0 | `6f2909a93d84919518d2ae3c77fead4b35c3e8c95996b8af67b0040c2e2be298` | No | No probado | OFFICIAL_SCHEMA_INVALID | lxml no puede resolver el tipo `IndicadorServicioTodoIncluidoType`; el nombre declarado en la linea 476 contiene un espacio inicial. El validador .NET independiente lo compila. |
| e-CF 32 | v1.0 | `151676df03c61335b4ac1eca97f99395488d57ea92793b49353602871e651f3c` | Si | PASS | PASS | Compila con lxml; fixture minimo derivado del XSD pasa y `<ECF/>` falla. |
| e-CF 33 | v1.0 | `087cd71beba11c19cf548e22b96363cb4aa210dc6f5c3c8a62122a42c88d2866` | Si | PASS | PASS | Compila con lxml; fixture minimo derivado del XSD pasa y `<ECF/>` falla. |
| e-CF 34 | v1.0 | `6c62ebabdea9a6f6d62ae85d9e1c2eb788f44f3f0b61945fe116700c4eaac2da` | Si | PASS | PASS | Compila con lxml; fixture minimo derivado del XSD pasa y `<ECF/>` falla. |
| e-CF 41 | v1.0 | `eae1993c637375bc1cbe80932411d87f5680cd54e77e4d1b2752d72a6c8b2ab3` | Si | PASS | PASS | Compila con lxml; fixture minimo derivado del XSD pasa y `<ECF/>` falla. |
| e-CF 43 | v1.0 | `776f030980c2c50cf0221e9263c55f367c8631727adff00ab45e2c7c1abafc52` | Si | PASS | PASS | Compila con lxml; fixture minimo derivado del XSD pasa y `<ECF/>` falla. |
| e-CF 44 | v1.0 | `19834f37a9f0e2db40f00c80d07c2bf92f9019f23474480f32cef1ba06af4e67` | Si | PASS | PASS | Compila con lxml; fixture minimo derivado del XSD pasa y `<ECF/>` falla. |
| e-CF 45 | v1.0 | `030492cc8ef7d1a09a89b16b241f8e5c4920dfd09c0b629b1db8e68406ecd6ca` | Si | PASS | PASS | Compila con lxml; fixture minimo derivado del XSD pasa y `<ECF/>` falla. |
| e-CF 46 | v1.0 | `e7f8613ade25c7efb88e84d34d7c0ad330d1b22238ad9ef90c80aed01911d67b` | Si | PASS | PASS | Compila con lxml; fixture minimo derivado del XSD pasa y `<ECF/>` falla. |
| e-CF 47 | v1.0 | `14daf18f52f63dd80e439a18fb60a102d74e71243ee90ee253367f61ce8e1994` | Si | PASS | PASS | Compila con lxml; fixture minimo derivado del XSD pasa y `<ECF/>` falla. |
| RFCE | v1.0 | `6aad535875661b05eef072963295202fc94b3b320b257791feb8d3c39a5f8ee6` | No | No | OFFICIAL_SCHEMA_INVALID | La faceta `pattern` en la linea 122 usa `$` dentro de una clase de caracteres y `(?:...)`; libxml2 la rechaza como expresion regular invalida. El validador .NET independiente lo compila. |
| ARECF | v1.0 | `c6d186167159110959eb3f54706ecc7462ad9128fc2c3e03440c8352b1c66f10` | Si | No aplicable | NOT_APPLICABLE | El archivo compila con lxml y no representa un e-CF 31-47 ni tiene fixture ECF. |
| ANECF | v1.0 | `af2e6a16c2900dfa55264d6ebec58ccbbbb25c1eb9821ee18ccc44fc142d0e78` | Si | No aplicable | NOT_APPLICABLE | El archivo compila con lxml y no representa un e-CF 31-47 ni tiene fixture ECF. |
| ACECF | v1.0 | `072f65de202df8ec136a8d4493e0592172690a4e181047245401cc2e7b23c095` | No | No | OFFICIAL_SCHEMA_INVALID | La faceta `pattern` en la linea 72 usa `(?:20|20)` dentro de la expresion regular y libxml2 la rechaza. El validador .NET independiente lo compila. |
| Semilla | v1.0 | `bebef2033c930a30c8cef45b513db00403423125a7f3f48e100a73e3e355f67e` | Si | No aplicable | NOT_APPLICABLE | El archivo compila con lxml y no representa un e-CF 31-47 ni tiene fixture ECF. |

## Inventario exacto de referencias

Los 15 archivos publicados no contienen `xs:import`, `xs:include`, `xs:redefine` ni atributos `schemaLocation`. No existen dependencias externas de esquema que localizar.

## Dependencias y resolución

No se resolvieron dependencias externas: no existen referencias externas en los archivos. Por tanto no se descargaron ni se registraron paquetes adicionales ni hashes derivados.

## Errores exactos principales

- `e-CF 31`: `element decl. 'IndicadorServicioTodoIncluido', attribute 'type': The QName value 'IndicadorServicioTodoIncluidoType' does not resolve to a(n) type definition., line 18`.
- `RFCE 32`: `Element '{http://www.w3.org/2001/XMLSchema}pattern': The value '\s*(3[01]|[12][$0-9]|0?[1-9])\-(1[012]|0?[1-9])\-((?:19|20)\d{2})\s*' of the facet 'pattern' is not a valid regular expression., line 122`.
- `ACECF`: `Element '{http://www.w3.org/2001/XMLSchema}pattern': The value '(3[01]|[12][0-9]|0?[1-9])\-(1[012]|0?[1-9])\-((?:20|20)\d{2})' of the facet 'pattern' is not a valid regular expression., line 72`.

Los archivos originales se conservaron sin cambios. Los errores anteriores son los que bloquean `XSD PASS` con el motor principal utilizado por e-JRfacture.
