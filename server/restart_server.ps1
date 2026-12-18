# Restarts Stotle's app server (port 8070) and, with -Voice, its voice server (8072), with -Media its media server (8071), keeping them tied to the open Stotle window.
param([switch]$Voice, [switch]$Media, [switch]$Force)
# A restart cuts off whatever Stotle is doing, so it is refused while a task is running (use -Force to restart anyway).
try { $st = Invoke-RestMethod -TimeoutSec 5 http://127.0.0.1:8070/api/status; if ($st.runs -gt 0 -and -not $Force) { Write-Host "Stotle is in the middle of $($st.runs) task(s); not restarted. Try again when it has finished, or use -Force."; exit 2 } } catch {}
$root = Split-Path $PSScriptRoot -Parent
$owner = Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -match 'stotle_launcher\.py' } | Select-Object -First 1
if (-not $owner) { Write-Host "The Stotle window is not open; start it with stotle-launch.bat."; exit 1 }
$pyw = Join-Path $root '.venv\Scripts\pythonw.exe'
if (-not (Test-Path $pyw)) { $pyw = Join-Path (Split-Path (Get-Command python).Source) 'pythonw.exe' }
$env:STOTLE_OWNER_PID = "$($owner.ProcessId)"
$env:STRATA_DATA_DIR = Join-Path $root 'engine\app'
$env:STOTLE_STOP_COMFY = '1'
$comfy = if ($env:COMFY_DIR) { $env:COMFY_DIR } else { 'C:\ComfyUI' }
if ($Voice) {
  Get-NetTCPConnection -LocalPort 8072 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }
  Start-Sleep -Milliseconds 600
  Start-Process -FilePath $pyw -ArgumentList "`"$root\server\stotle_voice.py`"" -WorkingDirectory "$root\server" -WindowStyle Hidden `
    -RedirectStandardOutput "$root\logs\voice.out.log" -RedirectStandardError "$root\logs\voice.err.log"
  Write-Host "Stotle voice restarted."
}
if ($Media) {
  Get-NetTCPConnection -LocalPort 8071 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }
  Start-Sleep -Milliseconds 600
  Start-Process -FilePath (Join-Path $comfy '.venv\Scripts\pythonw.exe') -ArgumentList "`"$root\server\stotle_media.py`"" -WorkingDirectory "$root\server" -WindowStyle Hidden `
    -RedirectStandardOutput "$root\logs\media.out.log" -RedirectStandardError "$root\logs\media.err.log"
  Write-Host "Stotle media server restarted."
}
Get-NetTCPConnection -LocalPort 8070 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }
Start-Sleep -Milliseconds 800
Start-Process -FilePath $pyw -ArgumentList "`"$root\server\stotle_server.py`"" -WorkingDirectory "$root\server" -WindowStyle Hidden `
  -RedirectStandardOutput "$root\logs\server.out.log" -RedirectStandardError "$root\logs\server.err.log"
Write-Host "Stotle server restarted (watching window pid $($owner.ProcessId))."
