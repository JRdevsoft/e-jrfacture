$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'DevEnvironment.ps1')

$environment = Write-DevConfig
Test-DevPostgres -Environment $environment

$python = Join-Path $script:ProjectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) {
    throw 'Project virtual environment is missing. Create .venv with Python 3.14 and install Odoo requirements.'
}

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

& $python @arguments
exit $LASTEXITCODE
