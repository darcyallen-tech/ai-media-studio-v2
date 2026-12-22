# Build the one-folder Windows package (not onefile).
# From repo root: powershell -File packaging/build_windows.ps1

$ErrorActionPreference = "Stop"
$Repo = Split-Path -Parent $PSScriptRoot
Set-Location $Repo

$env:Path = "C:\Program Files\nodejs;" + [System.Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path", "User")

if (-not (Test-Path "frontend\dist\index.html")) {
    Write-Host "Building frontend/dist..."
    Push-Location frontend
    npm run build
    Pop-Location
}

python -m pip install -q -r backend\requirements.txt
python -m pip install -q -r packaging\requirements-build.txt

python -m PyInstaller --noconfirm --clean packaging\ams_v2.spec
Copy-Item -Force packaging\AMS_V2.bat dist\AIMediaStudioV2\AMS_V2.bat

# Ship the Resolve panel next to the app. Tests and Resolve's native bridge stay out of the zip.
$PanelSrc = Join-Path $Repo "resolve_panel"
$PanelDest = Join-Path $Repo "dist\AIMediaStudioV2\resolve_panel"
if (Test-Path -LiteralPath $PanelDest) {
    Remove-Item -LiteralPath $PanelDest -Recurse -Force
}
New-Item -ItemType Directory -Force -Path $PanelDest | Out-Null
$panelFiles = @(
    "manifest.xml",
    "package.json",
    "main.js",
    "preload.js",
    "renderer.js",
    "index.html",
    "panel.css",
    "install.ps1",
    "uninstall.ps1"
)
foreach ($name in $panelFiles) {
    Copy-Item -LiteralPath (Join-Path $PanelSrc $name) -Destination (Join-Path $PanelDest $name) -Force
}
$libDest = Join-Path $PanelDest "lib"
New-Item -ItemType Directory -Force -Path $libDest | Out-Null
Get-ChildItem -LiteralPath (Join-Path $PanelSrc "lib") -Filter "*.js" | ForEach-Object {
    Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $libDest $_.Name) -Force
}

Write-Host "Package: $Repo\dist\AIMediaStudioV2\AIMediaStudioV2.exe"
Write-Host "Launcher: $Repo\dist\AIMediaStudioV2\AMS_V2.bat"
Write-Host "Resolve panel: $PanelDest"
