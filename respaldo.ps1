$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot
$BackupDir = Join-Path $ProjectRoot 'respaldo'
$BackupFile = Join-Path $BackupDir ("estudia-{0}.tar.gz" -f (Get-Date -Format 'yyyyMMdd-HHmmss'))

try {
    New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null

    $DockerCommand = Get-Command docker -ErrorAction Stop
    $StartInfo = New-Object System.Diagnostics.ProcessStartInfo
    $StartInfo.FileName = $DockerCommand.Source
    $StartInfo.Arguments = 'compose exec -T app tar -czf - -C /data .'
    $StartInfo.WorkingDirectory = $ProjectRoot
    $StartInfo.UseShellExecute = $false
    $StartInfo.RedirectStandardOutput = $true
    $StartInfo.RedirectStandardError = $true

    $Process = New-Object System.Diagnostics.Process
    $Process.StartInfo = $StartInfo
    [void]$Process.Start()
    $ErrorOutputTask = $Process.StandardError.ReadToEndAsync()

    $FileStream = [System.IO.File]::Open($BackupFile, [System.IO.FileMode]::CreateNew, [System.IO.FileAccess]::Write, [System.IO.FileShare]::None)
    try {
        $Process.StandardOutput.BaseStream.CopyTo($FileStream)
    }
    finally {
        $FileStream.Dispose()
    }

    $Process.WaitForExit()
    $ErrorOutput = $ErrorOutputTask.GetAwaiter().GetResult()
    if ($Process.ExitCode -ne 0) {
        Remove-Item $BackupFile -Force -ErrorAction SilentlyContinue
        throw "No se pudo crear el respaldo: $ErrorOutput"
    }

    Write-Host "Respaldo creado: $BackupFile" -ForegroundColor Green
}
catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
