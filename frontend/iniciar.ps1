[CmdletBinding()]
param(
    [string]$HostAddress = '127.0.0.1',
    [int]$Port = 4321
)

$ErrorActionPreference = 'Stop'
$astroEntry = Join-Path $PSScriptRoot 'node_modules\astro\astro.js'

function Find-CodexNode {
    $windowsApps = Join-Path $env:ProgramFiles 'WindowsApps'
    $runtimes = Get-ChildItem -LiteralPath $windowsApps -Directory -Filter 'OpenAI.CodexPrimaryRuntime*' -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending
    foreach ($runtime in $runtimes) {
        $candidate = Join-Path $runtime.FullName 'dependencies\node\bin\node.exe'
        if (Test-Path -LiteralPath $candidate) {
            return $candidate
        }
    }
    return $null
}

$nodeCommand = Get-Command node -CommandType Application -ErrorAction SilentlyContinue
$node = if ($nodeCommand) { $nodeCommand.Source } else { Find-CodexNode }
if (-not $node) {
    throw 'No se encontro Node.js. Instala la version LTS desde https://nodejs.org/.'
}

if (-not (Test-Path -LiteralPath $astroEntry)) {
    Write-Host 'Faltan las dependencias; ejecutando la instalacion primero...' -ForegroundColor Yellow
    & (Join-Path $PSScriptRoot 'instalar.ps1')
}

$env:ASTRO_TELEMETRY_DISABLED = '1'
Write-Host "Iniciando PhisLens en http://${HostAddress}:$Port" -ForegroundColor Cyan
Push-Location $PSScriptRoot
try {
    & $node $astroEntry dev --host $HostAddress --port $Port
}
finally {
    Pop-Location
}

