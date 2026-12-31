[CmdletBinding()]
param([switch]$Repair, [switch]$Uninstall)
$ErrorActionPreference = 'Stop'
if ($Repair -and $Uninstall) { throw 'Select repair OR uninstall.' }
if (-not [Environment]::Is64BitOperatingSystem) { throw 'Windows x64 required.' }
$Base = 'https://github.com/Chance-is-me/codex-gemini-bridge/releases/download/v2.0.0'
$Name = 'codex-gemini-bridge-windows-x64.zip'
$Work = Join-Path ([IO.Path]::GetTempPath()) ('codex-bridge-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $Work | Out-Null
$Zip = Join-Path $Work $Name
Invoke-WebRequest -UseBasicParsing -Uri "$Base/$Name" -OutFile $Zip
$List = Join-Path $Work 'SHA256SUMS.txt'
Invoke-WebRequest -UseBasicParsing -Uri "$Base/SHA256SUMS.txt" -OutFile $List
$Match = @(Get-Content -LiteralPath $List | Where-Object { $_ -match ('^[a-fA-F0-9]{64}\s+' + [Regex]::Escape($Name) + '$') })
if ($Match.Count -ne 1 -or (Get-FileHash -LiteralPath $Zip -Algorithm SHA256).Hash -ne $Match[0].Substring(0,64)) { throw 'Checksum mismatch.' }
Expand-Archive -LiteralPath $Zip -DestinationPath $Work
$App = Join-Path $Work 'Codex Gemini Bridge\Setup.exe'
$Params = @{ FilePath=$App; Wait=$true; PassThru=$true }
if ($Uninstall) { $Params.ArgumentList = '--uninstall' }
if ($Repair) { $Params.ArgumentList = '--repair' }
$Result = Start-Process @Params
if ($Result.ExitCode -ne 0) { throw "Setup returned $($Result.ExitCode)." }
