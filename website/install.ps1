# One-line install for Stotle:   irm https://aathebuilder.github.io/stotle/install.ps1 | iex
# Downloads the latest release into a Stotle folder in your user folder, then runs its setup.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$dest = Join-Path $HOME 'Stotle'
$zip = Join-Path $env:TEMP 'Stotle.zip'
Write-Host ""
Write-Host "  Downloading Stotle to $dest ..." -ForegroundColor Magenta
Invoke-WebRequest -UseBasicParsing 'https://github.com/AATheBuilder/stotle/releases/latest/download/Stotle.zip' -OutFile $zip
New-Item -ItemType Directory -Force $dest | Out-Null
Expand-Archive -Path $zip -DestinationPath $dest -Force
Remove-Item $zip -Confirm:$false
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $dest 'setup\install.ps1')
