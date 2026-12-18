# Stotle setup. Run it by double-clicking "Install Stotle.bat".
# It changes nothing outside this folder except: two shortcuts (Desktop, Start menu) and, only if you
# say yes, Python or FFmpeg installed through winget. Run it again at any time; it skips what is done.
param(
  [switch]$Yes,            # answer yes to every question
  [switch]$NoLaunch,       # do not start Stotle at the end
  [switch]$SkipVoice,      # do not download the local voice
  [string]$ShortcutDir     # put the shortcut here instead of the Desktop and Start menu
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$root = Split-Path $PSScriptRoot -Parent
$step = 0; $total = 6
function Step($t) { $script:step++; Write-Host ""; Write-Host "  [$script:step/$total] $t" -ForegroundColor Magenta }
function Ok($t)   { Write-Host "        $t" -ForegroundColor Green }
function Note($t) { Write-Host "        $t" -ForegroundColor DarkGray }
function Warn($t) { Write-Host "        $t" -ForegroundColor Yellow }
function Ask($q)  { if ($Yes) { return $true }; $a = Read-Host "        $q [Y/n]"; return ($a -eq '' -or $a -match '^[Yy]') }
function Find-Python {
  $cands = @()
  if (Get-Command py -ErrorAction SilentlyContinue) { $cands += ,@('py', '-3') }
  if (Get-Command python -ErrorAction SilentlyContinue) { $cands += ,@('python') }
  foreach ($d in (Get-ChildItem "$env:LOCALAPPDATA\Programs\Python" -Directory -ErrorAction SilentlyContinue | Sort-Object Name -Descending)) {
    if (Test-Path "$($d.FullName)\python.exe") { $cands += ,@("$($d.FullName)\python.exe") }
  }
  foreach ($c in $cands) {
    $exe = $c[0]; $pre = @($c | Select-Object -Skip 1)
    try {
      $v = & $exe @pre -c "import sys; print('%d.%d' % sys.version_info[:2]); print(sys.executable)" 2>$null
      if ($LASTEXITCODE -eq 0 -and $v -and $v.Count -ge 2) {
        $parts = $v[0].Split('.')
        if ([int]$parts[0] -eq 3 -and [int]$parts[1] -ge 10) { return @{ Path = $v[1]; Version = $v[0] } }
      }
    } catch {}
  }
  return $null
}

Write-Host ""
Write-Host "  Stotle setup" -ForegroundColor Magenta
Write-Host "  Everything stays in $root" -ForegroundColor DarkGray

# ---------------------------------------------------------------- 1. Python
Step "Python"
$py = Find-Python
if (-not $py) {
  if ((Get-Command winget -ErrorAction SilentlyContinue) -and (Ask "Python 3.10 or newer was not found. Install Python 3.12 now?")) {
    winget install -e --id Python.Python.3.12 --scope user --accept-source-agreements --accept-package-agreements | Out-Null
    $py = Find-Python
  }
  if (-not $py) {
    Warn "Python is needed. Install it from https://www.python.org/downloads/ (tick 'Add python.exe to PATH'), then run this again."
    exit 1
  }
}
Ok "Python $($py.Version) found"

# ---------------------------------------------------------------- 2. Stotle's own packages
Step "Stotle's packages (a few minutes the first time)"
$venvPy = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $venvPy)) {
  & $py.Path -m venv (Join-Path $root '.venv')
  if ($LASTEXITCODE -ne 0) { Warn "Could not create Stotle's Python folder (.venv)."; exit 1 }
}
& $venvPy -m pip install --quiet --disable-pip-version-check --upgrade pip
& $venvPy -m pip install --quiet --disable-pip-version-check -r (Join-Path $root 'requirements.txt')
if ($LASTEXITCODE -ne 0) { Warn "Some packages did not install. Check your internet connection and run this again."; exit 1 }
Ok "Packages installed in .venv (your other Python programs are untouched)"

