param([int]$Port = 8791)
$ErrorActionPreference = 'Stop'
$previewRoot = Join-Path (Split-Path $PSScriptRoot -Parent) 'web\acquisition-mvp'
Write-Host "MVP local: http://127.0.0.1:$Port"
Write-Host 'Solo demostracion. Ctrl+C para detener.'
python -m http.server $Port --bind 127.0.0.1 --directory $previewRoot
