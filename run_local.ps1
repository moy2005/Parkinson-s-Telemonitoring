$ErrorActionPreference = "Stop"

$projectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$venvPython = Join-Path $projectDir ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $venvPython)) {
    Write-Host "Creando el entorno local con Python 3.10..."
    & py -3.10 -m venv (Join-Path $projectDir ".venv")
}

Write-Host "Instalando o comprobando dependencias..."
& $venvPython -m pip install --disable-pip-version-check -r (Join-Path $projectDir "requirements.txt")

Write-Host "Aplicacion disponible en http://127.0.0.1:5000/"
& $venvPython (Join-Path $projectDir "app.py")
