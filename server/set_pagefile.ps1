# Sets the C: page file to a fixed 64 GB minimum and 128 GB maximum (needs administrator rights; takes effect after a restart).
# Undo: Settings > System > About > Advanced system settings > Performance > Settings > Advanced > Virtual memory > "Automatically manage".
$log = Join-Path (Split-Path $PSScriptRoot -Parent) "logs\pagefile_change.log"
try {
    $cs = Get-CimInstance Win32_ComputerSystem
    if ($cs.AutomaticManagedPagefile) { Set-CimInstance -InputObject $cs -Property @{ AutomaticManagedPagefile = $false } }
    $pf = Get-CimInstance Win32_PageFileSetting | Where-Object { $_.Name -like "C:*" }
    if ($pf) { Set-CimInstance -InputObject $pf -Property @{ InitialSize = [uint32]65536; MaximumSize = [uint32]131072 } }
    else { New-CimInstance -ClassName Win32_PageFileSetting -Property @{ Name = "C:\pagefile.sys"; InitialSize = [uint32]65536; MaximumSize = [uint32]131072 } | Out-Null }
    $now = Get-CimInstance Win32_PageFileSetting | ForEach-Object { "$($_.Name) $($_.InitialSize)-$($_.MaximumSize) MB" }
    "$(Get-Date -Format s) OK automatic=$((Get-CimInstance Win32_ComputerSystem).AutomaticManagedPagefile) $now" | Out-File $log -Append -Encoding utf8
} catch {
    "$(Get-Date -Format s) FAILED $($_.Exception.Message)" | Out-File $log -Append -Encoding utf8
}
