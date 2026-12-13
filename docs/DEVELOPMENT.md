# Desarrollo local

## Entorno comprobado

- Sistema: Windows 11; Git: 2.56.0.windows.1.
- Python del entorno `.venv`: 3.14.10. La terminal predeterminada usa Python 3.12.10; usa siempre `.venv\Scripts\python.exe` para este proyecto.
- Odoo Community oficial: rama `20.0`, checkout shallow en el commit `8de444e76fdf07273663d463a5552efa66429d2f`.
- PostgreSQL cliente/servidor: 19.0; servicio `postgresql-x64-19`, inicio automatico. `psql` y `pg_config` estan en `C:\Program Files\PostgreSQL\19\bin`; los scripts agregan temporalmente ese directorio al `PATH` del proceso.
- Rol de desarrollo `ejrf_odoo`: LOGIN y CREATEDB, sin superusuario. Base `ejrf_dev`: propiedad de `ejrf_odoo`, acepta conexiones y tiene esquema Odoo inicializado.
- Estado actual del servicio: `postgresql-x64-19` ejecutandose, con inicio automatico; conexion TCP a `127.0.0.1:5432` verificada.
- Odoo inicializó `ejrf_dev`. Al cierre del Mandato 08 figuran instalados
  `ejrf_core`, `ejrf_commerce`, `ejrf_ui`, `ejrf_website`, `ejrf_ecf`, `ejrf_ai`
  y sus dependencias, incluyendo `website_sale`.
- Odoo HTTP: `http://localhost:8069/web/login` respondio HTTP 200. El proceso de desarrollo permanece ejecutandose.
- La ruta publica `http://localhost:8069/ejrfacture` responde HTTP 200 y muestra el contenido de e-JRfacture. La validacion actual no produjo errores de renderizado; los errores iniciales de la ruta y las advertencias QWeb de `t-esc` quedaron corregidos con el uso de `request.env.website` y `t-out`.
- El log conserva una advertencia no critica de Odoo Mail: `markdown2` no esta instalado, por lo que el renderizado Markdown no esta disponible. Tambien registro `PermissionError` durante la limpieza del filestore en Odoo core al terminar pruebas anteriores; no se modifico el core.
- Dependencias de `.runtime/odoo/requirements.txt`: instalacion completada en `.venv`; `pip check` no encontro requisitos rotos. `psycopg2==2.9.10` importa correctamente cuando Python agrega el directorio DLL de PostgreSQL, y reporta libpq 19.0. La version CLI comprobada es `Odoo Server 20.0`.
- Para compilar en Windows se uso Visual Studio Community 18 con MSVC 14.52 y Windows SDK. `rl-renderPM==4.0.3` se compilo desde el checkout upstream exacto `.runtime/rl-renderPM-mirror` (commit `887cae2b77ea1c2c050d3e4152c7a607ec717087`), que incluye fuentes omitidas por el sdist de PyPI. `config/odoo-build-constraints.txt` fija wheel 0.43.0 solo durante la construccion aislada.
- `.env` y la configuracion local generada estan excluidos de Git.

La inicialización local fue completada. Mandato 08 operó solamente `ejrf_dev`;
los resultados actuales y las reservas están en `MVP_QA_EVIDENCE.md`.

## Operacion SaaS local

Scripts disponibles:

- `scripts/provision-tenant.ps1`: provisiona una base independiente nueva. Los tenants QA requieren el prefijo `ejrf_qa_`.
- `scripts/backup-tenant.ps1`: genera dump PostgreSQL y filestore.
- `scripts/restore-tenant.ps1`: restaura exclusivamente a una base `ejrf_qa_*` inexistente.
- `scripts/health-check.ps1`: verifica PostgreSQL, modulos, login HTTP y Website.

Los scripts usan `.env` local. No aceptan passwords sensibles como argumentos.

## Requisitos

1. Windows con Python 3.14.10 disponible.
2. PostgreSQL 16 o superior instalado y ejecutandose en `127.0.0.1:5432`.
3. Cliente PostgreSQL 16 o superior (`psql`, `createdb` y `pg_config`); los scripts buscan la instalacion local mas reciente y ajustan solo el `PATH` de su proceso.
4. Fuente oficial de Odoo 20 en `.runtime/odoo`.

## Preparacion Python

Desde la raiz del proyecto:

```powershell
& 'C:\NEXUS\PROJECT\MOTORISTA\tools\bin\python\3.14.10\python.exe' -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip setuptools wheel
.\.venv\Scripts\python.exe -m pip install -r .runtime\odoo\requirements.txt --build-constraint config\odoo-build-constraints.txt
```

