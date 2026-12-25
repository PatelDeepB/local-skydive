<#
.SYNOPSIS
    Zero-dependency syntax, documentation, and contract tests for local-skydive scripts.
.DESCRIPTION
    Parses every PowerShell script with the native AST parser, checks strict-mode and
    error-handling conventions, guards against hardcoded user paths, and verifies
    Check-System.ps1 outputs valid JSON with required keys.
.EXAMPLE
    .\tests\Scripts.Tests.ps1
#>
[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Path $PSScriptRoot -Parent
$scriptsDir = Join-Path -Path $repoRoot -ChildPath 'scripts'
$passedCount = 0
$failedList = @()

function Assert-Condition {
    param(
        [string]$TestName,
        [bool]$Condition,
        [string]$FailureMessage
    )

    if ($Condition) {
        $script:passedCount++
        Write-Host "[PASS] $TestName" -ForegroundColor Green
    }
    else {
        $script:failedList += "${TestName}: $FailureMessage"
        Write-Host "[FAIL] $TestName -> $FailureMessage" -ForegroundColor Red
    }
}

function Test-ScriptFile {
    param([System.IO.FileInfo]$ScriptFile)

    $tokens = $null
    $parseErrors = $null
    [void][System.Management.Automation.Language.Parser]::ParseFile(
        $ScriptFile.FullName,
        [ref]$tokens,
        [ref]$parseErrors
    )
    Assert-Condition `
        -TestName "$($ScriptFile.Name): parses without syntax errors" `
        -Condition ($parseErrors.Count -eq 0) `
        -FailureMessage (($parseErrors | ForEach-Object { $_.Message }) -join '; ')

    $content = Get-Content -Path $ScriptFile.FullName -Raw
    Assert-Condition `
        -TestName "$($ScriptFile.Name): includes .SYNOPSIS docstring" `
        -Condition ($content -match '\.SYNOPSIS') `
        -FailureMessage 'Missing comment-based .SYNOPSIS block.'

    Assert-Condition `
        -TestName "$($ScriptFile.Name): enables Set-StrictMode and Stop preference" `
        -Condition (($content -match 'Set-StrictMode\s+-Version\s+Latest') -and ($content -match "\`$ErrorActionPreference\s*=\s*'Stop'")) `
        -FailureMessage 'Missing Set-StrictMode -Version Latest or ErrorActionPreference = Stop.'

    $hardcodedUserPattern = 'C:\\Users\\[A-Za-z0-9_.-]+\\'
    Assert-Condition `
        -TestName "$($ScriptFile.Name): has no hardcoded personal user paths" `
        -Condition (-not ($content -match $hardcodedUserPattern)) `
        -FailureMessage 'Found hardcoded C:\Users\<name>\ path; use $env:USERPROFILE or $env:LOCALAPPDATA.'
}

$scriptFiles = @(Get-ChildItem -Path $scriptsDir -Filter '*.ps1' | Sort-Object Name)
Assert-Condition `
    -TestName 'scripts directory contains at least one .ps1 file' `
    -Condition ($scriptFiles.Count -gt 0) `
    -FailureMessage 'No scripts found under scripts/.'

foreach ($scriptFile in $scriptFiles) {
    Test-ScriptFile -ScriptFile $scriptFile
}

$checkSystemPath = Join-Path -Path $scriptsDir -ChildPath 'Check-System.ps1'
if (Test-Path -Path $checkSystemPath) {
    $jsonOutput = & $checkSystemPath -AsJson
    $parsed = $jsonOutput | ConvertFrom-Json
    $hasRequiredKeys = (
        ($null -ne $parsed.OS) -and
        ($null -ne $parsed.CPU.Name) -and
        ($null -ne $parsed.Memory.TotalGB) -and
        ($null -ne $parsed.Ollama) -and
        ($null -ne $parsed.Recommendation.RecommendedModel)
    )
    Assert-Condition `
        -TestName 'Check-System.ps1: returns valid JSON with required keys' `
        -Condition $hasRequiredKeys `
        -FailureMessage 'Missing one or more required top-level keys.'
}

Write-Host ''
Write-Host "Summary: $passedCount passed, $($failedList.Count) failed" -ForegroundColor Cyan
if ($failedList.Count -gt 0) {
    exit 1
}
