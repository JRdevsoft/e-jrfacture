$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'DevEnvironment.ps1')

$environment = Write-DevConfig
$python = Join-Path $script:ProjectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) {
    throw 'Project virtual environment is missing. Create .venv with Python 3.14 and install Odoo requirements.'
}

$serverUrl = 'http://127.0.0.1:8069/web/login'
$expectedRunner = $environment.OdooRunner
$expectedConfig = $environment.ConfigPath

function Test-ProjectOdooProcess {
    param($Process, [string]$Runner, [string]$Config)

    if (-not $Process -or [string]::IsNullOrWhiteSpace($Process.CommandLine)) {
        return $false
    }

    return (
        $Process.CommandLine.IndexOf($Runner, [StringComparison]::OrdinalIgnoreCase) -ge 0 -and
        $Process.CommandLine.IndexOf($Config, [StringComparison]::OrdinalIgnoreCase) -ge 0
    )
}

$listener = Get-NetTCPConnection -LocalPort 8069 -State Listen -ErrorAction SilentlyContinue |
    Select-Object -First 1

if ($listener) {
    $owner = Get-CimInstance Win32_Process -Filter "ProcessId = $($listener.OwningProcess)"
    if (-not (Test-ProjectOdooProcess -Process $owner -Runner $expectedRunner -Config $expectedConfig)) {
        throw "Port 8069 is already in use by process $($listener.OwningProcess). Stop that process or free the port before starting e-JRfacture."
    }

    try {
        $response = Invoke-WebRequest -Uri $serverUrl -UseBasicParsing -TimeoutSec 5
    }
    catch {
        throw "The e-JRfacture Odoo process already owns port 8069 but is not responding. Check logs\odoo-dev.log. $($_.Exception.Message)"
    }

    if ([int]$response.StatusCode -ne 200) {
        throw "The e-JRfacture Odoo process returned HTTP $([int]$response.StatusCode) from $serverUrl."
    }

    Write-Host "e-JRfacture is already running: $serverUrl (PID $($listener.OwningProcess))."
    return
}

Write-Host 'Checking PostgreSQL and the local Odoo environment...'
Test-DevPostgres -Environment $environment

$databaseExists = Get-DevDatabaseExists -Environment $environment
if ($databaseExists) {
    $previousPassword = $env:PGPASSWORD
    try {
        $env:PGPASSWORD = $environment.Settings['ODOO_DB_PASSWORD']
        $psql = (Get-PostgresClient).Source
        $baseInstalled = & $psql -h 127.0.0.1 -p 5432 -U ejrf_odoo -d ejrf_dev -v ON_ERROR_STOP=1 -Atqc "SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'ir_module_module'"
        if ($LASTEXITCODE -ne 0) {
            throw 'Could not inspect the ejrf_dev Odoo schema.'
        }
    }
    finally {
        $env:PGPASSWORD = $previousPassword
    }

    if ($baseInstalled -ne '1') {
        Write-Host 'Initializing base and ejrf_core in ejrf_dev. The first run can take several minutes...'
        & $python $environment.OdooRunner --config $environment.ConfigPath -d ejrf_dev -i base,ejrf_core --stop-after-init
        if ($LASTEXITCODE -ne 0) {
            throw 'Odoo could not initialize base and ejrf_core in the dedicated ejrf_dev database.'
        }
    }
}

$arguments = @($environment.OdooRunner, '--config', $environment.ConfigPath)
if ($databaseExists) {
    $arguments += @('-d', 'ejrf_dev')
}
$argumentLine = ($arguments | ForEach-Object { '"' + $_ + '"' }) -join ' '
$stdoutLog = Join-Path $script:ProjectRoot 'logs\odoo-console-out.log'
$stderrLog = Join-Path $script:ProjectRoot 'logs\odoo-console-error.log'

$process = Start-Process `
    -FilePath $python `
    -ArgumentList $argumentLine `
    -WorkingDirectory $script:ProjectRoot `
    -WindowStyle Hidden `
    -RedirectStandardOutput $stdoutLog `
    -RedirectStandardError $stderrLog `
    -PassThru

Write-Host "Starting Odoo (launcher PID $($process.Id)); waiting for HTTP readiness..."
$deadline = (Get-Date).AddSeconds(90)
$lastCheck = 'No HTTP response yet.'
$ready = $false
$serverPid = $null

while ((Get-Date) -lt $deadline) {
    $process.Refresh()
    if ($process.HasExited) {
        break
    }

    try {
        $response = Invoke-WebRequest -Uri $serverUrl -UseBasicParsing -TimeoutSec 5
        if ([int]$response.StatusCode -eq 200) {
            $listener = Get-NetTCPConnection -LocalPort 8069 -State Listen -ErrorAction SilentlyContinue |
                Select-Object -First 1
            if ($listener) {
                $owner = Get-CimInstance Win32_Process -Filter "ProcessId = $($listener.OwningProcess)"
                if (Test-ProjectOdooProcess -Process $owner -Runner $expectedRunner -Config $expectedConfig) {
                    $serverPid = $owner.ProcessId
                    $ready = $true
                    break
                }
            }
            $lastCheck = 'HTTP responded, but the project Odoo process does not own port 8069.'
        }
        else {
            $lastCheck = "HTTP $([int]$response.StatusCode)"
        }
    }
    catch {
        $lastCheck = $_.Exception.Message
    }

    Start-Sleep -Seconds 2
}

$process.Refresh()
if ($ready) {
    Write-Host "e-JRfacture is ready: http://localhost:8069/web/login"
    Write-Host "Odoo PID: $serverPid. Server log: logs\odoo-dev.log"
    return
}

$listener = Get-NetTCPConnection -LocalPort 8069 -State Listen -ErrorAction SilentlyContinue |
    Select-Object -First 1
if ($listener) {
    $owner = Get-CimInstance Win32_Process -Filter "ProcessId = $($listener.OwningProcess)"
    if (Test-ProjectOdooProcess -Process $owner -Runner $expectedRunner -Config $expectedConfig) {
        Stop-Process -Id $owner.ProcessId -Force -ErrorAction SilentlyContinue
    }
}

if (-not $process.HasExited) {
    Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
}

if ($process.HasExited) {
    throw "Odoo exited during startup (code $($process.ExitCode)). Check logs\odoo-dev.log and logs\odoo-console-error.log."
}

throw "Odoo did not respond within 90 seconds. Last check: $lastCheck. Check logs\odoo-dev.log and logs\odoo-console-error.log."
