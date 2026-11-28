$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
try {
    $health = Invoke-RestMethod 'http://192.168.18.90:8765/health' -TimeoutSec 2
    if ($health.service -eq 'muse-local-tts') { Write-Output 'Muse local TTS is already running.'; exit 0 }
} catch { }
$process = Start-Process -FilePath (Join-Path $projectRoot '.venv\Scripts\python.exe') -ArgumentList '-u','scripts\local-tts-server.py' -WorkingDirectory $projectRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $projectRoot 'logs\local-tts-server.txt') -RedirectStandardError (Join-Path $projectRoot 'logs\local-tts-server-error.txt') -PassThru
Write-Output "Muse local TTS started (PID $($process.Id))."
