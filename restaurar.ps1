param(
    [Parameter(Mandatory = $true, Position = 0)]
    [string]$Archivo
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

try {
    $ArchivePath = (Resolve-Path -LiteralPath $Archivo -ErrorAction Stop).Path
    if (-not (Test-Path -LiteralPath $ArchivePath -PathType Leaf)) {
        throw "No encuentro el archivo de respaldo: $Archivo"
    }

    & docker compose down
    if ($LASTEXITCODE -ne 0) {
        throw "No se pudo detener Docker Compose (código $LASTEXITCODE)."
    }

    & docker compose build app
    if ($LASTEXITCODE -ne 0) {
        throw "No se pudo construir la imagen de estudIA (código $LASTEXITCODE)."
    }

    $DockerCommand = Get-Command docker -ErrorAction Stop
    $StartInfo = New-Object System.Diagnostics.ProcessStartInfo
    $StartInfo.FileName = $DockerCommand.Source
    $StartInfo.Arguments = 'compose run --rm -T --entrypoint tar app -xzf - -C /data'
    $StartInfo.WorkingDirectory = $ProjectRoot
    $StartInfo.UseShellExecute = $false
    $StartInfo.RedirectStandardInput = $true
    $StartInfo.RedirectStandardOutput = $true
    $StartInfo.RedirectStandardError = $true

    $Process = New-Object System.Diagnostics.Process
    $Process.StartInfo = $StartInfo
    [void]$Process.Start()
    $OutputTask = $Process.StandardOutput.ReadToEndAsync()
    $ErrorOutputTask = $Process.StandardError.ReadToEndAsync()

    $ArchiveStream = [System.IO.File]::OpenRead($ArchivePath)
    try {
        $ArchiveStream.CopyTo($Process.StandardInput.BaseStream)
    }
    finally {
        $ArchiveStream.Dispose()
        $Process.StandardInput.Close()
    }

    $Process.WaitForExit()
    $Output = $OutputTask.GetAwaiter().GetResult()
    $ErrorOutput = $ErrorOutputTask.GetAwaiter().GetResult()
    if ($Process.ExitCode -ne 0) {
        throw "No se pudo restaurar el respaldo: $ErrorOutput $Output"
    }

    Write-Host 'Respaldo restaurado. Arrancá estudIA con iniciar.ps1.' -ForegroundColor Green
}
catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
