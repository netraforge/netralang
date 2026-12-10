param(
    [string]$SourceExe = (Join-Path $PSScriptRoot "..\..\dist\windows\NetraForge.exe"),
    [switch]$Uninstall,
    [switch]$NoDesktopShortcut
)

$ErrorActionPreference = "Stop"
$installDirectory = Join-Path $env:LOCALAPPDATA "Programs\NetraForge"
$startMenuDirectory = Join-Path ([Environment]::GetFolderPath("Programs")) "NetraForge"
$desktopDirectory = [Environment]::GetFolderPath("Desktop")
$appExecutable = Join-Path $installDirectory "NetraForge.exe"
$startMenuShortcut = Join-Path $startMenuDirectory "NetraForge.lnk"
$desktopShortcut = Join-Path $desktopDirectory "NetraForge.lnk"

if ($Uninstall) {
    foreach ($shortcut in @($startMenuShortcut, $desktopShortcut)) {
        if (Test-Path -LiteralPath $shortcut) {
            Remove-Item -LiteralPath $shortcut -Force
        }
    }
    if (Test-Path -LiteralPath $startMenuDirectory) {
        Remove-Item -LiteralPath $startMenuDirectory -Recurse -Force
    }
    if (Test-Path -LiteralPath $installDirectory) {
        Remove-Item -LiteralPath $installDirectory -Recurse -Force
    }
    Write-Output "NetraForge was uninstalled for the current Windows user."
    exit 0
}

$sourcePath = (Resolve-Path -LiteralPath $SourceExe -ErrorAction Stop).Path
if ([IO.Path]::GetExtension($sourcePath) -ne ".exe") {
    throw "The app source must be a Windows .exe file: $sourcePath"
}

New-Item -ItemType Directory -Force -Path $installDirectory, $startMenuDirectory | Out-Null
Copy-Item -LiteralPath $sourcePath -Destination $appExecutable -Force

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($startMenuShortcut)
$shortcut.TargetPath = $appExecutable
$shortcut.WorkingDirectory = $installDirectory
$shortcut.IconLocation = "$appExecutable,0"
$shortcut.Save()

if (-not $NoDesktopShortcut) {
    $shortcut = $shell.CreateShortcut($desktopShortcut)
    $shortcut.TargetPath = $appExecutable
    $shortcut.WorkingDirectory = $installDirectory
    $shortcut.IconLocation = "$appExecutable,0"
    $shortcut.Save()
}

Write-Output "Installed NetraForge to $installDirectory"
Write-Output "Start Menu shortcut created: $startMenuShortcut"
if (-not $NoDesktopShortcut) {
    Write-Output "Desktop shortcut created: $desktopShortcut"
}
