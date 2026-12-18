# Removes what "Install Stotle" added: the two shortcuts and Stotle's Python folder (.venv).
# Your chats, pictures and settings in the data folder are kept. Delete the Stotle folder yourself to remove everything.
$root = Split-Path $PSScriptRoot -Parent
foreach ($place in [Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs')) {
  $lnk = Join-Path $place 'Stotle.lnk'
  if (Test-Path $lnk) { Remove-Item $lnk -Confirm:$false; Write-Host "Removed $lnk" }
}
$venv = Join-Path $root '.venv'
if (Test-Path $venv) { Remove-Item $venv -Recurse -Force -Confirm:$false; Write-Host "Removed $venv" }
Write-Host "Stotle's shortcuts and packages are removed. Your data is still in $root\data"
