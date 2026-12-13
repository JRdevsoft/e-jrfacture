# Evidencia de auditoría MVP

Fecha local: 13 de diciembre de 2026, America/Santo_Domingo.
Checkpoint de partida: `3935b26`; árbol inicialmente limpio. Se leyeron AGENTS,
README, arquitectura, SaaS, matriz de seguridad, fiscal/XSD y asistente IA antes
de cambiar archivos. No se modificó `.runtime/odoo`, no se desplegó y no se hizo push.

## Entorno y límite de ejecución

Windows, Python del proyecto 3.14, Odoo 20, PostgreSQL 19, `ejrf_dev`.
Todas las operaciones explícitas de datos de esta auditoría se dirigieron a
`ejrf_dev`. No se crearon, restauraron ni consultaron datos de otros tenants.
El límite de `AGENTS.md` prevaleció sobre el drill genérico solicitado.

Las pruebas usaron datos QA identificados. La historia inicial completó un
onboarding no finalizado en la compañía de desarrollo; no creó una base nueva.
Los fixtures automatizados son transaccionales. Los documentos contables de la
historia de navegador se conservan como evidencia QA, sin borrar facturas ni pagos.
Se retiraron de la web los dos artículos publicados y se restauró IA deshabilitada.

## Regresión reproducible

Con el servidor HTTP normal detenido y el cliente PostgreSQL en PATH:

```powershell
.venv/Scripts/python.exe scripts/run-odoo.py --config config/odoo.dev.conf -d ejrf_dev --db-filter '^ejrf_dev$' --no-database-list -u ejrf_core,ejrf_commerce,ejrf_ui,ejrf_website,ejrf_ecf,ejrf_ai --test-enable --test-tags '/ejrf_core,/ejrf_commerce,/ejrf_website,/ejrf_ecf,/ejrf_ai' --stop-after-init --http-port 8079 --logfile logs/mvp-regression-verified.log
```

| Suite | Métodos funcionales | PASS | FAIL |
|---|---:|---:|---:|
| core | 4 | 4 | 0 |
| commerce | 15 | 15 | 0 |
| ecf | 9 | 9 | 0 |
| ai (transacción + HTTP) | 14 | 14 | 0 |
| website (modelo + HTTP Portal/CSRF) | 7 | 7 | 0 |
| Total | 49 | 49 | 0 |

Odoo informa `49 post-tests`, `0 failed, 7 error(s)`. Los siete errores son
exclusivamente `tearDownClass → _gc_filestore → os.unlink → PermissionError
[WinError 5]` sobre un archivo temporal de upload. La salida no es cero. No se
desactivó ni parcheó la limpieza del core. Los contadores `odoo.tests.stats`
incluyen hooks y no deben sumarse como número de métodos de prueba.

La prueba fiscal se reforzó después para recorrer de verdad preparar → firmar →
enviar → consultar y renderizar RI HTML, evitando precargar manualmente un estado
listo. Su repetición dirigida consta en `logs/mvp-ecf-chain.log`: un método PASS,
cero fallos, un error ambiental de teardown. Es el mismo método del inventario
de 49, no un caso funcional adicional. Skips en ambos recorridos: 0.

Tras precisar títulos y detalles de confirmación se repitieron los 14 métodos IA:
14 PASS, 0 FAIL, dos errores ambientales de teardown
(`logs/mvp-ai-final-tests.log`). No se suman como pruebas distintas.

Durante el diagnóstico se detectaron y corrigieron un error de carga que usaba un
modelo de seguridad anterior a Odoo 20 y un FAIL de publicación bajo administrador
de negocio. Los logs intermedios se conservan; el resultado anterior no se oculta.

## Recorridos reales de navegador

Edge/Chromium headless con Playwright. Interacciones reales con formularios OWL,
QWeb, login y administración estándar; no se reemplazó el backend por respuestas
simuladas. Artefactos locales en `logs/mvp-browser/` y scripts QA en `.runtime/`,
ambos fuera de Git. No se guardaron contraseñas ni cookies en la documentación.

`report.json`: onboarding → cliente creado/buscado/editado → producto/servicio →
cotización guardada/reabierta/confirmada → factura → pago parcial → CxC → pago
completo/saldo cero; venta rápida a Consumidor final; Website y catálogo anónimos.

`web-report.json`: publicación de producto/servicio → pedido y cotización anónimos
→ apertura privada → confirmación → factura; solicitud general con selector;
configuración IA y consulta Mock por HTTP. `ai-final-report.json`: tarjeta con
producto concreto → confirmación → retirada web; retirada del servicio y vuelta
al estado IA deshabilitada. No se confunde el primer aviso NOT_CONFIGURED con una
respuesta funcional Mock: esa consulta se ejecutó tras habilitar Mock en QA.

`mobile-report.json`: cobro real de 10,00 sobre factura QA desde 375 px,
estado parcialmente cobrada, residual 277,50; comprobación geométrica de que el
asistente no se superpone al botón Registrar cobro. Capturas de los controles y
resultado tras desplazamiento dentro de la aplicación, no solo del primer viewport.

Las capturas abarcan onboarding, dashboard, clientes, artículos, cotización,
venta rápida, venta confirmada, factura, parcial, CxC, Website, catálogo, fichas,
solicitudes, configuración y asistente, en 1440 px y 375 px. Se inspeccionaron
imágenes reales. Los pares medidos no presentan overflow horizontal del documento.
La navegación móvil pasó de desplazamiento lateral a varias líneas. El asistente
conserva cierre, entrada y confirmación dentro del viewport y el contenido tiene
espacio inferior reservado. Esto no sustituye una auditoría WCAG completa.

