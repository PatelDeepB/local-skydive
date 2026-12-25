<#
.SYNOPSIS
    Audits Windows hardware, dev tools, and Ollama models for local Skydive readiness.
.DESCRIPTION
    Collects read-only system facts (OS, CPU, GPU, RAM, disk free space, Ollama models,
    and helper tools) and recommends a local Qwen3-VL model tier without modifying the system.
.PARAMETER AsJson
    Outputs the audit report as JSON instead of formatted console text.
.EXAMPLE
    .\scripts\Check-System.ps1
.EXAMPLE
    .\scripts\Check-System.ps1 -AsJson
#>
[CmdletBinding()]
param(
    [switch]$AsJson
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Get-CpuInfo {
    $cpuKey = 'HKLM:\HARDWARE\DESCRIPTION\System\CentralProcessor\0'
    $cpuRecord = Get-ItemProperty -Path $cpuKey -ErrorAction SilentlyContinue
    $cpuName = if ($cpuRecord -and $cpuRecord.ProcessorNameString) {
        $cpuRecord.ProcessorNameString.Trim()
    }
    else {
        'Unknown CPU'
    }
    return [pscustomobject]@{
        Name           = $cpuName
        LogicalThreads = [Environment]::ProcessorCount
    }
}

function Get-MemoryInfo {
    Add-Type -AssemblyName Microsoft.VisualBasic
    $computerInfo = New-Object Microsoft.VisualBasic.Devices.ComputerInfo
    $totalGb = [math]::Round($computerInfo.TotalPhysicalMemory / 1GB, 2)
    $freeGb = [math]::Round($computerInfo.AvailablePhysicalMemory / 1GB, 2)
    return [pscustomobject]@{
        TotalGB     = $totalGb
        AvailableGB = $freeGb
    }
}

function Get-GpuInfoList {
    $adapters = @()
    try {
        $videoControllers = Get-CimInstance -ClassName Win32_VideoController -ErrorAction Stop
        foreach ($controller in $videoControllers) {
            $adapterRamGb = if ($controller.AdapterRAM) {
                [math]::Round($controller.AdapterRAM / 1GB, 2)
            }
            else {
                0
            }
            $isDiscrete = $controller.Name -match 'NVIDIA|GeForce|RTX|GTX|Radeon RX|Intel\(R\) Arc'
            $adapters += [pscustomobject]@{
                Name          = $controller.Name
                AdapterRAMGB  = $adapterRamGb
                DriverVersion = $controller.DriverVersion
                IsDiscrete    = [bool]$isDiscrete
            }
        }
    }
    catch {
        Write-Verbose "CIM query for Win32_VideoController failed: $($_.Exception.Message)"
    }
    return $adapters
}

function Get-SystemDriveFreeGb {
    $driveName = ($env:SystemDrive -replace ':', '')
    $driveInfo = [System.IO.DriveInfo]::GetDrives() |
        Where-Object { $_.IsReady -and $_.Name.StartsWith($driveName, [System.StringComparison]::OrdinalIgnoreCase) } |
        Select-Object -First 1
    if ($driveInfo) {
        return [math]::Round($driveInfo.AvailableFreeSpace / 1GB, 2)
    }
    return $null
}

function Get-OllamaStatus {
    $ollamaCommand = Get-Command -Name 'ollama' -ErrorAction SilentlyContinue
    if (-not $ollamaCommand) {
        return [pscustomobject]@{
            Installed       = $false
            ServerReachable = $false
            Version         = $null
            Models          = @()
            HasVisionModel  = $false
        }
    }

    $versionText = (& ollama --version 2>&1 | Out-String).Trim()
    $models = @()
    $serverReachable = $false
    try {
        $tagsResponse = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/tags' -TimeoutSec 3
        $serverReachable = $true
        if ($tagsResponse.models) {
            $models = @($tagsResponse.models | ForEach-Object { $_.name })
        }
    }
    catch {
        Write-Verbose "Ollama API not reachable on 127.0.0.1:11434: $($_.Exception.Message)"
    }

    $hasVision = [bool]($models | Where-Object { $_ -match 'vl|vision|llava|minicpm|gemma3|ui-tars' })
    return [pscustomobject]@{
        Installed       = $true
        ServerReachable = $serverReachable
        Version         = $versionText
        Models          = $models
        HasVisionModel  = $hasVision
    }
}

function Get-RecommendedModelTier {
    param(
        [double]$TotalRamGb,
        [array]$Gpus
    )

    $hasStrongDiscreteGpu = [bool]($Gpus | Where-Object { $_.IsDiscrete -and $_.AdapterRAMGB -ge 7 })
    if ($hasStrongDiscreteGpu) {
        return [pscustomobject]@{
            RecommendedModel = 'qwen3-vl:4b-instruct'
            Reason           = 'Dedicated GPU detected (>= 7 GB VRAM); 4B Instruct balances speed and accuracy.'
        }
    }
    if ($TotalRamGb -ge 12) {
        return [pscustomobject]@{
            RecommendedModel = 'qwen3-vl:2b-instruct'
            Reason           = 'Integrated GPU / shared RAM with >= 12 GB RAM; 2B Instruct fits safely and is validated by Opensky.'
        }
    }
    return [pscustomobject]@{
        RecommendedModel = 'qwen3-vl:2b-instruct'
        Reason           = 'Low RAM (< 12 GB); close heavy apps before running 2B Instruct or consider a free-tier cloud API.'
    }
}

function Write-AuditReport {
    param([pscustomobject]$Report)

    Write-Host ''
    Write-Host '=== Local Skydive System Audit ===' -ForegroundColor Cyan
    Write-Host "OS              : $($Report.OS)"
    Write-Host "CPU             : $($Report.CPU.Name) ($($Report.CPU.LogicalThreads) threads)"
    Write-Host "RAM             : $($Report.Memory.TotalGB) GB total / $($Report.Memory.AvailableGB) GB free"
    Write-Host "System Drive    : $($Report.SystemDriveFreeGB) GB free"

    if ($Report.GPUs.Count -gt 0) {
        foreach ($gpu in $Report.GPUs) {
            $gpuType = if ($gpu.IsDiscrete) { 'Discrete' } else { 'Integrated' }
            Write-Host "GPU             : $($gpu.Name) [$gpuType, $($gpu.AdapterRAMGB) GB reported, driver $($gpu.DriverVersion)]"
        }
    }
    else {
        Write-Host 'GPU             : Unable to read via CIM (check Task Manager -> Performance -> GPU)' -ForegroundColor Yellow
    }

    Write-Host "Ollama Installed: $($Report.Ollama.Installed) ($($Report.Ollama.Version))"
    Write-Host "Ollama Running  : $($Report.Ollama.ServerReachable)"
    Write-Host "Vision Model OK : $($Report.Ollama.HasVisionModel)"
    if ($Report.Ollama.Models.Count -gt 0) {
        Write-Host "Pulled Models   : $($Report.Ollama.Models -join ', ')"
    }
    Write-Host "DotNet csc.exe  : $($Report.Tools.HasDotNetCsc)"
    Write-Host "Git / Node      : Git=$($Report.Tools.HasGit), Node=$($Report.Tools.HasNode), Winget=$($Report.Tools.HasWinget)"
    Write-Host ''
    Write-Host "Recommended Model: $($Report.Recommendation.RecommendedModel)" -ForegroundColor Green
    Write-Host "Why              : $($Report.Recommendation.Reason)"
    Write-Host ''
}

$cpuInfo = Get-CpuInfo
$memoryInfo = Get-MemoryInfo
$gpuList = @(Get-GpuInfoList)
$ollamaStatus = Get-OllamaStatus
$recommendation = Get-RecommendedModelTier -TotalRamGb $memoryInfo.TotalGB -Gpus $gpuList
$cscPath = Join-Path -Path $env:WINDIR -ChildPath 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'

$auditReport = [pscustomobject]@{
    Timestamp         = (Get-Date).ToUniversalTime().ToString('o')
    OS                = [Environment]::OSVersion.VersionString
    CPU               = $cpuInfo
    Memory            = $memoryInfo
    GPUs              = $gpuList
    SystemDriveFreeGB = Get-SystemDriveFreeGb
    Ollama            = $ollamaStatus
    Tools             = [pscustomobject]@{
        HasGit       = [bool](Get-Command -Name 'git' -ErrorAction SilentlyContinue)
        HasNode      = [bool](Get-Command -Name 'node' -ErrorAction SilentlyContinue)
        HasWinget    = [bool](Get-Command -Name 'winget' -ErrorAction SilentlyContinue)
        HasDotNetCsc = (Test-Path -Path $cscPath)
    }
    Recommendation    = $recommendation
}

if ($AsJson) {
    $auditReport | ConvertTo-Json -Depth 5
}
else {
    Write-AuditReport -Report $auditReport
}
