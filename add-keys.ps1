# Adds your cloud model keys to the local OmniRoute, then tests a reply.
# Keys are typed hidden, passed over stdin, and stored encrypted by OmniRoute.
param([switch]$DryRun)
$omni = Join-Path $env:APPDATA 'npm\node_modules\omniroute\bin\omniroute.mjs'
$base = 'http://127.0.0.1:20128'

if (-not (Test-Path $omni)) { Write-Host 'OmniRoute is not installed.' -ForegroundColor Red; exit 1 }
curl.exe -s -m 10 -o NUL $base
if ($LASTEXITCODE -ne 0) {
    Write-Host 'OmniRoute is not running. Double-click "Start Lostvayne.cmd", wait a minute, then try again.' -ForegroundColor Red
    exit 1
}

function Add-ProviderKey([string]$Provider, [string]$Label, [string]$Prefix) {
    if ($DryRun) { $key = $Prefix + 'dry-run' }
    else {
        $secure = Read-Host "Paste your $Label key ($Prefix...), or press Enter to skip" -AsSecureString
        $key = (New-Object System.Net.NetworkCredential('', $secure)).Password.Trim()
    }
    if (-not $key) { Write-Host "  Skipped $Label."; return $false }
    if (-not $key.StartsWith($Prefix)) {
        Write-Host "  That does not start with $Prefix, so it was not saved." -ForegroundColor Yellow
        return $false
    }
    $extra = @(); if ($DryRun) { $extra = @('--dry-run') }
    $key | node $omni --no-color providers add $Provider --credential-stdin @extra | Out-Host
    $ok = $LASTEXITCODE -eq 0
    $key = $null
    if ($ok) { Write-Host "  $Label OK." -ForegroundColor Green }
    else { Write-Host "  $Label could not be saved." -ForegroundColor Red }
    return $ok
}

$a = Add-ProviderKey 'nvidia' 'NVIDIA' 'nvapi-'
$b = Add-ProviderKey 'openrouter' 'OpenRouter' 'sk-or-'
if (-not ($a -or $b)) { Write-Host 'No keys were added.'; exit 1 }
if ($DryRun) { Write-Host 'Dry run finished; nothing was saved.'; exit 0 }

Write-Host 'Testing a cloud reply...'
$body = @{ model = 'ultron-free'; stream = $false; max_tokens = 60; reasoning_effort = 'none'
    messages = @(@{ role = 'user'; content = 'Say hi in five words' }) } | ConvertTo-Json -Depth 5
try {
    $r = Invoke-RestMethod "$base/v1/chat/completions" -Method Post -ContentType 'application/json' -Body $body -TimeoutSec 60
    Write-Host "SUCCESS ($($r.model)): $($r.choices[0].message.content)" -ForegroundColor Green
} catch {
    Write-Host "Keys saved, but the test failed: $($_.ErrorDetails.Message) $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
