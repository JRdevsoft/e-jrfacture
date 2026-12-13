# Aceptación MVP — Mandato 08

Fecha: 13 de diciembre de 2026. Base inicial limpia: `3935b26`.
Decisión: **MVP_READY_WITH_EXTERNAL_DEPENDENCIES**.

El flujo comercial y los límites de seguridad comprobados permiten preparar un
despliegue controlado. No se desplegó ni se autorizó fiscalidad real. La aprobación
del entorno destino requiere los gates de `PRODUCTION_CHECKLIST.md` y las reservas
de ejecución indicadas aquí. READY se refiere al alcance MVP probado, no a una
certificación fiscal ni a una afirmación de ausencia universal de defectos.

| Área | Estado | Evidencia | Reserva |
|---|---|---|---|
| Onboarding | READY | Navegador desde negocio sin configurar; persistencia y rol admin en tests | Perfil sobre compañía QA; no base nueva |
| Dashboard | READY | Navegador, datos nativos y prueba de día local/cobros Odoo 20 | Medición con dataset pequeño |
| Clientes | READY | Crear, buscar, editar y seleccionar en navegador | No fusión privada automática por nombre |
| Productos | READY | Crear, buscar, vender y publicar en navegador | Impuestos nativos configurados en QA |
| Servicios | READY | Crear, cotizar, vender y publicar; solicitud pública | Sin inventario físico |
| Cotización | READY | Guardar, reabrir, ajustar y confirmar; test preserva descuento nativo | Interfaz comercial simplificada |
| Venta | READY | Consumidor final y venta con cliente; detalle inmediato | Sin pasarela de pago externa |
| Factura | READY | Documento nativo publicado, cliente/compañía/total y vínculo comercial | Parámetros contables QA no certifican configuración dominicana |
| Pago | READY | Cobro parcial y total en navegador y tests | Métodos de efectivo/banco existentes |
| CxC | READY | Residual parcial, filtros, saldo cero al completar | Consulta de saldos de la compañía activa |
| Website | READY | Anónimo, branding, catálogo, búsqueda y fichas de producto/servicio | TLS/DNS/proxy reales pendientes |
| Pedido | READY | Público → borrador con origen → venta → factura, navegador | El visitante no confirma ni paga |
| Cotización web | READY | Servicio → solicitud → ajuste/venta → factura | Revisión humana del negocio |
| Portal | READY_WITH_RESERVATION | HTTP: propietario accede, IDs ajenos no revelan documentos | No auditoría visual móvil completa de pantallas estándar Portal |
| e-CF | READY_WITH_RESERVATION | E31 MOCK completo, firma verificada, TrackID, estados y RI HTML; 15 hashes oficiales coinciden | Sin DGII real; E31 sin XSD PASS; generador QA 32-47 bloqueado al fallar XSD; PDF RI NOT_RUN |
| SaaS | READY_WITH_RESERVATION | Arquitectura/host filter revisados; drill histórico en `SAAS_QA_DRILL.md`; módulos actuales actualizados | Provisioning y aislamiento entre bases actuales NOT_RUN por restricción a `ejrf_dev`; filtro/proxy reales pendientes |
| Backup | READY_WITH_RESERVATION | Dump de `ejrf_dev` + filestore + metadata; catálogo de 10.017 entradas leído por `pg_restore --list` | No restore actual; backup smoke con servidor activo no prueba copia consistente |
| IA | READY_WITH_RESERVATION | Mock, ciclo comercial, permisos, cancelación HTTP y acción confirmada por navegador | Externo sin transporte; historial visible de sesión; no prueba de desinstalación |

Regresión: **49 métodos de prueba distintos; 49 PASS funcionales, 0 FAIL,
7 errores ambientales de teardown, 0 skips**. El proceso Odoo sale con error por
esas siete limpiezas Windows: no se presenta como suite completamente verde.
Se repitió además un método fiscal reforzado, PASS, con el mismo error ambiental.
Comandos y evidencias están en `MVP_QA_EVIDENCE.md`.

No se observan BLOCKER ni HIGH internos pendientes en el alcance probado.
Los tipos fiscales modelados no equivalen a generadores productivos certificados.
El único recorrido fiscal completo aceptado para este cierre es E31 MOCK/desarrollo.

Reservas de despliegue: autorización/base de destino; prueba de provisioning,
aislamiento y restore actuales; infraestructura TLS/DNS/proxy y secretos; control
de localización contable/fiscal; entorno sin el error de filestore; motor y prueba
de PDF si se necesita entrega impresa. SMTP solo si se requiere correo saliente.
DGII real e IA externa permanecen bloqueadas. Pasarelas externas no son requisito
de los cobros manuales incluidos en el MVP.
