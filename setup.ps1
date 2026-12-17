param(
    [switch]$SkipFrontendInstall,
    [string]$AiRoot = ""
)

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$backend = Join-Path $root "backend"

if (-not $AiRoot) {
    $candidate = Resolve-Path (Join-Path $root "..\AI-Proctoring-System") -ErrorAction SilentlyContinue
    if ($candidate) {
        $AiRoot = $candidate.Path
    }
}

Write-Host "EduLearn setup"

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "Python is required and must be available on PATH."
}
if (-not $SkipFrontendInstall -and -not (Get-Command npm -ErrorAction SilentlyContinue)) {
    throw "Node.js/npm is required and must be available on PATH."
}

$envPath = Join-Path $backend ".env"
if (-not (Test-Path $envPath)) {
    Copy-Item (Join-Path $backend ".env.example") $envPath
    $secret = python -c "import secrets; print(secrets.token_urlsafe(64))"
    $lines = Get-Content $envPath
    $lines = $lines | ForEach-Object {
        if ($_ -match '^SECRET_KEY=') {
            "SECRET_KEY=$secret"
        } elseif ($_ -match '^PROCTORING_API_KEY=') {
            "PROCTORING_API_KEY=replace-with-the-AI-service-local-key"
        } else {
            $_
        }
    }
    [IO.File]::WriteAllText(
        $envPath,
        (($lines -join "`n") + "`n"),
        [Text.UTF8Encoding]::new($false)
    )
    Write-Host "Created $envPath"
} else {
    Write-Host "Preserved existing $envPath"
    $secret = python -c "import secrets; print(secrets.token_urlsafe(64))"
    $lines = Get-Content $envPath
    $secretLine = $lines | Where-Object { $_ -match '^SECRET_KEY=' } | Select-Object -First 1
    if (-not $secretLine -or $secretLine -match 'replace-with|^SECRET_KEY=$') {
        $replaced = $false
        $lines = $lines | ForEach-Object {
            if ($_ -match '^SECRET_KEY=') {
                $replaced = $true
                "SECRET_KEY=$secret"
            } else {
                $_
            }
        }
        if (-not $replaced) {
            $lines += "SECRET_KEY=$secret"
        }
        [IO.File]::WriteAllText(
            $envPath,
            (($lines -join "`n") + "`n"),
            [Text.UTF8Encoding]::new($false)
        )
        Write-Host "Added a local Django SECRET_KEY to the existing environment file."
    }

    $lines = Get-Content $envPath
    $urlLine = $lines | Where-Object { $_ -match '^PROCTORING_API_URL=' } | Select-Object -First 1
    if (-not $urlLine) {
        $lines += "PROCTORING_API_URL=http://127.0.0.1:8001"
        [IO.File]::WriteAllText(
            $envPath,
            (($lines -join "`n") + "`n"),
            [Text.UTF8Encoding]::new($false)
        )
        Write-Host "Added the default local FastAPI URL."
    }

        if ($AiRoot -and (Test-Path (Join-Path $AiRoot ".env"))) {
            $aiKeyLine = Get-Content (Join-Path $AiRoot ".env") |
                Where-Object { $_ -match '^PROCTORING_API_KEY=' } |
                Select-Object -First 1
            if ($aiKeyLine) {
                $lines = Get-Content $envPath
                $replacedKey = $false
                $lines = $lines | ForEach-Object {
                    if ($_ -match '^PROCTORING_API_KEY=') {
                        $replacedKey = $true
                        $aiKeyLine
                    } else {
                        $_
                    }
                }
                if (-not $replacedKey) {
                    $lines += $aiKeyLine
                }
                [IO.File]::WriteAllText(
                    $envPath,
                    (($lines -join "`n") + "`n"),
                    [Text.UTF8Encoding]::new($false)
                )
                Write-Host "Synchronized PROCTORING_API_KEY with the sibling AI service."
            }
        }
}

Push-Location $backend
try {
    if (-not (Test-Path ".venv")) {
        python -m venv .venv
    }
    & .\.venv\Scripts\python.exe -m pip install --upgrade pip
    & .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    & .\.venv\Scripts\python.exe manage.py migrate
    & .\.venv\Scripts\python.exe manage.py seed_demo
    & .\.venv\Scripts\python.exe manage.py check
} finally {
    Pop-Location
}

if (-not $SkipFrontendInstall) {
    Push-Location $root
    try {
        npm ci
        npm run build
    } finally {
        Pop-Location
    }
}

Write-Host ""
Write-Host "EduLearn setup complete."
Write-Host "Start with: .\start.ps1"
