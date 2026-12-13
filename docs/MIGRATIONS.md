# Migraciones

## Politica

Toda migracion debe seguir:

1. backup PostgreSQL + filestore;
2. cambio de codigo en rama;
3. migracion pre/post solo si el modelo requiere datos existentes;
4. pruebas del modulo;
5. health check;
6. rollback documentado.

## Cambios actuales

El Mandato 06 no introduce cambios estructurales de modelo. No se requieren migraciones ni scripts Odoo de datos.

## Futuras migraciones

- usar hooks `pre_init_hook` o `post_init_hook` solo para transformaciones necesarias;
- nunca eliminar datos irreversibles sin backup;
- documentar version origen/destino;
- conservar scripts de rollback;
- actualizar dependencias y modulos en tenant de forma independiente.