Playwright bloqueó los service workers para estabilizar la sesión de navegador;
Odoo registró un error de registro del service worker por ese bloqueo. El sandbox
también denegó recursos externos. Se distinguen de los errores de componente
OWL/SCSS inicialmente encontrados y corregidos. El log HTTP final del smoke no
contiene tracebacks nuevos atribuibles al código propio.

## Seguridad

- Roles sin privilegios de sistema; Consulta lee ventas/CxC y no crea contactos
  por ORM; Ventas no registra pagos sin permisos contables.
- Permisos revalidados al confirmar IA; token de uso único y cancelación HTTP;
  Portal no puede usar chat IA. Registro cerrado y validación de argumentos.
- Multiempresa: contacto de otra compañía, contexto IA y acción fiscal rechazados.
- Portal: HTTP sobre pedido/factura propios y después IDs de otro cliente; sin
  contenido ajeno. Formulario público sin CSRF devuelve 400.
- Campos XML restringidos también por RPC; estado fiscal no se falsifica con
  `write`, `create` ni un contexto JSON que imite autorización interna.
- Controladores públicos filtran Website/compañía/publicación, validan cantidades
  finitas y modo comercial. Savepoints evitan guardar contactos tras error HTTP.
- Revisión propia de `sudo`, QWeb, SQL y shell: no `t-raw`, `innerHTML`, ejecución
  de código de usuario ni SQL concatenado a partir de inputs en addons. Las
  elevaciones nuevas se limitan al perfil validado de compañía accesible.
- `scripts/audit-repository.py` revisa archivos actuales y patrones de secretos
  en el historial Git; no imprime posibles valores. Cero hallazgos en el cierre.

La prueba de prompt injection cubre datos maliciosos tratados como texto y la
ausencia de herramientas destructivas. No se declara una certificación de
seguridad de un proveedor externo, que no está implementado.

## Fiscal y fuentes oficiales

`scripts/audit-xsd.py`: 15 hashes coinciden con el inventario congelado; 12 esquemas
compilan y tres no (E31, RFCE y ACECF). Los nueve esquemas e-CF 32-47 tienen
fixtures estructurales positivos y negativos en la suite. El payload del generador
QA para esos tipos falla XSD y queda bloqueado: no se presenta como emisión
soportada. E31 solo pasa por la excepción explícita MOCK sin XSD PASS.

Comparación en red desde los enlaces de la página oficial: 15 archivos, 15 hashes
coincidentes, cero errores finales (`logs/mvp-official-xsd.json`). Fuente y versiones
en `DGII_SOURCES.md`. No se reemplazaron XSD ni reglas fiscales. Firma QA verifica
y rechaza alteraciones; MOCK entrega TrackID y estado; RI HTML contiene e-NCF y
marca MOCK. RI PDF: NOT_RUN. Los impuestos/moneda QA no son homologación dominicana.

## SaaS, backup y health

Se conserva como histórica, sin repetirla como resultado actual, la evidencia de
`SAAS_QA_DRILL.md`: provisioning, aislamiento y restore anteriores, sin IA.
El script actual instala también IA; este cambio de provisioning solo fue
revisado, no ejecutado en otra base. Se corrigió la plantilla del filtro por host.

Backup actual: `backups/mvp-audit/ejrf_dev-20261213-105448/`, dump de 6.804.327
bytes, filestore y metadata. `pg_restore --list` leyó 10.017 entradas. No se
restauró sobre ninguna base ni se tomó esto como prueba de consistencia con
escrituras concurrentes. Health con `-Database ejrf_dev -RequireAI`: PASS.

## Rendimiento básico observado

Tiempos del servidor (SQL + procesamiento) de recorridos reales; no son tiempos
de render ni prueba de carga. Dataset QA pequeño y cachés en distintos estados.
Muestras en `logs/mvp-performance.json`.

| Operación | Muestras | Mediana | Máximo | Payload máximo |
|---|---:|---:|---:|---:|
| Dashboard comercial | 14 | 0,041 s | 0,212 s | 1.878 bytes |
| Catálogo | 3 | 0,192 s | 0,313 s | 7.831 bytes |
| Búsqueda cliente/artículo | 14 | 0,018 s | 0,055 s | 814 bytes |
| Confirmar venta | 4 | 0,059 s | 0,074 s | 429 bytes |
| Chat IA | 4 | 0,041 s | 0,299 s | 1.993 bytes |

El bundle estándar de backend supera 7 MB sin comprimir y la regeneración inicial
de assets fue lenta. Los RPC propios son acotados, catálogo paginado y búsquedas
limitadas. No se observó un N+1 que justificara cambiar el motor nativo. Las sumas
del dashboard recorren los registros abiertos y necesitan medición con volumen
real antes de prometer escalabilidad. El proxy de destino debe aplicar compresión
y caché de assets; su configuración no fue validada aquí.

## NOT_RUN y reservas

Provisioning nuevo, aislamiento entre dos bases actualizado, restore nuevo,
desinstalación física de `ejrf_ai`, despliegue, proxy/TLS/DNS reales, SMTP,
DGII real, certificados reales, IA externa y RI PDF. La independencia con el
asistente deshabilitado sí se comprobó por navegador y test; desinstalar en la
única base autorizada no era necesario ni seguro para esa comprobación.

Los límites de la prueba visual del Portal estándar y el dataset pequeño se
mantienen explícitos en aceptación. Las dependencias externas no se falsean como
READY productivo. La auditoría termina aquí, sin iniciar desarrollo post-MVP.
