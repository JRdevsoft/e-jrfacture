param(
    [ValidatePattern('^ejrf_[a-z0-9]+(?:_[a-z0-9]+)*$')][string]$Database = "ejrf_dev",
    [string]$BaseUrl = "http://localhost:8069",
    [int]$TimeoutSeconds = 15,
    [switch]$RequireAI,
    [switch]$RequireSaaS
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "DevEnvironment.ps1")

$settings = Get-DevSettings
$failed = @()

$previousPassword = $env:PGPASSWORD
try {
    $env:PGPASSWORD = $settings["ODOO_DB_PASSWORD"]
    $psql = (Get-PostgresClient).Source
    $dbExists = & $psql -h 127.0.0.1 -p 5432 -U ejrf_odoo -d $Database -v ON_ERROR_STOP=1 -Atqc "SELECT 1"
    if ($LASTEXITCODE -ne 0 -or $dbExists -ne "1") {
        $failed += "database"
    } else {
        $requiredModules = @('ejrf_core','ejrf_commerce','ejrf_ui','ejrf_website','ejrf_ecf')
        if ($RequireAI) { $requiredModules += 'ejrf_ai' }
        if ($RequireSaaS) { $requiredModules += 'ejrf_saas' }
        $modules = @(& $psql -h 127.0.0.1 -p 5432 -U ejrf_odoo -d $Database -v ON_ERROR_STOP=1 -Atqc "SELECT name FROM ir_module_module WHERE state='installed' AND name IN ('ejrf_core','ejrf_commerce','ejrf_ui','ejrf_website','ejrf_ecf','ejrf_ai','ejrf_saas')")
        if ($LASTEXITCODE -ne 0) {
            $failed += "modules"
        }
        foreach ($module in $requiredModules) {
            if ($module -notin $modules) { $failed += "module:$module" }
        }
    }
}
finally {
    $env:PGPASSWORD = $previousPassword
}

try {
    $response = Invoke-WebRequest -Uri ($BaseUrl.TrimEnd("/") + "/web/login?db=$Database") -TimeoutSec $TimeoutSeconds -UseBasicParsing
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
