# Run from the repository root. Python owns the exclusive lock and verifies all hashes.
param(
  [Parameter(Mandatory=$true)][ValidateSet('run','resume')][string]$Action,
  [switch]$AllowReal,
  [ValidateSet('GLM-5.3','DeepSeek-V4-Pro','Qwen4-35B-A3B','Kimi-K3.1-Pro')][string]$Only
)
$ErrorActionPreference = 'Stop'
if (-not $AllowReal) { throw 'Explicit -AllowReal is required.' }
if ($Only -and $Action -ne 'resume') { throw '-Only is only valid for verified recovery.' }
$root = (Resolve-Path "$PSScriptRoot/../..").Path
if ((Get-Location).Path -ne $root) { throw 'Start this from the project root.' }
$python = (Resolve-Path './.venv/Scripts/python.exe').Path
$module = 'autonomous_research.acl2027_idea01_yes_scope_y4.controller'
$cache = Join-Path $root '.cache/y4'
[System.IO.Directory]::CreateDirectory($cache) | Out-Null
$env:TEMP = $cache
$env:TMP = $cache
$env:TMPDIR = $cache
$env:Y4_LOG_ID = "$Action-" + (Get-Date -Format 'yyyyMMdd-HHmmss-fff')
$log = Join-Path $cache $env:Y4_LOG_ID
$arguments = @('-B','-X','utf8','-u','-m',$module,$Action,'--allow-real')
if ($Only) { $arguments += @('--only',$Only) }
$process = Start-Process -FilePath $python -ArgumentList $arguments -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput "$log.stdout" -RedirectStandardError "$log.stderr"
Write-Output "Started Windows launcher PID $($process.Id), cwd $root, log $log"
$process.WaitForExit()
$process.Refresh()
if ($process.ExitCode -ne 0) { throw "Controller stopped with exit code $($process.ExitCode). Inspect the log." }
Get-Content -Encoding utf8 -LiteralPath "$log.stdout" -Tail 2
