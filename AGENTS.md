# e-JRfacture agent guidance

- Project: e-JRfacture.
- Target platform: Odoo 20 with PostgreSQL, OWL, Odoo Website, and Portal.
- Read `README.md` and the relevant files in `docs/` before changing project architecture.
- Never modify the Odoo core under `.runtime/odoo`.
- Reuse standard Odoo models; do not duplicate them without a documented technical reason.
- Do not invent Dominican DGII or e-CF rules. Use current official documentation when that work is authorized.
- Keep the business UX extremely simple and understandable to non-technical users.
- Toda funcionalidad nueva debe evaluarse desde la perspectiva de un usuario que no conoce Odoo ni contabilidad.
- No exponer funcionalidad avanzada simplemente porque Odoo la tenga disponible; mostrarla solo cuando aporte valor al perfil del negocio.
- Test changes using the available project environment and report what was actually tested.
- Do not access, alter, or delete databases other than the explicitly designated `ejrf_dev` development database.
- Before beginning an operation, review the latest repository state and do not repeat tasks already verified.
- Ningún agente puede modificar reglas fiscales dominicanas de e-JRfacture basándose únicamente en memoria, blogs o suposiciones. Antes de cambiar reglas e-CF deberá comprobar la documentación oficial vigente de DGII y registrar la fuente/versionado relevante.
- Ningún agente IA puede ejecutar métodos o modelos arbitrarios de Odoo. Toda acción debe pasar por herramientas explícitamente registradas y validación de permisos del usuario autenticado.
