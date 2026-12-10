# Generates a strong DB password, writes it into DATABASE_URL in .env, and copies it to the clipboard.
# The password is never printed. Paste it (Ctrl+V) in Supabase > Reset database password.
$ErrorActionPreference = 'Stop'
$chars = 'abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789'
$bytes = New-Object byte[] 24
[Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$pw = -join ($bytes | ForEach-Object { $chars[$_ % $chars.Length] })

$envPath = Join-Path $PSScriptRoot '..\.env'
$content = [IO.File]::ReadAllText($envPath)
$pattern = '(?m)^DATABASE_URL=postgresql://(postgres\.[a-z0-9]+):[^@\r\n]*@'
if ($content -notmatch $pattern) { throw 'DATABASE_URL line not found in .env' }
$content = [regex]::Replace($content, $pattern, { param($m) "DATABASE_URL=postgresql://$($m.Groups[1].Value):$pw@" })
[IO.File]::WriteAllText($envPath, $content, (New-Object Text.UTF8Encoding $false))
Set-Clipboard -Value $pw
Write-Host 'OK: new password saved in .env and copied to clipboard.'
