<#
.SYNOPSIS
    Ensures Ollama is running locally and pulls a lightweight vision-language model.
.DESCRIPTION
    Verifies Ollama is installed (offering winget guidance if missing), ensures the
    local server listens on 127.0.0.1, checks whether the requested vision model is
    already present, and pulls it if needed.
.PARAMETER Model
    Ollama model tag to pull. Defaults to qwen3-vl:2b-instruct (~1.9 GB).
.PARAMETER Port
    Local Ollama port. Defaults to 11434 (or $env:OPENSKY_OLLAMA_PORT if set).
.PARAMETER SkipPull
    Only check Ollama availability and model presence without downloading.
.EXAMPLE
    .\scripts\Setup-OllamaModel.ps1
.EXAMPLE
    .\scripts\Setup-OllamaModel.ps1 -Model 'qwen3-vl:4b-instruct'
#>
[CmdletBinding()]
param(
    [string]$Model = 'qwen3-vl:2b-instruct',
    [int]$Port = $(if ($env:OPENSKY_OLLAMA_PORT) { [int]$env:OPENSKY_OLLAMA_PORT } else { 11434 }),
    [switch]$SkipPull
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Test-OllamaApi {
    param([int]$TargetPort)

    try {
        $null = Invoke-RestMethod -Uri "http://127.0.0.1:$TargetPort/api/tags" -TimeoutSec 3
        return $true
    }
    catch {
        return $false
    }
}

function Start-LocalOllamaServer {
    param([int]$TargetPort)

    if (Test-OllamaApi -TargetPort $TargetPort) {
        Write-Host "Ollama is already running on 127.0.0.1:$TargetPort." -ForegroundColor Green
        return
    }

    Write-Host "Starting Ollama server on 127.0.0.1:$TargetPort..." -ForegroundColor Cyan
    $env:OLLAMA_HOST = "127.0.0.1:$TargetPort"
    $null = Start-Process -FilePath 'ollama' -ArgumentList 'serve' -WindowStyle Hidden

    $maxWaitSeconds = 20
    for ($i = 0; $i -lt $maxWaitSeconds; $i++) {
        Start-Sleep -Seconds 1
        if (Test-OllamaApi -TargetPort $TargetPort) {
            Write-Host "Ollama server is ready on 127.0.0.1:$TargetPort." -ForegroundColor Green
            return
        }
    }

    throw "Ollama server did not become reachable on 127.0.0.1:$TargetPort within $maxWaitSeconds seconds."
}

function Test-ModelPulled {
    param(
        [string]$TargetModel,
        [int]$TargetPort
    )

    $tags = Invoke-RestMethod -Uri "http://127.0.0.1:$TargetPort/api/tags" -TimeoutSec 5
    if (-not $tags.models) {
        return $false
    }
    $matchingModel = $tags.models | Where-Object { $_.name -eq $TargetModel }
    return [bool]$matchingModel
}

function Install-OllamaModel {
    param([string]$TargetModel)

    Write-Host "Pulling Ollama vision model '$TargetModel' (this can take a few minutes)..." -ForegroundColor Cyan
    & ollama pull $TargetModel
    if ($LASTEXITCODE -ne 0) {
        throw "ollama pull failed for '$TargetModel' with exit code $LASTEXITCODE."
    }
    Write-Host "Model '$TargetModel' pulled successfully." -ForegroundColor Green
}

$ollamaCommand = Get-Command -Name 'ollama' -ErrorAction SilentlyContinue
if (-not $ollamaCommand) {
    throw 'Ollama is not installed or not on PATH. Install it with: winget install Ollama.Ollama'
}

Start-LocalOllamaServer -TargetPort $Port

if (Test-ModelPulled -TargetModel $Model -TargetPort $Port) {
    Write-Host "Vision model '$Model' is already installed in Ollama." -ForegroundColor Green
    exit 0
}

if ($SkipPull) {
    Write-Warning "Model '$Model' is not installed (SkipPull specified)."
    exit 0
}

Install-OllamaModel -TargetModel $Model
