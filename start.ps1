$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$backend = Join-Path $root "backend"
$envPath = Join-Path $backend ".env"
$envLines = Get-Content $envPath -ErrorAction SilentlyContinue
$apiUrlLine = $envLines | Where-Object { $_ -match '^PROCTORING_API_URL=' } | Select-Object -First 1
$apiKeyLine = $envLines | Where-Object { $_ -match '^PROCTORING_API_KEY=' } | Select-Object -First 1
$apiUrl = if ($apiUrlLine) { $apiUrlLine.Substring("PROCTORING_API_URL=".Length) } else { "http://127.0.0.1:8001" }
$apiKey = if ($apiKeyLine) { $apiKeyLine.Substring("PROCTORING_API_KEY=".Length) } else { "" }

Start-Process -FilePath "powershell.exe" -ArgumentList @(
    "-NoExit",
    "-Command",
    "Set-Location '$backend'; `$env:PROCTORING_API_URL='$apiUrl'; `$env:PROCTORING_API_KEY='$apiKey'; & .\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000"
) | Out-Null

Start-Process -FilePath "powershell.exe" -ArgumentList @(
    "-NoExit",
    "-Command",
    "Set-Location '$root'; npm run dev -- --host 127.0.0.1"
) | Out-Null

Write-Host "Django: http://127.0.0.1:8000"
Write-Host "React:  http://127.0.0.1:8443"
