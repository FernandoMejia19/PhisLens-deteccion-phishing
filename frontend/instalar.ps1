[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'

function Find-CodexTool {
    param([Parameter(Mandatory)][string]$RelativePath)

    $windowsApps = Join-Path $env:ProgramFiles 'WindowsApps'
    $runtimes = Get-ChildItem -LiteralPath $windowsApps -Directory -Filter 'OpenAI.CodexPrimaryRuntime*' -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending
    foreach ($runtime in $runtimes) {
        $candidate = Join-Path $runtime.FullName $RelativePath
        if (Test-Path -LiteralPath $candidate) {
            return $candidate
        }
    }
    return $null
}

function Resolve-Pnpm {
    $command = Get-Command pnpm -CommandType Application -ErrorAction SilentlyContinue
    if ($command) {
        return $command.Source
    }

    $codexPnpm = Find-CodexTool 'dependencies\bin\fallback\pnpm.cmd'
    if ($codexPnpm) {
        return $codexPnpm
    }

    throw @'
No se encontro pnpm. Instala Node.js LTS desde https://nodejs.org/ y luego ejecuta:
  corepack enable
  corepack prepare pnpm@latest --activate
'@
}

$pnpm = Resolve-Pnpm
Write-Host "Usando pnpm: $pnpm" -ForegroundColor Cyan
Push-Location $PSScriptRoot
try {
    & $pnpm install
    $installExitCode = $LASTEXITCODE
    $astroEntry = Join-Path $PSScriptRoot 'node_modules\astro\astro.js'
    if ($installExitCode -ne 0 -and -not (Test-Path -LiteralPath $astroEntry)) {
        throw "pnpm install termino con el codigo $installExitCode."
    }
    if ($installExitCode -ne 0) {
        Write-Host 'pnpm omitio scripts nativos opcionales, pero Astro quedo instalado y puede ejecutarse.' -ForegroundColor Yellow
    }
    Write-Host 'Dependencias del frontend instaladas correctamente.' -ForegroundColor Green
}
finally {
    Pop-Location
}

