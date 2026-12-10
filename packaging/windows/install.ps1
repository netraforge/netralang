param(
    [string]$SourceExe = (Join-Path $PSScriptRoot "..\..\dist\windows-language-lens\NetraForge.exe"),
    [switch]$Uninstall,
    [switch]$NoDesktopShortcut
)

$ErrorActionPreference = "Stop"
$installDirectory = Join-Path $env:LOCALAPPDATA "Programs\NetraForge"
$startMenuDirectory = Join-Path ([Environment]::GetFolderPath("Programs")) "NetraForge"
$desktopDirectory = [Environment]::GetFolderPath("Desktop")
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

$hash = (Get-FileHash -LiteralPath $sourcePath -Algorithm SHA256).Hash.ToLowerInvariant()
$appExecutable = Join-Path $installDirectory "NetraForge-$($hash.Substring(0, 12)).exe"
New-Item -ItemType Directory -Force -Path $installDirectory, $startMenuDirectory | Out-Null
if (Test-Path -LiteralPath $appExecutable) {
    $existingHash = (Get-FileHash -LiteralPath $appExecutable -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($existingHash -ne $hash) {
        throw "The versioned install path contains an unexpected executable: $appExecutable"
    }
} else {
    Copy-Item -LiteralPath $sourcePath -Destination $appExecutable
}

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
