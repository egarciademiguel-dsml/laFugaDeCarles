<#
.SYNOPSIS
    Remove the installed "La Fuga de Carles" program and its desktop shortcut.
#>
[CmdletBinding()]
param([string]$AppName = "La Fuga de Carles")

$ErrorActionPreference = "SilentlyContinue"

Get-Process -Name $AppName | Stop-Process -Force
Start-Sleep -Milliseconds 300

$installDir = Join-Path $env:LOCALAPPDATA "Programs\$AppName"
$lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) "$AppName.lnk"

if (Test-Path $installDir) { Remove-Item -Recurse -Force $installDir; Write-Host "Removed $installDir" -ForegroundColor Green }
if (Test-Path $lnk)        { Remove-Item -Force $lnk;                 Write-Host "Removed shortcut $lnk" -ForegroundColor Green }
Write-Host "Uninstalled $AppName." -ForegroundColor Cyan
