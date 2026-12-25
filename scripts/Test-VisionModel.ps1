<#
.SYNOPSIS
    Benchmarks a local Ollama vision model using a synthetic desktop UI test image.
.DESCRIPTION
    Generates a clean temporary PNG containing labeled UI buttons (Save, Cancel, Settings),
    sends it to Ollama's OpenAI-compatible /v1/chat/completions endpoint and /api/chat
    for exact timing breakdown, verifies button identification, and removes the temp file.
.PARAMETER Model
    Ollama vision model tag to test. Defaults to qwen3-vl:2b-instruct.
.PARAMETER Port
    Local Ollama port. Defaults to 11434 (or $env:OPENSKY_OLLAMA_PORT if set).
.PARAMETER AsJson
    Outputs benchmark metrics as JSON for logging or docs.
.EXAMPLE
    .\scripts\Test-VisionModel.ps1
.EXAMPLE
    .\scripts\Test-VisionModel.ps1 -Model 'qwen3-vl:4b-instruct' -AsJson
#>
[CmdletBinding()]
param(
    [string]$Model = 'qwen3-vl:2b-instruct',
    [int]$Port = $(if ($env:OPENSKY_OLLAMA_PORT) { [int]$env:OPENSKY_OLLAMA_PORT } else { 11434 }),
    [switch]$AsJson
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function New-UiTestImage {
    param([string]$OutputPath)

    Add-Type -AssemblyName System.Drawing
    $bitmap = New-Object System.Drawing.Bitmap(640, 360)
    $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
    try {
        $graphics.Clear([System.Drawing.Color]::FromArgb(245, 247, 250))
        $titleFont = New-Object System.Drawing.Font('Segoe UI', 16, [System.Drawing.FontStyle]::Bold)
        $buttonFont = New-Object System.Drawing.Font('Segoe UI', 14, [System.Drawing.FontStyle]::Bold)
        $darkBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(30, 35, 45))
        $whiteBrush = [System.Drawing.Brushes]::White
        $blueBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(37, 99, 235))
        $redBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(220, 38, 38))
        $greenBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(22, 163, 74))

        $graphics.DrawString('Local Skydive UI Test Window', $titleFont, $darkBrush, 32, 28)
        $graphics.FillRectangle($blueBrush, 40, 140, 160, 70)
        $graphics.DrawString('Save', $buttonFont, $whiteBrush, 92, 162)
        $graphics.FillRectangle($redBrush, 240, 140, 160, 70)
        $graphics.DrawString('Cancel', $buttonFont, $whiteBrush, 282, 162)
        $graphics.FillRectangle($greenBrush, 440, 140, 160, 70)
        $graphics.DrawString('Settings', $buttonFont, $whiteBrush, 476, 162)

        $bitmap.Save($OutputPath, [System.Drawing.Imaging.ImageFormat]::Png)
    }
    finally {
        $graphics.Dispose()
        $bitmap.Dispose()
    }
}

function Invoke-OllamaVisionTiming {
    param(
        [string]$TargetModel,
        [int]$TargetPort,
        [string]$ImageBase64
    )

    $body = @{
        model   = $TargetModel
        stream  = $false
        options = @{
            num_ctx     = 4096
            temperature = 0
        }
        messages = @(
            @{
                role    = 'user'
                content = 'List the exact button labels and their background colors from left to right. Keep it to one short line.'
                images  = @($ImageBase64)
            }
        )
    } | ConvertTo-Json -Depth 6

    $stopwatch = [System.Diagnostics.Stopwatch]::StartNew()
    $response = Invoke-RestMethod `
        -Method Post `
        -Uri "http://127.0.0.1:$TargetPort/api/chat" `
        -ContentType 'application/json' `
        -Body $body `
        -TimeoutSec 180
    $stopwatch.Stop()

    $evalSec = if ($response.eval_duration) { $response.eval_duration / 1e9 } else { 0 }
    $tokensPerSec = if ($evalSec -gt 0 -and $response.eval_count) {
        [math]::Round($response.eval_count / $evalSec, 2)
    }
    else {
        0
    }
    $loadSec = if ($response.load_duration) { [math]::Round($response.load_duration / 1e9, 2) } else { 0 }
    $promptSec = if ($response.prompt_eval_duration) { [math]::Round($response.prompt_eval_duration / 1e9, 2) } else { 0 }

    return [pscustomobject]@{
        Model            = $TargetModel
        TotalSeconds     = [math]::Round($stopwatch.Elapsed.TotalSeconds, 2)
        LoadSeconds      = $loadSec
        PromptEvalSec    = $promptSec
        EvalTokens       = $response.eval_count
        TokensPerSecond  = $tokensPerSec
        Answer           = ($response.message.content | Out-String).Trim()
    }
}

$tempImage = Join-Path -Path $env:TEMP -ChildPath "local-skydive-test-$([guid]::NewGuid().ToString('N')).png"
try {
    New-UiTestImage -OutputPath $tempImage
    $imageBytes = [System.IO.File]::ReadAllBytes($tempImage)
    $imageBase64 = [Convert]::ToBase64String($imageBytes)

    $result = Invoke-OllamaVisionTiming -TargetModel $Model -TargetPort $Port -ImageBase64 $imageBase64
    $detectedAllButtons = (
        ($result.Answer -match 'Save') -and
        ($result.Answer -match 'Cancel') -and
        ($result.Answer -match 'Settings')
    )
    $detectedColors = (
        ($result.Answer -match 'blue') -and
        ($result.Answer -match 'red') -and
        ($result.Answer -match 'green')
    )
    $summary = [pscustomobject]@{
        Model              = $result.Model
        TotalSeconds       = $result.TotalSeconds
        LoadSeconds        = $result.LoadSeconds
        PromptEvalSec      = $result.PromptEvalSec
        EvalTokens         = $result.EvalTokens
        TokensPerSecond    = $result.TokensPerSecond
        DetectedAllButtons = $detectedAllButtons
        DetectedAllColors  = $detectedColors
        Answer             = $result.Answer
    }

    if ($AsJson) {
        $summary | ConvertTo-Json -Depth 4
    }
    else {
        Write-Host ''
        Write-Host '=== Ollama Vision Benchmark ===' -ForegroundColor Cyan
        Write-Host "Model            : $($summary.Model)"
        Write-Host "Total Time       : $($summary.TotalSeconds) s (Load: $($summary.LoadSeconds) s, Prompt/Vision: $($summary.PromptEvalSec) s)"
        Write-Host "Generation Speed : $($summary.TokensPerSecond) tok/s ($($summary.EvalTokens) tokens)"
        Write-Host "Buttons Found    : $($summary.DetectedAllButtons) (Save, Cancel, Settings)"
        Write-Host "Colors Found     : $($summary.DetectedAllColors) (blue, red, green)"
        Write-Host "Model Answer     : $($summary.Answer)"
        Write-Host ''
    }
}
finally {
    if (Test-Path -Path $tempImage) {
        Remove-Item -Path $tempImage -Force -ErrorAction SilentlyContinue
    }
}
