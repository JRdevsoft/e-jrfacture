param(
    [Parameter(Mandatory = $true)][string]$BackupPath,
    [Parameter(Mandatory = $true)][string]$Destination
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "DevEnvironment.ps1")

if ($Destination -notmatch '^ejrf_qa_[a-z0-9]+(?:_[a-z0-9]+)*$') {
    throw "Destino restringido: use una base ejrf_qa_* que no sea ejrf_dev."
}
if ($Destination -eq "ejrf_dev") {
    throw "restore-tenant.ps1 nunca puede restaurar sobre ejrf_dev."
}

$dumpPath = Join-Path $BackupPath "database.dump"
$metadataPath = Join-Path $BackupPath "metadata.json"
$filestoreSource = Join-Path $BackupPath "filestore"
if (-not (Test-Path $dumpPath) -or -not (Test-Path $metadataPath) -or -not (Test-Path $filestoreSource)) {
    throw "Backup incompleto: faltan dump, metadata o filestore."
}

$environment = Write-DevConfig
Test-DevPostgres -Environment $environment
$createdb = Get-Command createdb -ErrorAction SilentlyContinue
$pgRestore = Get-Command pg_restore -ErrorAction SilentlyContinue
$psql = Get-Command psql -ErrorAction SilentlyContinue
if (-not $createdb -or -not $pgRestore -or -not $psql) {
    throw "Se requieren createdb, pg_restore y psql."
}

$previousPassword = $env:PGPASSWORD
try {
    $env:PGPASSWORD = $environment.Settings["ODOO_DB_PASSWORD"]
    $exists = & $psql.Source -h 127.0.0.1 -p 5432 -U ejrf_odoo -d postgres -v ON_ERROR_STOP=1 -Atqc "SELECT 1 FROM pg_database WHERE datname='$Destination'"
    if ($LASTEXITCODE -ne 0) {
        throw "No se pudo consultar PostgreSQL."
    }
    if ($exists -eq "1") {
        throw "Destino existente. Restaurar sobre una base existente no esta permitido."
    }
    & $createdb.Source -h 127.0.0.1 -p 5432 -U ejrf_odoo $Destination
    if ($LASTEXITCODE -ne 0) {
        throw "No se pudo crear el destino."
    }
    & $pgRestore.Source -h 127.0.0.1 -p 5432 -U ejrf_odoo -d $Destination --no-owner --no-privileges $dumpPath
    if ($LASTEXITCODE -ne 0) {
        throw "Falló pg_restore."
    }
}
finally {
    $env:PGPASSWORD = $previousPassword
}

$filestoreTarget = Join-Path $script:ProjectRoot ".runtime\data\filestore\$Destination"
New-Item -ItemType Directory -Force -Path $filestoreTarget | Out-Null
Copy-Item -Recurse -Force "$filestoreSource\*" $filestoreTarget
Write-Host "PASS: restore realizado en '$Destination'. Ejecutar health check."
