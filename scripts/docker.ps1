# Creates or updates the Docker container of the studio. Usage: docker.ps1 [create|update]
param([ValidateSet('create', 'update')][string]$Command = 'create')

function Invoke-Checked([string]$Program) {
    & $Program @args
    if ($LASTEXITCODE -ne 0) { throw "$Program $args failed" }
}

$ErrorActionPreference = 'Stop'
$oldDataDir = $env:CLIPWEAVER_DATA_DIR
Push-Location (Split-Path $PSScriptRoot)
try {
    if ($Command -eq 'update') { Invoke-Checked git pull --ff-only }

    # Like the studio itself: a data folder with the old name stays in use.
    $isSet = $env:CLIPWEAVER_DATA_DIR -or
        ((Test-Path .env) -and (Select-String -Path .env -Pattern '^ *CLIPWEAVER_DATA_DIR=.' -Quiet))
    if (-not $isSet -and (Test-Path "$HOME\.musvidgen") -and -not (Test-Path "$HOME\.clipweaver")) {
        $env:CLIPWEAVER_DATA_DIR = "$HOME\.musvidgen"
    }

    $studio = (Invoke-Checked docker compose config --format json | Out-String | ConvertFrom-Json).services.studio
    $dataDir = $studio.volumes[0].source
    New-Item -ItemType Directory -Force $dataDir | Out-Null

    if ($Command -eq 'update') { Invoke-Checked docker compose build --pull }
    else { Invoke-Checked docker compose build }
    # Always new, so that it gets a renewed certificate, and gone if HTTPS was switched off.
    Invoke-Checked docker compose --profile https rm --stop --force proxy
    $publicUrl = $studio.environment.CLIPWEAVER_PUBLIC_URL
    if ($publicUrl) {
        Invoke-Checked docker compose run --rm certificate
        Invoke-Checked docker compose up -d --wait --wait-timeout 60 studio proxy
    }
    else { Invoke-Checked docker compose up -d --wait --wait-timeout 60 }
    Write-Host "Studio: http://clipweaver.localhost:$($studio.environment.CLIPWEAVER_PORT)/"
    if ($publicUrl) { Write-Host "From other computers: $publicUrl/" }
    # Only there until the first account exists.
    $codeFile = Join-Path $dataDir 'studio-setup-code'
    if (Test-Path $codeFile) { Write-Host "Create your account there with the setup code $(Get-Content $codeFile)" }
    Write-Host "Data: $dataDir"
}
finally {
    $env:CLIPWEAVER_DATA_DIR = $oldDataDir
    Pop-Location
}
