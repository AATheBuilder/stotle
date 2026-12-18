param([string]$Vocab = "en")
# Saves the drafter vocabulary in Strata's run config for Stotle's model (a backup is kept beside it).
$cfg = Join-Path $env:LOCALAPPDATA "Strata\launch\gsq-rco-iq3_xxs-256k.json"
if (-not (Test-Path $cfg)) { Write-Host "config not found: $cfg"; exit 1 }
$bak = "$cfg.pre-vocab.bak"
if (-not (Test-Path $bak)) { Copy-Item $cfg $bak }
$py = @"
import json, sys
p, v = sys.argv[1], sys.argv[2]
d = json.load(open(p, encoding='utf-8-sig'))
old = d.get('draft_vocab')
d['draft_vocab'] = v
json.dump(d, open(p, 'w', encoding='utf-8'), indent=2)
print('draft_vocab:', old, '->', v)
"@
$tmp = Join-Path $env:TEMP "stotle_set_vocab.py"
Set-Content -Path $tmp -Value $py -Encoding utf8
python $tmp $cfg $Vocab
Copy-Item $cfg (Join-Path (Split-Path $PSScriptRoot -Parent) "logs\strata-run-config.json") -Force