# ---------------------------------------------------------------- 3. Local voice
Step "Local voice (about 115 MB, so Stotle can speak without going online)"
$voiceDir = Join-Path $root 'data\models_voice'
New-Item -ItemType Directory -Force $voiceDir | Out-Null
$voiceBase = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0'
if ($SkipVoice) { Note "Skipped." }
else {
  foreach ($f in 'kokoro-v1.0.int8.onnx', 'voices-v1.0.bin') {
    $dst = Join-Path $voiceDir $f
    if ((Test-Path $dst) -and (Get-Item $dst).Length -gt 1MB) { continue }
    try {
      Invoke-WebRequest -UseBasicParsing "$voiceBase/$f" -OutFile "$dst.part"
      Move-Item -Force "$dst.part" $dst
    } catch {
      Remove-Item "$dst.part" -ErrorAction SilentlyContinue
      Warn "Could not download $f. Stotle will work, but stay silent until you run this again."
    }
  }
  if ((Test-Path "$voiceDir\kokoro-v1.0.int8.onnx") -and (Test-Path "$voiceDir\voices-v1.0.bin")) { Ok "Voice ready" }
}

# ---------------------------------------------------------------- 4. Helpers
Step "Helpers"
$browser = @("$env:ProgramFiles\Google\Chrome\Application\chrome.exe", "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
             "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe") |
           Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
if ($browser) { Ok "Browser for web tasks: $(Split-Path $browser -Leaf)" } else { Warn "Chrome or Edge was not found: Browser Use needs one of them." }
if (Get-Command ffmpeg -ErrorAction SilentlyContinue) { Ok "FFmpeg found" }
elseif ((Get-Command winget -ErrorAction SilentlyContinue) -and (Ask "FFmpeg (used for video and voice notes) was not found. Install it now?")) {
  winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements | Out-Null
  Ok "FFmpeg installed (it is found after you sign out and in, or restart)"
} else { Note "FFmpeg not installed: video and voice notes need it. Chat works without it." }
$comfy = if ($env:COMFY_DIR) { $env:COMFY_DIR } else { 'C:\ComfyUI' }
if (Test-Path "$comfy\main.py") { Ok "ComfyUI found at $comfy (pictures, video, music)" }
else { Note "ComfyUI not found at ${comfy}: pictures, video and music stay off until you add it (see the README)." }

# ---------------------------------------------------------------- 5. Your chat model
Step "Your chat model"
$found = $null
foreach ($p in 18080, 8080, 1234, 11434) {
  try {
    $r = Invoke-RestMethod -TimeoutSec 2 "http://127.0.0.1:$p/v1/models"
    if ($r.data -and $r.data[0].id) { $found = @{ Port = $p; Id = $r.data[0].id }; break }
  } catch {}
}
if ($found) { Ok "Found a model server on port $($found.Port) ($($found.Id)). Stotle will use it." }
else {
  Note "No model server is running right now. Stotle finds one by itself when you start it:"
  Note "  - LM Studio: load a model, then turn on its local server (port 1234)"
  Note "  - Ollama: it is ready as soon as a model is pulled (port 11434)"
  Note "  - llama.cpp: llama-server -m your-model.gguf --port 18080 --jinja -ngl 99"
}

# ---------------------------------------------------------------- 6. Shortcuts and settings
Step "Shortcuts"
$dataDir = Join-Path $root 'data'
New-Item -ItemType Directory -Force $dataDir | Out-Null
$settingsPath = Join-Path $dataDir 'settings.json'
if (-not (Test-Path $settingsPath)) {
  [IO.File]::WriteAllText($settingsPath, "{`n  `"app_window`": true`n}`n", (New-Object Text.UTF8Encoding($false)))
}
$places = if ($ShortcutDir) { @($ShortcutDir) } else { @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs')) }
$shell = New-Object -ComObject WScript.Shell
foreach ($place in $places) {
  if (-not $place) { continue }
  New-Item -ItemType Directory -Force $place | Out-Null
  $lnk = $shell.CreateShortcut((Join-Path $place 'Stotle.lnk'))
  $lnk.TargetPath = Join-Path $root 'stotle-launch.bat'
  $lnk.WorkingDirectory = $root
  $lnk.IconLocation = (Join-Path $root 'brand\stotle.ico')
  $lnk.WindowStyle = 7
  $lnk.Description = 'Stotle, your private AI companion'
  $lnk.Save()
}
Ok "Stotle is on your Desktop and in the Start menu"

Write-Host ""
Write-Host "  Done. Open Stotle from the Desktop or the Start menu." -ForegroundColor Green
Write-Host "  It runs in its own window; close the small Stotle console window to stop it." -ForegroundColor DarkGray
Write-Host ""
if (-not $NoLaunch -and (Ask "Start Stotle now?")) {
  Start-Process -FilePath (Join-Path $root 'stotle-launch.bat') -WorkingDirectory $root -WindowStyle Minimized
}
