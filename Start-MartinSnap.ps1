param([ValidateRange(1024, 65535)][int]$Port = 8000)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$taskPython = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $taskPython)) {
    Write-Host 'Bitte zuerst die Einrichtung aus README.md ausführen.'
    exit 1
}
if (-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'static/index.html'))) {
    Write-Host 'Frontend fehlt. Zuerst npm ci und npm run build ausführen.'
    exit 1
}
Write-Host ''
Write-Host 'MartinSnap - Die Abschluss-Regie' -ForegroundColor Green
Write-Host "Regie:  http://127.0.0.1:$Port"
Write-Host "Beamer: http://127.0.0.1:$Port/?display=1"
Write-Host 'Beenden mit Strg+C. Blink-Account optional in data/blink.local.toml hinterlegen.'
Write-Host ''
& $taskPython -m uvicorn hutcam.app:app --host 127.0.0.1 --port $Port --no-access-log
exit $LASTEXITCODE
