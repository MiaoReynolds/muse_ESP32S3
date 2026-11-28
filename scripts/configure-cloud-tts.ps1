$projectRoot = Split-Path $PSScriptRoot -Parent
Start-Process -FilePath (Join-Path $projectRoot '.venv\Scripts\python.exe') -ArgumentList 'scripts\configure-cloud-tts.py' -WorkingDirectory $projectRoot -WindowStyle Hidden -RedirectStandardError (Join-Path $projectRoot 'logs\cloud-tts-ui-error.txt') -RedirectStandardOutput (Join-Path $projectRoot 'logs\cloud-tts-ui-out.txt')
