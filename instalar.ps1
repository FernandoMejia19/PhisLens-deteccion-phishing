[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$ProjectRoot = $PSScriptRoot
$VirtualEnv = Join-Path $ProjectRoot '.venv'
$Python = Join-Path $VirtualEnv 'Scripts\python.exe'

function Find-Python {
    $command = Get-Command python -CommandType Application -ErrorAction SilentlyContinue
    if ($command) {
        return $command.Source
    }
    $launcher = Get-Command py -CommandType Application -ErrorAction SilentlyContinue
    if ($launcher) {
        return $launcher.Source
    }
    throw @'
No se encontró Python. Instala Python 3.13 de 64 bits desde https://www.python.org/downloads/
y marca la opción "Add Python to PATH". Después abre una terminal nueva.
'@
}

Write-Host 'Preparando PhisLens...' -ForegroundColor Cyan
if (-not (Test-Path -LiteralPath $Python)) {
    $systemPython = Find-Python
    Write-Host 'Creando el entorno virtual .venv...' -ForegroundColor Cyan
    if ([IO.Path]::GetFileName($systemPython) -ieq 'py.exe') {
        & $systemPython -3.13 -m venv $VirtualEnv
    }
    else {
        & $systemPython -m venv $VirtualEnv
    }
}

if (-not (Test-Path -LiteralPath $Python)) {
    throw 'No se pudo crear .venv. Comprueba que Python 3.13 esté instalado correctamente.'
}

Write-Host 'Instalando dependencias de Python. La primera vez puede tardar varios minutos...' -ForegroundColor Cyan
& $Python -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw 'No se pudo actualizar pip.' }
& $Python -m pip install -r (Join-Path $ProjectRoot 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'No se pudieron instalar las dependencias de Python.' }

Write-Host 'Instalando el frontend y Astro...' -ForegroundColor Cyan
& (Join-Path $ProjectRoot 'frontend\instalar.ps1')
if ($LASTEXITCODE -ne 0) { throw 'No se pudo preparar el frontend.' }

Write-Host ''
Write-Host 'PhisLens quedó instalado.' -ForegroundColor Green
Write-Host 'Consulta README.md para iniciar el backend y el frontend en dos terminales.'
