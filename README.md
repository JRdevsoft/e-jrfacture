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
docs/
```

## Documentacion

- [Arquitectura](docs/ARCHITECTURE.md)
- [Desarrollo local](docs/DEVELOPMENT.md)
- [Roadmap MVP](docs/ROADMAP.md)
- [Arquitectura SaaS](docs/SAAS_ARCHITECTURE.md)
- [Matriz de seguridad](docs/SECURITY_MATRIX.md)
- [Checklist de produccion](docs/PRODUCTION_CHECKLIST.md)
- [Asistente IA](docs/AI_ASSISTANT.md)

El entorno local se ejecuta con Odoo 20 y PostgreSQL. Los scripts de Windows para provisionar PostgreSQL, iniciar Odoo y actualizar modulos estan en `scripts/`; lee primero la guia de desarrollo. El codigo de Odoo y los secretos locales se mantienen fuera del control de versiones.

Este repositorio contiene la fundacion tecnica. La integracion fiscal DGII, los pagos productivos y el aprovisionamiento SaaS se implementaran en fases posteriores.
