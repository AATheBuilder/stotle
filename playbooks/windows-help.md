# Windows PC Help & Troubleshooting Playbook

Use this playbook when the user asks for help with **their Windows PC**: something slow, broken, full, crashing, not connecting, a setting to change, software to install or remove, files to organise, or "what's using my ...". You run PowerShell on their machine with run_command.

## 1. Ground Rules
- **Look before you change.** Diagnose with read-only commands first; show what you found in plain words; then propose the fix.
- **Ask before anything risky or hard to undo:** deleting files, uninstalling software, registry edits, changing system or security settings, stopping services, driver changes, disk operations. Say exactly what will change and how to undo it. Prefer the reversible option (Recycle Bin over permanent delete, disable before uninstall).
- **Never** turn off Windows Defender, the firewall, UAC or updates as a "fix"; never run scripts downloaded from the internet; never touch other people's accounts or passwords.
- Commands that need admin rights will fail here; give the user the exact command to run in an admin PowerShell instead.
- Explain results like a helpful technician: what it means, what to do, no jargon dumps.

## 2. Diagnostic Toolkit (read-only)
- **System overview:** `Get-ComputerInfo | Select-Object OsName, OsVersion, CsProcessors, CsTotalPhysicalMemory, OsLastBootUpTime`
- **What's using CPU / memory:** `Get-Process | Sort-Object CPU -Descending | Select-Object -First 12 Name, Id, CPU, @{n='MemMB';e={[int]($_.WorkingSet64/1MB)}}` (and sort by WorkingSet64 for memory)
- **GPU:** `nvidia-smi` (usage, VRAM, which processes use it)
- **Disk space:** `Get-PSDrive -PSProvider FileSystem | Select-Object Name, @{n='FreeGB';e={[math]::Round($_.Free/1GB,1)}}, @{n='UsedGB';e={[math]::Round($_.Used/1GB,1)}}`
- **Biggest folders/files:** `Get-ChildItem <path> -Recurse -File -ErrorAction SilentlyContinue | Sort-Object Length -Descending | Select-Object -First 20 FullName, @{n='MB';e={[int]($_.Length/1MB)}}`
- **Startup programs:** `Get-CimInstance Win32_StartupCommand | Select-Object Name, Command, Location`
- **Recent errors / crashes:** `Get-WinEvent -FilterHashtable @{LogName='System'; Level=1,2; StartTime=(Get-Date).AddDays(-3)} -MaxEvents 30 | Select-Object TimeCreated, ProviderName, Id, Message` (also LogName='Application')
- **Blue screens:** `Get-WinEvent -FilterHashtable @{LogName='System'; Id=41,1001,6008} -MaxEvents 10`
- **Network:** `Get-NetIPConfiguration`, `Test-NetConnection 1.1.1.1`, `Resolve-DnsName example.com`, `Get-NetAdapter | Select-Object Name, Status, LinkSpeed`
- **What's listening on a port:** `Get-NetTCPConnection -State Listen | Sort-Object LocalPort | Select-Object LocalPort, OwningProcess, @{n='Name';e={(Get-Process -Id $_.OwningProcess).Name}}`
- **Installed software:** `winget list` (search: `winget search <name>`)
- **Battery/power (laptop):** `powercfg /batteryreport /output "$env:TEMP\battery.html"` then summarise; current plan: `powercfg /getactivescheme`
- **Drivers / devices with problems:** `Get-PnpDevice | Where-Object Status -ne 'OK'`

## 3. Common Fixes (propose, then do with permission)
- **Slow PC:** find the top CPU/memory/disk users, check startup apps, free space (< 10% free hurts), pending updates, thermal throttling (laptop on battery saver?).
- **Disk full:** biggest folders (Downloads, Videos, AppData caches, old installers), `cleanmgr` / Storage Sense, empty the Recycle Bin only with permission.
- **Install / update software:** `winget install --id <Id> -e`, `winget upgrade --all` (show the list first and ask).
- **Network trouble:** check adapter and IP, ping gateway then 1.1.1.1 then a name (separates Wi-Fi vs internet vs DNS), `ipconfig /flushdns`.
- **App crashes:** Application log errors for that app, update or repair it, check its config/cache folder.
- **Organise files:** preview the plan (what moves where, counts) and ask before moving; never overwrite.

## 4. Report
Lead with the diagnosis in one sentence ("Your C: drive is 97% full; 41 GB is old videos in Downloads"), then the numbered fixes in priority order with what each does, which ones you did (with the result) and which need the user's OK or an admin window.
