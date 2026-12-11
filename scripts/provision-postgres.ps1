$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'DevEnvironment.ps1')

$settings = Get-DevSettings
$psql = Get-PostgresClient

$adminUser = 'postgres'
$appPassword = $settings['ODOO_DB_PASSWORD']
if ($appPassword -notmatch '^[A-Za-z0-9_-]+$') {
    throw 'ODOO_DB_PASSWORD must contain only letters, digits, underscore, or hyphen for safe provisioning.'
}

$adminPasswordFiles = @(
    (Join-Path $script:ProjectRoot '.pg-admin-password'),
    (Join-Path $script:ProjectRoot 'pg-admin-password.txt')
) | Where-Object { Test-Path -LiteralPath $_ }
if ($adminPasswordFiles.Count -gt 1) {
    throw 'Provide only one temporary PostgreSQL administrator password file.'
}
$adminPasswordFile = $null
if ($adminPasswordFiles.Count -eq 1) {
    $adminPasswordFile = [string]$adminPasswordFiles
}
$previousPassword = $env:PGPASSWORD
$adminPassword = $null
$adminAuthArguments = @('-W')
try {
    if ($adminPasswordFile) {
        $adminPassword = [System.IO.File]::ReadAllText($adminPasswordFile) -replace '[\r\n]+$', ''
        if ([string]::IsNullOrEmpty($adminPassword)) {
            throw 'Temporary PostgreSQL administrator password file is empty.'
        }
        $env:PGPASSWORD = $adminPassword
        $adminAuthArguments = @('-w')
    }

    $existing = & $psql.Source -h 127.0.0.1 -p 5432 -U $adminUser -d postgres @adminAuthArguments -v ON_ERROR_STOP=1 -Atqc "SELECT (SELECT count(*) FROM pg_roles WHERE rolname = 'ejrf_odoo') || ',' || (SELECT count(*) FROM pg_database WHERE datname = 'ejrf_dev')"
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not inspect PostgreSQL as the local administrator; no changes were made.'
    }

    if ($existing -ne '0,0') {
        throw 'Role ejrf_odoo or database ejrf_dev already exists. This script will not alter existing PostgreSQL objects.'
    }

    & $psql.Source -h 127.0.0.1 -p 5432 -U $adminUser -d postgres @adminAuthArguments -v ON_ERROR_STOP=1 -c "CREATE ROLE ejrf_odoo LOGIN CREATEDB PASSWORD '$appPassword'"
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not create the ejrf_odoo development role.'
    }

    $env:PGPASSWORD = $appPassword
    $createdb = Get-Command createdb -ErrorAction SilentlyContinue
    if (-not $createdb) {
        throw 'createdb is not on PATH. Add the PostgreSQL bin directory to PATH; the role was created but the database was not.'
    }

    & $createdb.Source -h 127.0.0.1 -p 5432 -U ejrf_odoo -O ejrf_odoo ejrf_dev
    if ($LASTEXITCODE -ne 0) {
        throw 'The role was created, but ejrf_dev could not be created. Inspect PostgreSQL before retrying.'
    }

    if ($adminPasswordFile) {
        Remove-Item -LiteralPath $adminPasswordFile -Force
    }
}
finally {
    $env:PGPASSWORD = $previousPassword
    $adminPassword = $null
}

Write-Output 'Created role ejrf_odoo (LOGIN, CREATEDB; not superuser) and database ejrf_dev. Removed the temporary administrator password file.'
