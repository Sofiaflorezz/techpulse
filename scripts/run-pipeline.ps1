$projectRoot = Split-Path -Parent $PSScriptRoot
$logDirectory = Join-Path $projectRoot "logs"
New-Item -Path $logDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
$logPath = Join-Path $logDirectory "pipeline_$(Get-Date -Format 'yyyyMMdd_HHmmss').log"

Push-Location $projectRoot
try {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        throw "Docker CLI was not found. Install Docker Desktop and ensure it is available in PATH."
    }

    $command = 'docker compose run --rm techpulse > "{0}" 2>&1' -f $logPath
    & $env:ComSpec /d /s /c $command
    $exitCode = $LASTEXITCODE
    Get-Content -Path $logPath -ErrorAction Stop
    if ($exitCode -ne 0) {
        throw "Docker Compose failed with exit code $exitCode. See log: $logPath"
    }
}
finally {
    Pop-Location
}
