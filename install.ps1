#Requires -Version 5.1
<#
VidDown installer for Windows (PowerShell).
Creates an isolated venv under %LOCALAPPDATA%, installs VidDown (editable)
from this checkout, drops a viddown.cmd shim on your user PATH.

  .\install.ps1                 install / reinstall
  .\install.ps1 -Uninstall      remove the shim (keeps the venv)
  .\install.ps1 -Uninstall -Purge  also delete the venv
#>
param([switch]$Uninstall, [switch]$Purge)

$ErrorActionPreference = "Stop"
$App = "viddown"
$Root = $PSScriptRoot
$Venv = Join-Path $env:LOCALAPPDATA "$App-venv"
$BinDir = Join-Path $env:LOCALAPPDATA "Programs\$App\bin"
$Shim = Join-Path $BinDir "$App.cmd"

if ($Uninstall) {
    if (Test-Path $Shim) { Remove-Item $Shim -Force }
    Write-Host "Removed $Shim"
    if ($Purge -and (Test-Path $Venv)) { Remove-Item $Venv -Recurse -Force; Write-Host "Removed venv $Venv" }
    return
}

$PyLauncher = Get-Command py -ErrorAction SilentlyContinue
function Invoke-Python {
    param([string[]]$PythonArgs)
    if ($PyLauncher) { & py -3 @PythonArgs } else { & python @PythonArgs }
    if ($LASTEXITCODE -ne 0) { throw "Python failed: $($PythonArgs -join ' ')" }
}

Invoke-Python @("-c", "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)")
if ($LASTEXITCODE -ne 0) { throw "Python >= 3.10 is required." }

$VenvPython = Join-Path $Venv "Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "Creating venv at $Venv ..."
    Invoke-Python @("-m", "venv", $Venv)
}

Write-Host "Installing $App (editable) from $Root ..."
& $VenvPython -m pip install --quiet -e $Root
if ($LASTEXITCODE -ne 0) { throw "pip install failed." }

New-Item -ItemType Directory -Force -Path $BinDir | Out-Null
$Exe = Join-Path $Venv "Scripts\$App.exe"
Set-Content -Path $Shim -Encoding ASCII -Value "@echo off`r`n`"$Exe`" %*"

$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if (($userPath -split ";") -notcontains $BinDir) {
    $newPath = if ($userPath) { "$userPath;$BinDir" } else { $BinDir }
    [Environment]::SetEnvironmentVariable("Path", $newPath, "User")
    Write-Host "Added $BinDir to your user PATH (reopen the terminal to pick it up everywhere)."
}
$env:Path = "$BinDir;$env:Path"

& $Shim --version
Write-Host "Installed: $Shim (venv: $Venv)"
Write-Host "Try: $App --help   |   uninstall with: .\install.ps1 -Uninstall"
