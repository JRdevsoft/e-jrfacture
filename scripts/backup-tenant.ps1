param(
    [Parameter(Mandatory = $true)][string]$Database,
    [string]$BackupRoot
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "DevEnvironment.ps1")

if ($Database -notmatch '^ejrf_[a-z0-9]+(?:_[a-z0-9]+)*$') {
    throw "Database invalida."
}
if (-not $BackupRoot) {
    $BackupRoot = Join-Path $script:ProjectRoot "backups\tenant"
}
$environment = Write-DevConfig
Test-DevPostgres -Environment $environment
$pgDump = Get-Command pg_dump -ErrorAction SilentlyContinue
if (-not $pgDump) {
    throw "pg_dump no esta disponible."
}

$previousPassword = $env:PGPASSWORD
try {
    $env:PGPASSWORD = $environment.Settings["ODOO_DB_PASSWORD"]
    $psql = (Get-PostgresClient).Source
    $exists = & $psql -h 127.0.0.1 -p 5432 -U ejrf_odoo -d postgres -v ON_ERROR_STOP=1 -Atqc "SELECT 1 FROM pg_database WHERE datname='$Database'"
    if ($LASTEXITCODE -ne 0 -or $exists -ne "1") {
        throw "La base '$Database' no existe."
    }
    $timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
    $target = Join-Path $BackupRoot ($Database + "-" + $timestamp)
    New-Item -ItemType Directory -Force -Path $target | Out-Null
    $dumpPath = Join-Path $target "database.dump"
    & $pgDump.Source -h 127.0.0.1 -p 5432 -U ejrf_odoo -Fc -f $dumpPath $Database
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $dumpPath)) {
        throw "Falló pg_dump."
    }
}
finally {
    $env:PGPASSWORD = $previousPassword
}

$filestore = Join-Path $script:ProjectRoot ".runtime\data\filestore\$Database"
$filestoreTarget = Join-Path $target "filestore"
if (Test-Path $filestore) {
    Copy-Item -Recurse -Force $filestore $filestoreTarget
} else {
    New-Item -ItemType Directory -Force -Path $filestoreTarget | Out-Null
}

$metadata = @{
    database = $Database
    created_at = (Get-Date).ToUniversalTime().ToString("o")
    dump = "database.dump"
    filestore = "filestore"
    format = "pg_dump -Fc"
} | ConvertTo-Json
[System.IO.File]::WriteAllText((Join-Path $target "metadata.json"), $metadata + [Environment]::NewLine, (New-Object System.Text.UTF8Encoding($false)))
Write-Host "PASS: backup creado en '$target'"
