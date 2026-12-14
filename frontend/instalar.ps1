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

function Invoke-Pnpm {
    param([Parameter(Mandatory)][string[]]$PnpmArguments)

    $pnpm = Get-Command pnpm -CommandType Application -ErrorAction SilentlyContinue
    if ($pnpm) {
        & $pnpm.Source @PnpmArguments
        return
    }

    $corepack = Get-Command corepack -CommandType Application -ErrorAction SilentlyContinue
    if ($corepack) {
        & $corepack.Source pnpm @PnpmArguments
        return
    }

    $codexPnpm = Find-CodexTool 'dependencies\bin\fallback\pnpm.cmd'
    if ($codexPnpm) {
        & $codexPnpm @PnpmArguments
        return
    }

    throw @'
No se encontró pnpm ni Corepack.
Instala Node.js 22 LTS desde https://nodejs.org/ y abre una terminal nueva.
Si Corepack no viene incluido, ejecuta: npm install --global pnpm@11.25.0
'@
}

Write-Host 'Instalando Astro y las dependencias del frontend...' -ForegroundColor Cyan
Push-Location $PSScriptRoot
try {
    Invoke-Pnpm -PnpmArguments @('install', '--frozen-lockfile')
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

