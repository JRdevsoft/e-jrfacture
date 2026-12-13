param(
    [string]$Database = "ejrf_dev",
    [string]$BaseUrl = "http://localhost:8069",
    [int]$TimeoutSeconds = 15
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "DevEnvironment.ps1")

$environment = Write-DevConfig
Test-DevPostgres -Environment $environment
$failed = @()

$previousPassword = $env:PGPASSWORD
try {
    $env:PGPASSWORD = $environment.Settings["ODOO_DB_PASSWORD"]
    $psql = (Get-PostgresClient).Source
    $dbExists = & $psql -h 127.0.0.1 -p 5432 -U ejrf_odoo -d postgres -v ON_ERROR_STOP=1 -Atqc "SELECT 1 FROM pg_database WHERE datname='$Database'"
    if ($LASTEXITCODE -ne 0 -or $dbExists -ne "1") {
        $failed += "database"
    } else {
        $modules = & $psql -h 127.0.0.1 -p 5432 -U ejrf_odoo -d $Database -v ON_ERROR_STOP=1 -Atqc "SELECT state FROM ir_module_module WHERE name IN ('ejrf_core','ejrf_commerce','ejrf_ui','ejrf_website','ejrf_ecf')"
        if ($LASTEXITCODE -ne 0 -or $modules -notmatch "installed") {
            $failed += "modules"
        }
    }
}
finally {
    $env:PGPASSWORD = $previousPassword
}

try {
    $response = Invoke-WebRequest -Uri ($BaseUrl.TrimEnd("/") + "/web/login") -TimeoutSec $TimeoutSeconds -UseBasicParsing
    if ($response.StatusCode -lt 200 -or $response.StatusCode -ge 400) {
        $failed += "login"
    }
} catch {
    $failed += "odoo_http"
}

try {
    $response = Invoke-WebRequest -Uri ($BaseUrl.TrimEnd("/") + "/ejrfacture") -TimeoutSec $TimeoutSeconds -UseBasicParsing
    if ($response.StatusCode -lt 200 -or $response.StatusCode -ge 400) {
        $failed += "website"
    }
} catch {
    $failed += "website"
}

if ($failed.Count -gt 0) {
    Write-Host ("FAIL: " + ($failed -join ", "))
    exit 1
}
Write-Host "PASS: Odoo HTTP, DB y módulos críticos."
