# Checklist de produccion e-JRfacture

## Estado

Este checklist se aplica al destino de producción, no a la base QA. No se
desplegó. Los checks locales no autorizan exposición a Internet ni emisión
fiscal real. Los resultados están en `MVP_ACCEPTANCE.md` y `MVP_QA_EVIDENCE.md`.

Localmente se comprobaron los seis addons, flujo comercial y cobros, Website,
Portal con IDOR, Mock IA, e-CF MOCK, health y backup smoke. Provisioning/restore
nuevos no se ejecutaron por la restricción vigente a `ejrf_dev`.

## Infraestructura

- [ ] PostgreSQL dedicado y respaldado
- [ ] Odoo detras de HTTPS y reverse proxy
- [ ] DNS/subdominios aprobados
- [ ] `dbfilter` probado
- [ ] `list_db = false`
- [ ] Database Manager bloqueado fuera de administracion
- [ ] `proxy_mode = true`
- [ ] longpolling/WebSocket configurados
- [ ] limites y workers ajustados al servidor

## Seguridad

- [ ] master password fuerte y secreto
- [ ] secretos fuera de Git
- [ ] ACL y reglas de registros probadas
- [ ] backup/restore probado
- [ ] logs sin secretos
- [ ] usuarios de negocio sin `base.group_system`

## Aplicacion

- [ ] modulos criticos instalados
- [ ] smoke tests PASS
- [ ] Website y Portal probados
- [ ] facturas y pagos probados

## Fiscal

- [ ] emisor autorizado
- [ ] RNC y certificados independientes por tenant
- [ ] ambiente DGII aprobado
- [ ] secuencias fiscales verificadas
- [ ] XSD oficiales compilables validados
- [ ] produccion fiscal mantiene bloqueo para esquemas invalidos

## Operacion

- [ ] backup/restore y rollback probados
- [ ] monitoreo y alertas
- [ ] logging retenido
- [ ] procedimiento de incidentes
- [ ] actualizacion por tenant planificada

## Gates adicionales de cierre

- [ ] Autorizar la base destino. No desplegar la base QA ni sus datos.
- [ ] Usar secretos nuevos y eliminar cuentas/contraseñas de desarrollo del destino.
- [ ] Separar el rol de aplicación de los privilegios de provisioning PostgreSQL.
- [ ] Probar `dbfilter = ^ejrf_%d$`: `<slug>.example.com` → `ejrf_<slug>`.
- [ ] El proxy rechaza hosts desconocidos y sobrescribe headers reenviados.
- [ ] Probar dos tenants/hosts autorizados, incluyendo intentos con `?db=`.
- [ ] Usar filtros exactos para dominios personalizados o slugs incompatibles con DNS.
- [ ] Validar localización contable, moneda e impuestos con el responsable
      autorizado y fuentes oficiales; los valores QA no son esa aprobación.
- [ ] Backup consistente sin escrituras, cifrado/fuera del host, restore y rollback.
- [ ] Provisioning nuevo con los seis addons, incluido `ejrf_ai` deshabilitado por defecto.
- [ ] Smoke en destino sin el error de limpieza del filestore Windows.
- [ ] SMTP configurado si se requieren invitaciones o correo saliente.

## Gate DGII real — cerrado

Requiere emisor autorizado, certificación vigente, certificado/custodia de firma,
credenciales, ambiente/endpoints, secuencias y estrategia XSD compatible/certificada.
El generador, firma y transporte productivos necesitan implementación y
certificación; seleccionar otro ambiente no convierte el MOCK en integración real.
No se parchean XSD oficiales ni se etiqueta E31/RFCE/ACECF como XSD PASS con lxml.

## Gate IA externa — cerrado

Requiere proveedor/transporte implementado, API key en gestor externo, modelo,
privacidad y presupuesto aprobados, límites de coste/concurrencia y regresión con
el proveedor real. `ExternalAIProvider` devuelve `NOT_CONFIGURED`; una API key no
habilita el transporte. El negocio funciona con IA deshabilitada. Las pasarelas
de pago externas quedan fuera del alcance de este MVP.
