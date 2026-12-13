# Checklist de produccion e-JRfacture

## Estado

Este checklist no habilita produccion. Faltan aprobacion externa, infraestructura real y certificacion.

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
