# Run elevated only if Windows blocks the board's LAN connection.
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
if (-not (Get-NetFirewallRule -Name 'MuseLocalTTS-Board' -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -Name 'MuseLocalTTS-Board' -DisplayName 'Muse local TTS - ESP32 only' -Direction Inbound -Action Allow -Protocol TCP -LocalAddress 192.168.18.90 -LocalPort 8765 -RemoteAddress 192.168.18.109 -Profile Private -Program (Join-Path $projectRoot '.venv\Scripts\python.exe') | Out-Null
}