La virtualenv existente se creo con Python 3.14.10; pip, setuptools y wheel se actualizaron en ella. Los requisitos de Odoo se instalaron en la virtualenv, sin instalar paquetes globales.

La revision oficial se descargo como checkout Git shallow para evitar la descarga innecesaria del historial completo. Su arbol de trabajo esta limpio y el commit queda fijado arriba.

En Windows, los paquetes nativos requieren Visual Studio Build Tools con MSVC y Windows SDK. Si se reprovisiona el entorno, instalar primero el modulo exacto desde el checkout upstream completo y luego el manifiesto sin modificar:

```powershell
.\.venv\Scripts\python.exe -m pip install --build-constraint config\odoo-build-constraints.txt .runtime\rl-renderPM-mirror
.\.venv\Scripts\python.exe -m pip install -r .runtime\odoo\requirements.txt --build-constraint config\odoo-build-constraints.txt
```

## PostgreSQL de desarrollo

Los scripts usan exclusivamente la base `ejrf_dev` y el rol `ejrf_odoo` (LOGIN y CREATEDB, sin superusuario). La version del servidor se comprueba como 16 o superior.

1. `.env` local contiene credenciales aleatorias de desarrollo y esta excluido de Git. Para regenerarlas, copiar `.env.example` a `.env` y reemplazar ambos valores por contrasenas distintas y locales.
2. Con PostgreSQL instalado y ejecutandose, crear `pg-admin-password.txt` en la raiz del proyecto con la contrasena administrativa de una sola linea. El archivo esta excluido de Git; el script no imprime su contenido y lo elimina solo si completa correctamente la provision. Ejecutar:

```powershell
.\scripts\provision-postgres.ps1
```

El script solicita la contrasena del administrador local de PostgreSQL de forma interactiva. Se conecta como administrador solo para crear el rol especifico y luego crea `ejrf_dev` como propietario `ejrf_odoo`. Primero comprueba que ni el rol ni la base existen; si alguno existe, se detiene sin modificarlos.

## Odoo y ejecucion

La configuracion local se genera en `config/odoo.dev.conf` a partir de `.env`; ambas ubicaciones estan excluidas de Git. Incluye los addons estandar existentes del checkout, `custom_addons`, la base filtrada `ejrf_dev`, el puerto HTTP 8069, los logs locales y `proxy_mode = False`. `scripts/run-odoo.py` agrega el directorio de PostgreSQL a la busqueda de DLL de Python 3.14 antes de cargar Odoo y psycopg2. Verificacion CLI: `.venv\Scripts\python.exe scripts\run-odoo.py --version` devuelve `Odoo Server 20.0`.

Arrancar Odoo sin bloquear la terminal:

```powershell
.\scripts\start-dev.ps1
```

El script comprueba PostgreSQL, inicializa `base` y `ejrf_core` solamente si `ejrf_dev` aun no tiene el esquema Odoo, y despues inicia el servidor en segundo plano. Espera hasta 90 segundos a que `/web/login` responda HTTP 200; al quedar listo, devuelve el control de la terminal e informa el PID. Si ya hay una instancia e-JRfacture respondiendo, no inicia una duplicada. Si otro proceso ocupa el puerto 8069, muestra un error explicito.

Abrir <http://localhost:8069>. Los logs estan en `logs/odoo-dev.log`; la salida de consola del proceso se guarda en `logs/odoo-console-out.log` y `logs/odoo-console-error.log`. Para detener el proceso, usa el PID que mostro el script: `Stop-Process -Id <PID>`.

Actualizar un modulo propio, con el servidor detenido:

```powershell
.\scripts\update-module.ps1 ejrf_core
```

Los scripts terminan con error explicito si faltan el checkout, la virtualenv, PostgreSQL, las credenciales locales o la base objetivo.

## Resolucion de problemas

- `psql is not on PATH`: agregar al `PATH` de la terminal el directorio `bin` de la instalacion local de PostgreSQL.
- Fallo de conexion PostgreSQL: comprobar que el servicio local esta activo y escucha en `127.0.0.1:5432`.
- Si `Start-Service postgresql-x64-19` devuelve acceso denegado, iniciar `postgresql-x64-19` desde Servicios de Windows con una cuenta autorizada; luego ejecutar `.\scripts\start-dev.ps1`.
- Contrasena invalida: revisar `ODOO_DB_PASSWORD` en `.env`; no guardar el valor en archivos versionados.
- Puerto 8069 ocupado: detener el proceso local que lo usa o elegir otro puerto de desarrollo y actualizar esta configuracion y los scripts de forma consistente.
- Dependencia Python fallida: conservar los marcadores de `requirements.txt` de Odoo y diagnosticar el error antes de cambiar versiones.
- Logs: `logs/odoo-dev.log`.

