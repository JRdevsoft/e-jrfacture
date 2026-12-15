param(
    [Parameter(Mandatory = $true)][string]$Slug,
    [Parameter(Mandatory = $true)][string]$BusinessName,
    [Parameter(Mandatory = $true)][string]$OwnerName,
    [Parameter(Mandatory = $true)][string]$OwnerEmail,
    [string]$Phone = "",
    [ValidateSet("es_ES", "en_US")][string]$Language = "es_ES",
    [ValidateSet("qa", "development")][string]$Environment = "qa",
    [Parameter(Mandatory = $true)][ValidateSet("trial", "active")][string]$AccessType,
    [string]$TrialStart = "",
    [string]$TrialEnd = "",
    [ValidateRange(1024,65535)][int]$HttpPort = 8070,
    [switch]$Resume
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "DevEnvironment.ps1")

function Assert-TenantSlug {
    param([string]$Value)
    if ($Value.Length -lt 5 -or $Value.Length -gt 63) {
        throw "Tenant slug debe tener entre 5 y 63 caracteres."
    }
    if ($Value -notmatch '^ejrf_[a-z0-9]+(?:_[a-z0-9]+)*$') {
        throw "Tenant slug invalido. Use ejrf_<slug> con minusculas, numeros y guiones bajos."
    }
    if ($Value -in @("ejrf_dev", "ejrf_postgres", "ejrf_template", "ejrf_template0", "ejrf_template1")) {
        throw "Ese slug esta reservado."
    }
}

Assert-TenantSlug $Slug
if ($Environment -eq "qa" -and $Slug -notmatch '^ejrf_qa_[a-z0-9]+(?:_[a-z0-9]+)*$') {
    throw "Un tenant QA debe usar el prefijo ejrf_qa_."
}

$settings = Get-DevSettings
$pgPassword = $settings["ODOO_DB_PASSWORD"]
$python = Join-Path $script:ProjectRoot ".venv\Scripts\python.exe"
& $python (Join-Path $PSScriptRoot "configure-tenant-access.py") --validate-only --access-type=$AccessType --trial-start=$TrialStart --trial-end=$TrialEnd
if ($LASTEXITCODE -ne 0) { throw "Revise el tipo de acceso y las fechas antes de crear el tenant." }

$createdb = Get-Command createdb -ErrorAction SilentlyContinue
$psql = Get-Command psql -ErrorAction SilentlyContinue
if (-not $createdb -or -not $psql) {
    throw "Se requieren createdb y psql de PostgreSQL 16+."
}

$previousPassword = $env:PGPASSWORD
try {
    $env:PGPASSWORD = $pgPassword
    $exists = & $psql.Source -h 127.0.0.1 -p 5432 -U ejrf_odoo -d ejrf_dev -v ON_ERROR_STOP=1 -Atqc "SELECT 1 FROM pg_database WHERE datname='$Slug'"
    if ($LASTEXITCODE -ne 0) {
        throw "No se pudo consultar PostgreSQL."
    }
    if ($exists -eq "1" -and -not $Resume) {
        Write-Host "EXISTS: el tenant '$Slug' ya existe; no se modifico. Compruebe health y acceso."
        exit 0
    }
    if ($exists -ne "1") {
        & $createdb.Source --maintenance-db=ejrf_dev -h 127.0.0.1 -p 5432 -U ejrf_odoo $Slug
        if ($LASTEXITCODE -ne 0) { throw "No se pudo crear la base '$Slug'." }
    } elseif ($Environment -ne "qa") {
        throw "Resume se limita a un bootstrap QA incompleto."
    }
}
finally {
    $env:PGPASSWORD = $previousPassword
}

$configDir = Join-Path $script:ProjectRoot "config"
$tenantConfig = Join-Path $configDir ("odoo." + $Slug + ".conf")
$addons = @(
    (Join-Path $script:ProjectRoot ".runtime\odoo\addons"),
    (Join-Path $script:ProjectRoot ".runtime\odoo\odoo\addons"),
    (Join-Path $script:ProjectRoot "custom_addons")
) -join ","

$tenantConfigContents = @(
    "[options]"
    "addons_path = $addons"
    "db_host = 127.0.0.1"
    "db_port = 5432"
    "db_user = ejrf_odoo"
    "db_password = $pgPassword"
    "dbfilter = ^$Slug`$"
    "db_name = $Slug"
    "list_db = False"
    "admin_passwd = $($settings['ODOO_MASTER_PASSWORD'])"
    "data_dir = $(Join-Path $script:ProjectRoot '.runtime\data')"
    "logfile = $(Join-Path $script:ProjectRoot "logs\$Slug.log")"
    "log_level = warn"
    "proxy_mode = False"
    "http_interface = 127.0.0.1"
    "http_port = $HttpPort"
) -join [Environment]::NewLine

[System.IO.File]::WriteAllText($tenantConfig, $tenantConfigContents + [Environment]::NewLine, (New-Object System.Text.UTF8Encoding($false)))

$python = Join-Path $script:ProjectRoot ".venv\Scripts\python.exe"
$runner = Join-Path $script:ProjectRoot "scripts\run-odoo.py"
$modules = "base,web,mail,contacts,sale_management,account,website,website_sale,portal,ejrf_core,ejrf_commerce,ejrf_ui,ejrf_website,ejrf_ecf,ejrf_ai,ejrf_saas"

& $python $runner --config $tenantConfig -d $Slug --init $modules --without-demo --stop-after-init
if ($LASTEXITCODE -ne 0) {
    throw "Falló la inicializacion o instalación de módulos en '$Slug'."
}

& $python (Join-Path $PSScriptRoot "configure-tenant-access.py") --config $tenantConfig --database $Slug --business-name $BusinessName --owner-name $OwnerName --owner-email $OwnerEmail --phone=$Phone --language $Language --access-type=$AccessType --trial-start=$TrialStart --trial-end=$TrialEnd
if ($LASTEXITCODE -ne 0) { throw "No se pudo configurar el propietario del negocio." }

Write-Host "PASS: tenant '$Slug' provisionado con propietario sin privilegios globales."
