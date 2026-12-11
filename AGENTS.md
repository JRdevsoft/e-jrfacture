# e-JRfacture agent guidance

- Project: e-JRfacture.
- Target platform: Odoo 20 with PostgreSQL, OWL, Odoo Website, and Portal.
- Read `README.md` and the relevant files in `docs/` before changing project architecture.
- Never modify the Odoo core under `.runtime/odoo`.
- Reuse standard Odoo models; do not duplicate them without a documented technical reason.
- Do not invent Dominican DGII or e-CF rules. Use current official documentation when that work is authorized.
- Keep the business UX extremely simple and understandable to non-technical users.
- Test changes using the available project environment and report what was actually tested.
- Do not access, alter, or delete databases other than the explicitly designated `ejrf_dev` development database.
- Before beginning an operation, review the latest repository state and do not repeat tasks already verified.
