# Saves a free Hugging Face key (type "Read") for drawing the figures, after trying it.
# It is typed hidden, never shown, and kept in env\huggingface.env, which is not part of the repository.
$file = Join-Path $PSScriptRoot 'env\huggingface.env'
Write-Host ''
Write-Host 'You need a free key of the type "Read" from https://huggingface.co/settings/tokens'
Write-Host 'Paste it here (right click). You will not see it while you type.'
$secure = Read-Host 'Hugging Face key (hf_...), or just Enter to stop' -AsSecureString
$key = (New-Object System.Net.NetworkCredential('', $secure)).Password.Trim()
if (-not $key) { Write-Host 'Nothing was changed.'; exit 0 }
if ($key -notmatch '^hf_[A-Za-z0-9]{20,}$') { Write-Host 'That does not look like a Hugging Face key (hf_...), so it was not saved.' -ForegroundColor Yellow; exit 1 }
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
try { $null = Invoke-RestMethod 'https://huggingface.co/api/whoami-v2' -Headers @{ Authorization = "Bearer $key" } -TimeoutSec 20 }
catch { Write-Host 'Hugging Face did not accept this key, so it was not saved.' -ForegroundColor Red; exit 1 }
$null = New-Item -ItemType Directory -Force (Split-Path $file)
[IO.File]::WriteAllText($file, "HF_TOKEN=$key`n", (New-Object Text.UTF8Encoding $false))
$key = $null
Write-Host 'Saved, and it works. You can close this window.' -ForegroundColor Green
