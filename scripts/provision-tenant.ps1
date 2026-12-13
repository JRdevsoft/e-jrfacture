param(
    [Parameter(Mandatory = $true)][string]$Slug,
    [string]$BusinessName = "Tenant QA e-JRfacture",
    [string]$AdminLogin = "qa-admin",
    [ValidateSet("qa", "development")][string]$Environment = "qa"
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
$qaPassword = $settings["ODOO_QA_ADMIN_PASSWORD"]
$qaLogin = $settings["ODOO_QA_ADMIN_LOGIN"]
if ([string]::IsNullOrWhiteSpace($qaPassword) -or $qaPassword -like "replace-*") {
    throw "Configure ODOO_QA_ADMIN_PASSWORD en .env como secreto local antes de provisionar QA."
}
if (-not [string]::IsNullOrWhiteSpace($qaLogin)) {
    $AdminLogin = $qaLogin
}

$createdb = Get-Command createdb -ErrorAction SilentlyContinue
$psql = Get-Command psql -ErrorAction SilentlyContinue
if (-not $createdb -or -not $psql) {
    throw "Se requieren createdb y psql de PostgreSQL 16+."
}

$previousPassword = $env:PGPASSWORD
try {
    $env:PGPASSWORD = $pgPassword
    $exists = & $psql.Source -h 127.0.0.1 -p 5432 -U ejrf_odoo -d postgres -v ON_ERROR_STOP=1 -Atqc "SELECT 1 FROM pg_database WHERE datname='$Slug'"
    if ($LASTEXITCODE -ne 0) {
        throw "No se pudo consultar PostgreSQL."
    }
    if ($exists -eq "1") {
        Write-Host "PASS/IDEMPOTENT: el tenant '$Slug' ya existe; no se modifico."
        exit 0
    }

    & $createdb.Source -h 127.0.0.1 -p 5432 -U ejrf_odoo $Slug
    if ($LASTEXITCODE -ne 0) {
        throw "No se pudo crear la base '$Slug'."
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
    "list_db = False"
    "admin_passwd = $($settings['ODOO_MASTER_PASSWORD'])"
    "data_dir = $(Join-Path $script:ProjectRoot '.runtime\data')"
    "logfile = $(Join-Path $script:ProjectRoot "logs\$Slug.log")"
    "log_level = info"
    "proxy_mode = False"
    "http_port = 8069"
) -join [Environment]::NewLine

[System.IO.File]::WriteAllText($tenantConfig, $tenantConfigContents + [Environment]::NewLine, (New-Object System.Text.UTF8Encoding($false)))

$python = Join-Path $script:ProjectRoot ".venv\Scripts\python.exe"
$runner = Join-Path $script:ProjectRoot "scripts\run-odoo.py"
$modules = "base,web,mail,contacts,sale_management,account,website,website_sale,portal,ejrf_core,ejrf_commerce,ejrf_ui,ejrf_website,ejrf_ecf,ejrf_ai"

& $python $runner --config $tenantConfig -d $Slug --init $modules --without-demo --stop-after-init
if ($LASTEXITCODE -ne 0) {
    throw "Falló la inicializacion o instalación de módulos en '$Slug'."
}

$shellFile = Join-Path ([System.IO.Path]::GetTempPath()) ("ejrf-provision-" + [guid]::NewGuid().ToString("N") + ".py")
$shellCode = @"
import os
company = env.company
company.write({
    'name': $(ConvertTo-Json $BusinessName),
    'ejrf_trade_name': $(ConvertTo-Json $BusinessName),
    'ejrf_onboarding_completed': False,
})
admin = env.ref('base.user_admin')
admin.write({
    'name': 'Administrador QA e-JRfacture',
    'login': $(ConvertTo-Json $AdminLogin),
    'password': os.environ['ODOO_QA_ADMIN_PASSWORD'],
    'company_id': company.id,
    'company_ids': [(6, 0, [company.id])],
})
website = env['website'].search([], limit=1)
if website:
    website.write({'name': $(ConvertTo-Json $BusinessName), 'company_id': company.id})
env.cr.commit()
"@
[System.IO.File]::WriteAllText($shellFile, $shellCode, (New-Object System.Text.UTF8Encoding($false)))
try {
    $previousQaPassword = $env:ODOO_QA_ADMIN_PASSWORD
    $env:ODOO_QA_ADMIN_PASSWORD = $qaPassword
    & $python $runner shell --config $tenantConfig -d $Slug --no-http --shell-file $shellFile --stop-after-init
    if ($LASTEXITCODE -ne 0) {
        throw "No se pudo configurar la compañía ni el administrador QA."
    }
}
finally {
    $env:ODOO_QA_ADMIN_PASSWORD = $previousQaPassword
    Remove-Item -Force -ErrorAction SilentlyContinue $shellFile
}

Write-Host "PASS: tenant '$Slug' provisionado."
