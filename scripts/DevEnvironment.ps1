$script:ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$script:EnvFile = Join-Path $script:ProjectRoot '.env'

if (-not (Get-Command psql -ErrorAction SilentlyContinue)) {
    $postgresRoot = Join-Path $env:ProgramFiles 'PostgreSQL'
    if (Test-Path $postgresRoot) {
        $installations = Get-ChildItem $postgresRoot -Directory |
            Where-Object { $_.Name -match '^\d+(?:\.\d+)*$' } |
            Sort-Object { [version]("$($_.Name).0") } -Descending
        foreach ($installation in $installations) {
            $bin = Join-Path $installation.FullName 'bin'
            if (Test-Path (Join-Path $bin 'psql.exe')) {
                $env:Path = "$bin;$env:Path"
                break
            }
        }
    }
}

function Get-DevSettings {
    if (-not (Test-Path $script:EnvFile)) {
        throw "Missing $script:EnvFile. Copy .env.example to .env and set local development passwords."
    }

    $settings = @{}
    foreach ($line in Get-Content $script:EnvFile) {
        if ($line -match '^\s*([A-Z_]+)\s*=\s*(.*?)\s*$') {
            $settings[$matches[1]] = $matches[2]
        }
    }

    foreach ($name in @('ODOO_DB_PASSWORD', 'ODOO_MASTER_PASSWORD')) {
        if (-not $settings.ContainsKey($name) -or [string]::IsNullOrWhiteSpace($settings[$name]) -or $settings[$name] -like 'replace-*') {
            throw "Set $name to a local-only value in .env before continuing."
        }
    }

    return $settings
}

function Get-PostgresClient {
    $psql = Get-Command psql -ErrorAction SilentlyContinue
    if (-not $psql) {
        throw 'psql is not on PATH. Install PostgreSQL 16+ and add its bin directory to PATH.'
    }

    $version = & $psql.Source --version
    if ($LASTEXITCODE -ne 0 -or $version -notmatch '\b(\d+)(?:\.\d+)?') {
        throw 'Could not determine the PostgreSQL client version.'
    }
    if ([int]$matches[1] -lt 16) {
        throw "PostgreSQL 16 or newer is required; found: $version"
    }

    return $psql
}

function Write-DevConfig {
    $settings = Get-DevSettings
    $odooRoot = Join-Path $script:ProjectRoot '.runtime\odoo'
    $odooBin = Join-Path $odooRoot 'odoo-bin'
    $odooRunner = Join-Path $script:ProjectRoot 'scripts\run-odoo.py'
    $requirements = Join-Path $odooRoot 'requirements.txt'
    if (-not (Test-Path $odooBin) -or -not (Test-Path $odooRunner) -or -not (Test-Path $requirements)) {
        throw "Official Odoo source is not available at $odooRoot."
    }

    $addons = @(
        (Join-Path $odooRoot 'addons'),
        (Join-Path $odooRoot 'odoo\addons'),
        (Join-Path $script:ProjectRoot 'custom_addons')
    ) | Where-Object { Test-Path $_ }

    if ($addons.Count -lt 2 -or -not ($addons -contains (Join-Path $script:ProjectRoot 'custom_addons'))) {
        throw 'Odoo standard addons or e-JRfacture custom_addons are missing.'
    }

    $configDir = Join-Path $script:ProjectRoot 'config'
    $logsDir = Join-Path $script:ProjectRoot 'logs'
    $dataDir = Join-Path $script:ProjectRoot '.runtime\data'
    New-Item -ItemType Directory -Force -Path $configDir, $logsDir, $dataDir | Out-Null

    $configPath = Join-Path $configDir 'odoo.dev.conf'
    $contents = @(
        '[options]'
        "addons_path = $($addons -join ',')"
        'db_host = 127.0.0.1'
        'db_port = 5432'
        'db_user = ejrf_odoo'
        "db_password = $($settings['ODOO_DB_PASSWORD'])"
        'dbfilter = ^ejrf_dev$'
        'list_db = True'
        "admin_passwd = $($settings['ODOO_MASTER_PASSWORD'])"
        'http_port = 8069'
        "data_dir = $dataDir"
        "logfile = $(Join-Path $logsDir 'odoo-dev.log')"
        'log_level = info'
        'proxy_mode = False'
    ) -join [Environment]::NewLine

    [System.IO.File]::WriteAllText($configPath, $contents + [Environment]::NewLine, (New-Object System.Text.UTF8Encoding($false)))
    return @{
        Settings = $settings
        ConfigPath = $configPath
        OdooRunner = $odooRunner
    }
}

function Test-DevPostgres {
    param([Parameter(Mandatory = $true)][hashtable]$Environment)

    $psql = Get-PostgresClient

    $previousPassword = $env:PGPASSWORD
    try {
        $env:PGPASSWORD = $Environment.Settings['ODOO_DB_PASSWORD']
        $result = & $psql.Source -h 127.0.0.1 -p 5432 -U ejrf_odoo -d postgres -v ON_ERROR_STOP=1 -Atqc 'SELECT 1'
        if ($LASTEXITCODE -ne 0 -or $result -ne '1') {
            throw 'Cannot connect to PostgreSQL as ejrf_odoo. Run scripts/provision-postgres.ps1 after installing PostgreSQL.'
        }
        $serverVersion = & $psql.Source -h 127.0.0.1 -p 5432 -U ejrf_odoo -d postgres -v ON_ERROR_STOP=1 -Atqc 'SHOW server_version_num'
        if ($LASTEXITCODE -ne 0 -or $serverVersion -notmatch '^\d+$' -or [int]$serverVersion -lt 160000) {
            throw "PostgreSQL server 16 or newer is required; found version number: $serverVersion"
        }
    }
    finally {
        $env:PGPASSWORD = $previousPassword
    }
}

function Get-DevDatabaseExists {
    param([Parameter(Mandatory = $true)][hashtable]$Environment)

    $previousPassword = $env:PGPASSWORD
    try {
        $env:PGPASSWORD = $Environment.Settings['ODOO_DB_PASSWORD']
        $psql = (Get-PostgresClient).Source
        $result = & $psql -h 127.0.0.1 -p 5432 -U ejrf_odoo -d postgres -v ON_ERROR_STOP=1 -Atqc "SELECT 1 FROM pg_database WHERE datname = 'ejrf_dev'"
        if ($LASTEXITCODE -ne 0) {
            throw 'Could not check for the ejrf_dev database.'
        }
        return $result -eq '1'
    }
    finally {
        $env:PGPASSWORD = $previousPassword
    }
}
