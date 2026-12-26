# Stops everything "Start Lostvayne.cmd" starts: Lostvayne, its web page, OmniRoute and Ollama.
# Open Notebook (and its own Ollama on port 11435) is never touched. -Preview only lists.
param([switch]$Preview)

$here = [regex]::Escape($PSScriptRoot)
$all = @(Get-CimInstance Win32_Process)
$byId = @{}
foreach ($p in $all) { $byId[[int]$p.ProcessId] = $p }

function Test-Protected($p) {
    "$($p.CommandLine) $($p.ExecutablePath)" -match 'open-notebook' -or
    $p.Name -in 'explorer.exe', 'msedge.exe', 'svchost.exe', 'services.exe' -or
    $p.ProcessId -le 4 -or $p.ProcessId -eq $PID
}

$found = [ordered]@{}
function Add-Tree($p, [string]$what) {
    if (-not $p -or $found.Contains("$($p.ProcessId)") -or (Test-Protected $p)) { return }
    $found["$($p.ProcessId)"] = [pscustomobject]@{ Id = [int]$p.ProcessId; Name = $p.Name; Part = $what }
    # Windows reuses process ids, so a real child must also be younger than its parent.
    $all | Where-Object { $_.ParentProcessId -eq $p.ProcessId -and $_.CreationDate -ge $p.CreationDate } |
        ForEach-Object { Add-Tree $_ $what }
}

# The app goes first, so nothing is started again while the rest closes.
$all | Where-Object { $_.Name -in 'pythonw.exe', 'python.exe' -and $_.CommandLine -match 'ultron\.ultron_desktop' } |
    ForEach-Object { Add-Tree $_ 'Lostvayne app' }
$all | Where-Object { $_.Name -eq 'lostvayne.exe' -and $_.ExecutablePath -match $here } | ForEach-Object { Add-Tree $_ 'Lostvayne window' }
$all | Where-Object { $_.Name -in 'python.exe', 'ultron.exe' -and $_.CommandLine -match "ultron\.cli serve|$here.*ultron(\.exe)?`"?\s+gui" } |
    ForEach-Object { Add-Tree $_ 'Lostvayne server' }
$all | Where-Object { $_.Name -eq 'node.exe' -and $_.CommandLine -match "$here\\frontend" } |
    ForEach-Object { Add-Tree $_ 'Web page' }
$all | Where-Object { $_.Name -in 'node.exe', 'cmd.exe' -and $_.CommandLine -match 'npm\\+(node_modules\\omniroute|omniroute\.cmd)' } |
    ForEach-Object { Add-Tree $_ 'OmniRoute' }
$all | Where-Object { $_.Name -eq 'ollama app.exe' } | ForEach-Object { Add-Tree $_ 'Ollama' }
Get-NetTCPConnection -State Listen -LocalPort 11434 -ErrorAction SilentlyContinue |
    ForEach-Object { $byId[[int]$_.OwningProcess] } | Where-Object { $_.Name -eq 'ollama.exe' } |
    ForEach-Object { Add-Tree $_ 'Ollama' }

$all | Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -match 'hermes_cli\.main .*gateway run .*--idle-exit' } |
    ForEach-Object { Add-Tree $_ 'Hermes' }

if (-not $found.Count) { Write-Host 'Lostvayne is not running.'; exit 0 }
if ($Preview) { $found.Values | Format-Table -AutoSize; exit 0 }

$found.Values | ForEach-Object { Stop-Process -Id $_.Id -Force -Confirm:$false -ErrorAction SilentlyContinue }
foreach ($i in 1..12) {  # a busy laptop needs a moment to let go of them
    Start-Sleep -Seconds 1
    $left = @($found.Values | Where-Object { Get-Process -Id $_.Id -ErrorAction SilentlyContinue })
    if (-not $left) { break }
}
$found.Values | Group-Object Part | ForEach-Object { Write-Host "Stopped $($_.Name)" }
if ($left) {
    Write-Host "Still running: $(($left | ForEach-Object { "$($_.Name) ($($_.Id))" }) -join ', ')" -ForegroundColor Yellow
    exit 1
}
Write-Host 'Everything is stopped. Double-click Lostvayne to start again.' -ForegroundColor Green
