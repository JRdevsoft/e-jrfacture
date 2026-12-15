# e-JRfacture

e-JRfacture es una plataforma SaaS comercial de gestion, ventas y facturacion electronica construida sobre Odoo 20.

## Estructura inicial

```text
custom_addons/
  ejrf_core/
  ejrf_commerce/
  ejrf_ui/
  ejrf_website/
  ejrf_ecf/
  ejrf_ai/
  ejrf_saas/
docs/
```

## Documentacion

- [Arquitectura](docs/ARCHITECTURE.md)
- [Desarrollo local](docs/DEVELOPMENT.md)
- [Roadmap MVP](docs/ROADMAP.md)
- [Arquitectura SaaS](docs/SAAS_ARCHITECTURE.md)
- [Ciclo SaaS y validación de tenants — Mandato 09](docs/SAAS_LIFECYCLE_QA.md)
- [Matriz de seguridad](docs/SECURITY_MATRIX.md)
- [Checklist de produccion](docs/PRODUCTION_CHECKLIST.md)
- [Asistente IA](docs/AI_ASSISTANT.md)
- [Aceptación MVP](docs/MVP_ACCEPTANCE.md)
- [Pantallas y flujos](docs/SCREEN_FLOW_MAP.md)
- [Evidencia QA](docs/MVP_QA_EVIDENCE.md)
- [Guía de usuario](docs/USER_GUIDE.md)
- [Guía de administración](docs/ADMIN_GUIDE.md)
- [Branding y accesos — evidencia 08.1](docs/BRANDING_ACCESS_QA.md)

El entorno local se ejecuta con Odoo 20 y PostgreSQL. Los scripts de Windows para provisionar PostgreSQL, iniciar Odoo y actualizar modulos estan en `scripts/`; lee primero la guia de desarrollo. El codigo de Odoo y los secretos locales se mantienen fuera del control de versiones.

El MVP incluye ventas, facturas, cobros manuales, Website/Portal, operaciones SaaS,
e-CF MOCK y un asistente IA opcional con proveedor Mock. DGII real y el proveedor
IA externo permanecen deshabilitados. No se ha desplegado a producción.
Consulta las reservas y los controles pendientes en la aceptación MVP y en el
checklist de producción; una prueba local no sustituye certificación ni validación
de infraestructura.

## Acceso comercial SaaS

`ejrf_saas` guarda un contrato por base, independiente de los roles: `TRIAL`,
`ACTIVE`, `TRIAL_EXPIRED` y `SUSPENDED`. El operador acuerda fechas libres;
el vencimiento conserva documentos y acceso de consulta/exportación. El negocio
no puede ampliar su prueba. Consulta las guías y la evidencia del Mandato 09.
