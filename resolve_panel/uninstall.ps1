# Remove the AI Media Studio panel from DaVinci Resolve Studio.
# Quit Resolve first. Then, in this folder:
#   powershell -ExecutionPolicy Bypass -File .\uninstall.ps1
# Start Resolve again. The Workspace > Workflow Integrations entry goes away
# only after a full restart.

$ErrorActionPreference = "Stop"
$PluginId = "com.aims.studio.panel"
$Dest = Join-Path $env:PROGRAMDATA "Blackmagic Design\DaVinci Resolve\Support\Workflow Integration Plugins\$PluginId"
$Manifest = Join-Path $Dest "manifest.xml"

if (-not (Test-Path -LiteralPath $Dest)) {
    Write-Host "The panel is not installed. Nothing to remove."
    Write-Host "  $Dest"
    exit 0
}

if (-not (Test-Path -LiteralPath $Manifest)) {
    Write-Host "Refusing to delete this folder because it has no panel manifest:"
    Write-Host "  $Dest"
    exit 1
}

$content = Get-Content -LiteralPath $Manifest -Raw
if ($content -notmatch [regex]::Escape($PluginId)) {
    Write-Host "Refusing to delete this folder because it is not the AI Media Studio panel:"
    Write-Host "  $Dest"
    exit 1
}

try {
    Remove-Item -LiteralPath $Dest -Recurse -Force
} catch {
    Write-Host "Couldn't remove the panel. Quit Resolve completely, then run this script again."
    Write-Host $_.Exception.Message
    Write-Host "If Windows says access is denied, open PowerShell as Administrator."
    exit 1
}

Write-Host "Removed:"
Write-Host "  $Dest"
Write-Host "Start Resolve again. Workspace > Workflow Integrations should no longer list AI Media Studio."
