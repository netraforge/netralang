param(
    [switch]$Install
)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if (-not $pythonCommand) {
        throw "Python is required on the build machine. Install Python and the 'build' extra first."
    }
    $python = $pythonCommand.Source
}

$icon = Join-Path $root "assets\netraforge.ico"
$extensions = Join-Path $root "extensions"
$gui = Join-Path $root "src\gui.py"
foreach ($required in @($icon, $extensions, $gui)) {
    if (-not (Test-Path -LiteralPath $required)) {
        throw "Required app build input is missing: $required"
    }
}

& $python -m PyInstaller --version
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller is missing. Run: python -m pip install -e '.[build,studio]'"
}

& $python -c "from PySide6.QtWebEngineWidgets import QWebEngineView"
if ($LASTEXITCODE -ne 0) {
    throw "Qt WebEngine is missing. Run: python -m pip install -e '.[build,studio]'"
}

$output = Join-Path $root "dist\windows-diagnostics"
$work = Join-Path $root "build\pyinstaller"
New-Item -ItemType Directory -Force -Path $output, $work | Out-Null
$extensionData = "$extensions;extensions"
$iconData = "$icon;assets"
& $python -m PyInstaller `
    --noconfirm `
    --clean `
    --windowed `
    --onefile `
    --name "NetraForge" `
    --icon $icon `
    --add-data $iconData `
    --add-data $extensionData `
    --collect-all PySide6 `
    --collect-all shiboken6 `
    --distpath $output `
    --workpath $work `
    --specpath $work `
    $gui
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed to build NetraForge."
}

$executable = Join-Path $output "NetraForge.exe"
if (-not (Test-Path -LiteralPath $executable)) {
    throw "The app build did not produce the expected executable: $executable"
}

Write-Output "Standalone app created: $executable"
if ($Install) {
    & (Join-Path $PSScriptRoot "install.ps1") -SourceExe $executable
    if (-not $?) {
        throw "NetraForge installation failed."
    }
}
