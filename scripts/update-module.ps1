param(
    [Parameter(Mandatory = $true, Position = 0)]
    [ValidatePattern('^[a-z][a-z0-9_]*$')]
    [string]$Module
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'DevEnvironment.ps1')

$modulePath = Join-Path (Join-Path $script:ProjectRoot 'custom_addons') $Module
if (-not (Test-Path (Join-Path $modulePath '__manifest__.py'))) {
    throw "Module '$Module' is not an e-JRfacture addon under custom_addons."
}

$environment = Write-DevConfig
Test-DevPostgres -Environment $environment

$python = Join-Path $script:ProjectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) {
    throw 'Project virtual environment is missing.'
}

$databaseExists = Get-DevDatabaseExists -Environment $environment
if (-not $databaseExists) {
    throw 'Database ejrf_dev does not exist. Start Odoo and create only that development database first.'
}

& $python $environment.OdooRunner --config $environment.ConfigPath -d ejrf_dev -u $Module --stop-after-init
exit $LASTEXITCODE
