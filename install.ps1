<#
.SYNOPSIS
    Build "La Fuga de Carles" into a standalone .exe and add a desktop shortcut.

.DESCRIPTION
    Portable installer — works on any Windows machine with Python 3.10+:
      1. Finds a usable Python interpreter (or use -Python to point at one).
      2. Ensures PyInstaller is installed.
      3. Builds a one-file, windowed .exe from game_gui.py (icon.ico if present).
      4. "Installs" it to %LOCALAPPDATA%\Programs\La Fuga de Carles.
      5. Creates a Desktop shortcut.
      6. Cleans up build artifacts.

.EXAMPLE
    .\install.ps1
.EXAMPLE
    .\install.ps1 -Python "C:\Users\me\anaconda3\python.exe"
.EXAMPLE
    .\install.ps1 -NoShortcut
#>
[CmdletBinding()]
param(
    [string]$Python,                  # explicit python.exe to use
    [string]$AppName = "La Fuga de Carles",
    [switch]$NoShortcut               # skip creating the desktop shortcut
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Definition
Set-Location $root

function Info($m)  { Write-Host "==> $m" -ForegroundColor Cyan }
function Ok($m)    { Write-Host "    $m" -ForegroundColor Green }
function Warn($m)  { Write-Host "    $m" -ForegroundColor Yellow }
function Die($m)   { Write-Host "ERROR: $m" -ForegroundColor Red; exit 1 }

# --- 1. Resolve a real Python interpreter -------------------------------- #
function Resolve-Python([string]$explicit) {
    $tries = @()
    if ($explicit) { $tries += ,@($explicit) }
    $tries += ,@('python'); $tries += ,@('py','-3'); $tries += ,@('python3')
    foreach ($t in $tries) {
        $prog = $t[0]
        if ($t.Length -gt 1) { $rest = @($t[1..($t.Length - 1)]) } else { $rest = @() }
        if (-not (Get-Command $prog -ErrorAction SilentlyContinue)) { continue }
        try { $exe = (& $prog @rest -c "import sys; print(sys.executable)" 2>$null) } catch { continue }
        if ($LASTEXITCODE -eq 0 -and $exe -and (Test-Path $exe.Trim())) { return $exe.Trim() }
    }
    return $null
}

Info "Looking for Python..."
$py = Resolve-Python $Python
if (-not $py) {
    Die "No usable Python found. Install Python 3.10+ from https://python.org (tick 'Add to PATH'), or pass -Python C:\path\to\python.exe"
}
$ver = (& $py -c "import sys; print('%d.%d' % sys.version_info[:2])").Trim()
Ok "Using $py (Python $ver)"
$verNum = [version]$ver
if ($verNum -lt [version]"3.10") { Die "Python $ver is too old; 3.10+ is required (3.11+ recommended)." }
if ($verNum -lt [version]"3.11") { Warn "Python $ver works, but 3.11+ is recommended." }

# Anaconda keeps Tcl/Tk DLLs in <env>\Library\bin, which isn't on PATH unless
# the env is activated. Add it so PyInstaller can bundle Tkinter's DLLs.
$libBin = Join-Path (Split-Path $py) "Library\bin"
if (Test-Path $libBin) { $env:PATH = "$libBin;$env:PATH"; Ok "Added Anaconda Library\bin to PATH for this build" }

# --- 2. Sanity-check Tkinter, ensure PyInstaller ------------------------- #
& $py -c "import tkinter" 2>$null
if ($LASTEXITCODE -ne 0) { Die "This Python cannot import tkinter. On standard CPython, re-run the installer and enable 'tcl/tk and IDLE'. On conda: 'conda install tk'." }

& $py -m PyInstaller --version *> $null
if ($LASTEXITCODE -ne 0) {
    Info "Installing PyInstaller..."
    & $py -m pip install --quiet pyinstaller
    if ($LASTEXITCODE -ne 0) { Die "Failed to install PyInstaller." }
}
Ok "PyInstaller $((& $py -m PyInstaller --version).Trim()) ready"

# --- 3. Build ------------------------------------------------------------ #
Info "Building $AppName.exe (this can take a minute)..."
$pyiArgs = @('-m', 'PyInstaller', '--onefile', '--windowed', '--noconfirm', '--name', $AppName)
if (Test-Path (Join-Path $root 'icon.ico')) { $pyiArgs += @('--icon', 'icon.ico') }
$pyiArgs += 'game_gui.py'
& $py @pyiArgs
$builtExe = Join-Path $root "dist\$AppName.exe"
if ($LASTEXITCODE -ne 0 -or -not (Test-Path $builtExe)) { Die "Build failed." }
Ok "Built $builtExe"

# --- 4. Install to a stable location ------------------------------------ #
$installDir = Join-Path $env:LOCALAPPDATA "Programs\$AppName"
New-Item -ItemType Directory -Force -Path $installDir | Out-Null
Get-Process -Name $AppName -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 300
Copy-Item $builtExe -Destination $installDir -Force
if (Test-Path (Join-Path $root 'icon.ico')) { Copy-Item (Join-Path $root 'icon.ico') -Destination $installDir -Force }
$installedExe = Join-Path $installDir "$AppName.exe"
Ok "Installed to $installedExe"

# --- 5. Desktop shortcut ------------------------------------------------- #
if (-not $NoShortcut) {
    $desktop = [Environment]::GetFolderPath('Desktop')
    $lnk = Join-Path $desktop "$AppName.lnk"
    $ws = New-Object -ComObject WScript.Shell
    $sc = $ws.CreateShortcut($lnk)
    $sc.TargetPath = $installedExe
    $sc.WorkingDirectory = $installDir
    $icon = Join-Path $installDir 'icon.ico'
    if (Test-Path $icon) { $sc.IconLocation = $icon }
    $sc.Description = $AppName
    $sc.Save()
    Ok "Desktop shortcut: $lnk"
}

# --- 6. Clean up build artifacts ---------------------------------------- #
Remove-Item -Recurse -Force (Join-Path $root 'build'), (Join-Path $root 'dist') -ErrorAction SilentlyContinue
Remove-Item -Force (Join-Path $root "$AppName.spec") -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force (Join-Path $root '__pycache__') -ErrorAction SilentlyContinue

Info "Done! Launch '$AppName' from your Desktop."
