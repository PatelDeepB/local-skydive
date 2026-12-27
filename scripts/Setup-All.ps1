<#
.SYNOPSIS
    One-command Windows setup for local-skydive (Opensky + Ollama + Qwen3-VL).
.DESCRIPTION
    Orchestrates all setup phases in order:
      1. System audit (Check-System.ps1)
      2. Ollama startup and vision model pull (Setup-OllamaModel.ps1)
      3. Vision accuracy and latency benchmark (Test-VisionModel.ps1)
      4. SHA-256 verified Opensky install (Install-Opensky.ps1) unless already installed
      5. Launch Opensky (Launch-Opensky.ps1)
.PARAMETER Model
    Ollama vision model tag to pull and test. Defaults to qwen3-vl:2b-instruct.
.PARAMETER Port
    Local Ollama port. Defaults to 11434 (or $env:OPENSKY_OLLAMA_PORT if set).
.PARAMETER ForceReinstall
    Re-downloads and reinstalls Opensky even if Opensky.exe already exists.
.PARAMETER SkipBenchmark
    Skips the synthetic vision benchmark step.
.PARAMETER SkipLaunch
    Completes installation without starting Opensky at the end.
.EXAMPLE
    .\scripts\Setup-All.ps1
.EXAMPLE
    .\scripts\Setup-All.ps1 -Model 'qwen3-vl:4b-instruct' -SkipLaunch
#>
[CmdletBinding()]
param(
    [string]$Model = 'qwen3-vl:2b-instruct',
    [int]$Port = $(if ($env:OPENSKY_OLLAMA_PORT) { [int]$env:OPENSKY_OLLAMA_PORT } else { 11434 }),
    [switch]$ForceReinstall,
    [switch]$SkipBenchmark,
    [switch]$SkipLaunch
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Test-OpenskyInstalled {
    $defaultPath = Join-Path -Path $env:LOCALAPPDATA -ChildPath 'Programs\opensky\Opensky.exe'
    $programFilesPath = Join-Path -Path $env:ProgramFiles -ChildPath 'Opensky\Opensky.exe'
    return ((Test-Path -Path $defaultPath) -or (Test-Path -Path $programFilesPath))
}

Write-Host '=== Starting local-skydive Automated Setup ===' -ForegroundColor Cyan

& (Join-Path -Path $PSScriptRoot -ChildPath 'Check-System.ps1')
& (Join-Path -Path $PSScriptRoot -ChildPath 'Setup-OllamaModel.ps1') -Model $Model -Port $Port

if (-not $SkipBenchmark) {
    & (Join-Path -Path $PSScriptRoot -ChildPath 'Test-VisionModel.ps1') -Model $Model -Port $Port
}

if ($ForceReinstall -or (-not (Test-OpenskyInstalled))) {
    & (Join-Path -Path $PSScriptRoot -ChildPath 'Install-Opensky.ps1') -Silent
}
else {
    Write-Host 'Opensky is already installed (pass -ForceReinstall to overwrite).' -ForegroundColor Green
}

if (-not $SkipLaunch) {
    & (Join-Path -Path $PSScriptRoot -ChildPath 'Launch-Opensky.ps1') -Port $Port
}
else {
    Write-Host 'Setup complete. Run .\scripts\Launch-Opensky.ps1 whenever you are ready.' -ForegroundColor Green
}
