param([Parameter(Mandatory=$true)][string]$WavePath)
$ErrorActionPreference = 'Stop'
$player = New-Object System.Media.SoundPlayer
try { $player.SoundLocation = $WavePath; $player.PlaySync() } finally { $player.Dispose() }
