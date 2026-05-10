# GamerBot Windows installer (PowerShell).
# Creates a .venv, installs deps, and adds a desktop shortcut.

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

function Find-Python {
    foreach ($candidate in @("py -3", "python", "python3")) {
        try {
            $v = & cmd /c "$candidate --version" 2>$null
            if ($LASTEXITCODE -eq 0) { return $candidate }
        } catch {}
    }
    throw "Python 3 is required. Install from https://www.python.org/downloads/ and re-run."
}

$py = Find-Python
Write-Host "Using Python: $py"

if (-not (Test-Path ".venv")) {
    Write-Host "Creating virtual environment..."
    & cmd /c "$py -m venv .venv"
}

$venvPython = Join-Path $root ".venv\Scripts\python.exe"
& $venvPython -m pip install --upgrade pip
& $venvPython -m pip install -e .

# Desktop shortcut to launch the GUI.
try {
    $desktop = [Environment]::GetFolderPath("Desktop")
    $shortcut = Join-Path $desktop "GamerBot.lnk"
    $wsh = New-Object -ComObject WScript.Shell
    $sc = $wsh.CreateShortcut($shortcut)
    $sc.TargetPath = $venvPython
    $sc.Arguments = "-m gamerbot"
    $sc.WorkingDirectory = $root
    $sc.IconLocation = $venvPython
    $sc.Save()
    Write-Host "Created desktop shortcut: $shortcut"
} catch {
    Write-Warning "Could not create desktop shortcut: $_"
}

Write-Host ""
Write-Host "GamerBot is installed."
Write-Host "Launch:  $venvPython -m gamerbot"
Write-Host "Panic key while running: F12."
