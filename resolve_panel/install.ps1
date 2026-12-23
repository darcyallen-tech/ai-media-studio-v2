# Install the AI Media Studio panel into DaVinci Resolve Studio.
# Quit Resolve first. Then, in this folder:
#   powershell -ExecutionPolicy Bypass -File .\install.ps1
# If Windows says access is denied, close PowerShell, reopen it as Administrator,
# cd back to this folder, and run the same command.
# Remove the panel later with uninstall.ps1.

$ErrorActionPreference = "Stop"
$PluginId = "com.aims.studio.panel"

$Source = $PSScriptRoot
$DestRoot = Join-Path $env:PROGRAMDATA "Blackmagic Design\DaVinci Resolve\Support\Workflow Integration Plugins"
$Dest = Join-Path $DestRoot $PluginId

function Find-ResolveNode {
    $roots = @(
        (Join-Path $env:PROGRAMDATA "Blackmagic Design\DaVinci Resolve\Support\Developer\Workflow Integrations"),
        "C:\Program Files\Blackmagic Design\DaVinci Resolve\Support\Developer\Workflow Integrations",
        "C:\Program Files\Blackmagic Design\DaVinci Resolve\Developer\Workflow Integrations",
        "C:\Program Files\Blackmagic Design\DaVinci Resolve Studio\Support\Developer\Workflow Integrations"
    )
    $hits = @()
    foreach ($root in $roots) {
        if (Test-Path -LiteralPath $root) {
            $hits += @(Get-ChildItem -LiteralPath $root -Filter "WorkflowIntegration.node" -Recurse -File -ErrorAction SilentlyContinue)
        }
    }
    $preferred = $hits | Where-Object { $_.FullName -match "SamplePlugin" } | Select-Object -First 1
    if ($preferred) { return $preferred.FullName }
    $any = $hits | Select-Object -First 1
    if ($any) { return $any.FullName }
    return $null
}

Write-Host "Quit DaVinci Resolve before installing. A running Resolve can lock the plugin files."
Write-Host ""

$node = Find-ResolveNode
if (-not $node) {
    Write-Host "Couldn't find WorkflowIntegration.node in Resolve's developer samples."
    Write-Host "In Resolve: Help > Documentation > Developer, then open Workflow Integrations,"
    Write-Host "then Examples, then SamplePlugin. Copy WorkflowIntegration.node into the installed panel folder after this script finishes:"
    Write-Host "  $Dest"
    Write-Host ""
}

try {
    New-Item -ItemType Directory -Force -Path $Dest | Out-Null
    $files = @(
        "manifest.xml",
        "package.json",
        "main.js",
        "preload.js",
        "renderer.js",
        "index.html",
        "panel.css"
    )
    foreach ($name in $files) {
        Copy-Item -LiteralPath (Join-Path $Source $name) -Destination (Join-Path $Dest $name) -Force
    }
    $libDest = Join-Path $Dest "lib"
    New-Item -ItemType Directory -Force -Path $libDest | Out-Null
    Get-ChildItem -LiteralPath (Join-Path $Source "lib") -Filter "*.js" | ForEach-Object {
        Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $libDest $_.Name) -Force
    }
    if ($node) {
        Copy-Item -LiteralPath $node -Destination (Join-Path $Dest "WorkflowIntegration.node") -Force
        Write-Host "Copied the Resolve link from:"
        Write-Host "  $node"
    }
    $appRoot = Split-Path -Parent $Source
    $location = $null
    $packaged = Join-Path $appRoot "AIMediaStudioV2.exe"
    $repoScript = Join-Path $appRoot "run_server.py"
    if (Test-Path -LiteralPath $packaged) {
        $location = @{
            kind = "packaged"
            exe = $packaged
            cwd = $appRoot
        }
    } elseif (Test-Path -LiteralPath $repoScript) {
        $python = $null
        $venvPy = Join-Path $appRoot ".venv\Scripts\python.exe"
        $venvPyW = Join-Path $appRoot ".venv\Scripts\pythonw.exe"
        if (Test-Path -LiteralPath $venvPyW) { $python = $venvPyW }
        elseif (Test-Path -LiteralPath $venvPy) { $python = $venvPy }
        if (-not $python) {
            $pyLauncher = Get-Command py -ErrorAction SilentlyContinue
            if ($pyLauncher) {
                try {
                    $python = (& py -3 -c "import sys; print(sys.executable)").Trim()
                } catch {
                    $python = $null
                }
            }
        }
        if (-not $python) {
            $cmd = Get-Command python -ErrorAction SilentlyContinue
            if ($cmd) { $python = $cmd.Source }
        }
        if (-not $python) {
            $cmd3 = Get-Command python3 -ErrorAction SilentlyContinue
            if ($cmd3) { $python = $cmd3.Source }
        }
        if ($python -and ($python -like "*python.exe")) {
            $pythonw = $python -replace "python\.exe$", "pythonw.exe"
            if (Test-Path -LiteralPath $pythonw) { $python = $pythonw }
        }
        if ($python) {
            $location = @{
                kind = "repo"
                python = $python
                script = $repoScript
                cwd = $appRoot
            }
        }
    }
    if ($location) {
        $json = $location | ConvertTo-Json -Compress
        Set-Content -LiteralPath (Join-Path $Dest "aims-location.json") -Value $json -Encoding UTF8
        Write-Host "Recorded the AI Media Studio location for auto-start."
    } else {
        Write-Host "Couldn't record where AI Media Studio lives. The panel can still start it if AIMS_APP_PATH is set."
    }
} catch {
    Write-Host "Couldn't write the plugin folder."
    Write-Host $_.Exception.Message
    Write-Host "Close Resolve. If this still fails, open PowerShell as Administrator and run this script again."
    exit 1
}

Write-Host ""
Write-Host "Installed to:"
Write-Host "  $Dest"
Write-Host ""
Write-Host "Next:"
Write-Host "  1. Start DaVinci Resolve Studio (quit it fully first if it was open)."
Write-Host "  2. Open a project and a timeline."
Write-Host "  3. Choose Workspace > Workflow Integrations > AI Media Studio."
if (-not $node) {
    Write-Host ""
    Write-Host "The panel will open, but Resolve stays disconnected until WorkflowIntegration.node is in that folder."
    exit 2
}
