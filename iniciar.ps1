$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

function Invoke-Docker {
    param([string[]]$Arguments)

    $Output = & docker @Arguments
    $ExitCode = $LASTEXITCODE
    if ($ExitCode -ne 0) {
        throw "Docker falló (código $ExitCode): docker $($Arguments -join ' ')"
    }
    return $Output
}

try {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        throw "No encuentro Docker. Instalá Docker Desktop para Windows: https://docs.docker.com/desktop/setup/install/windows-install/"
    }

    Invoke-Docker -Arguments @('compose', 'version') | Out-Host
    Invoke-Docker -Arguments @('info', '--format', '{{.ServerVersion}}') | Out-Null

    if (-not (Test-Path '.env')) {
        Copy-Item '.env.example' '.env'
        Write-Host 'Creé .env desde .env.example. La clave Gemini es opcional; también podés configurarla desde Ajustes.'
    }

    Write-Host 'Construyendo y arrancando estudIA...'
    Invoke-Docker -Arguments @('compose', 'up', '-d', '--build') | Out-Host

    $Address = (Invoke-Docker -Arguments @('compose', 'port', 'app', '8000') | Select-Object -First 1).Trim()
    if ([string]::IsNullOrWhiteSpace($Address)) {
        throw 'Docker arrancó, pero no pude determinar el puerto local publicado.'
    }

    Write-Host "estudIA se está iniciando. Abrí: http://$Address/ui" -ForegroundColor Green
    Write-Host 'Estado: docker compose ps'
    Write-Host 'Para detenerla sin borrar los datos: powershell -ExecutionPolicy Bypass -File .\detener.ps1'
}
catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
