<#
.SYNOPSIS
    Ensures local Ollama is running and launches the installed Opensky desktop app.
.DESCRIPTION
    Checks loopback Ollama availability (starting 'ollama serve' if needed), locates
    Opensky.exe in standard Windows install directories, starts the app cleanly, verifies
    its process is running, and prints the offline setup reminder.
.PARAMETER Port
    Local Ollama port. Defaults to 11434 (or $env:OPENSKY_OLLAMA_PORT if set).
.EXAMPLE
    .\scripts\Launch-Opensky.ps1
#>
[CmdletBinding()]
param(
    [int]$Port = $(if ($env:OPENSKY_OLLAMA_PORT) { [int]$env:OPENSKY_OLLAMA_PORT } else { 11434 })
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Find-OpenskyExecutable {
    $candidates = @(
        (Join-Path -Path $env:LOCALAPPDATA -ChildPath 'Programs\opensky\Opensky.exe'),
        (Join-Path -Path $env:ProgramFiles -ChildPath 'Opensky\Opensky.exe')
    )
    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path -Path $candidate)) {
            return $candidate
        }
    }

    $shortcutPath = Join-Path -Path $env:APPDATA -ChildPath 'Microsoft\Windows\Start Menu\Programs\Opensky.lnk'
    if (Test-Path -Path $shortcutPath) {
        $shell = New-Object -ComObject WScript.Shell
        $targetPath = $shell.CreateShortcut($shortcutPath).TargetPath
        if ($targetPath -and (Test-Path -Path $targetPath)) {
            return $targetPath
        }
    }
    return $null
}

function Ensure-OllamaRunning {
    param([int]$TargetPort)

    $setupOllamaScript = Join-Path -Path $PSScriptRoot -ChildPath 'Setup-OllamaModel.ps1'
    if (Test-Path -Path $setupOllamaScript) {
        & $setupOllamaScript -Port $TargetPort -SkipPull
        return
    }
    Write-Warning 'Setup-OllamaModel.ps1 not found; skipping automatic Ollama startup check.'
}

function Write-FirstRunReminder {
    param([int]$TargetPort)

    Write-Host ''
    Write-Host '=== First-Run Offline Settings (Inside Opensky) ===' -ForegroundColor Cyan
    Write-Host '1. Choose "Connect your own server" (or Settings -> Your AI -> Switch)'
    Write-Host "2. Base URL   : http://localhost:$TargetPort/v1"
    Write-Host '3. Model      : qwen3-vl:2b-instruct (leave API key blank)'
    Write-Host '4. Safety     : Settings -> Ask before -> Every click and keystroke'
    Write-Host '5. Safe test  : "point to the Start button" (draws a label without clicking)'
    Write-Host ''
}

Ensure-OllamaRunning -TargetPort $Port

$openskyExe = Find-OpenskyExecutable
if (-not $openskyExe) {
    throw 'Opensky.exe not found. Run .\scripts\Install-Opensky.ps1 first.'
}

$existingProcess = Get-Process -Name 'Opensky' -ErrorAction SilentlyContinue | Select-Object -First 1
if ($existingProcess) {
    Write-Host "Opensky is already running (PID $($existingProcess.Id))." -ForegroundColor Green
    Write-FirstRunReminder -TargetPort $Port
    exit 0
}

if ($Port -ne 11434) {
    $env:OPENSKY_OLLAMA_PORT = "$Port"
}

Write-Host "Launching Opensky from $openskyExe..." -ForegroundColor Cyan
$startedProcess = Start-Process -FilePath $openskyExe -WorkingDirectory (Split-Path -Path $openskyExe -Parent) -PassThru
Start-Sleep -Seconds 3

$runningCheck = Get-Process -Name 'Opensky' -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $runningCheck) {
    throw "Opensky failed to stay running after launch (initial PID $($startedProcess.Id))."
}

Write-Host "Opensky is running (PID $($runningCheck.Id))." -ForegroundColor Green
Write-FirstRunReminder -TargetPort $Port
