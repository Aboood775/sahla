# Saves the clipboard into the repo-root .env as NAME=value, then clears the clipboard.
# The value is never printed. Usage: .\scripts\set-env-from-clipboard.ps1 GEMINI_API_KEY
param([Parameter(Mandatory = $true)][ValidatePattern('^[A-Z][A-Z0-9_]*$')][string]$Name)
$ErrorActionPreference = 'Stop'

$value = (Get-Clipboard -Raw)
if ($null -eq $value) { throw 'Clipboard is empty: copy the key first.' }
$value = $value.Trim()
if ($value.Length -lt 20 -or $value -match '\s') { throw 'Clipboard does not look like a key (too short or has spaces).' }

$envPath = Join-Path $PSScriptRoot '..\.env'
$content = if (Test-Path $envPath) { [IO.File]::ReadAllText($envPath) } else { '' }
$line = "$Name=$value"
$pattern = "(?m)^$Name=.*$"
if ([regex]::IsMatch($content, $pattern)) {
    $content = [regex]::Replace($content, $pattern, { param($m) $line })
} else {
    if ($content.Length -gt 0 -and -not $content.EndsWith("`n")) { $content += "`n" }
    $content += "$line`n"
}
[IO.File]::WriteAllText($envPath, $content, (New-Object Text.UTF8Encoding $false))
Set-Clipboard -Value ' '
Write-Host "OK: $Name saved in .env (length $($value.Length)). Clipboard cleared."
