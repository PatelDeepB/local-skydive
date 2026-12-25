<#
.SYNOPSIS
    Downloads, SHA-256 verifies, and installs the latest Opensky Windows x64 release.
.DESCRIPTION
    Queries the official saadkamal/opensky GitHub Releases API, downloads the Windows x64
    installer and SHA256SUMS into the gitignored downloads/ folder, verifies the SHA-256
    digest and Authenticode signature status, and runs the installer.
.PARAMETER Tag
    Optional release tag (for example v0.9.15). Defaults to latest release.
.PARAMETER DownloadDir
    Target folder for downloaded installer files. Defaults to <repo>/downloads.
.PARAMETER Silent
    Runs the NSIS installer silently (/S). Default runs interactively or silently as requested.
.PARAMETER SkipInstall
    Downloads and verifies the installer without executing it.
.EXAMPLE
    .\scripts\Install-Opensky.ps1
.EXAMPLE
    .\scripts\Install-Opensky.ps1 -Silent
#>
[CmdletBinding()]
param(
    [string]$Tag = '',
    [string]$DownloadDir = '',
    [switch]$Silent,
    [switch]$SkipInstall
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Get-OpenskyReleaseMetadata {
    param([string]$ReleaseTag)

    $baseUrl = 'https://api.github.com/repos/saadkamal/opensky/releases'
    $releaseUrl = if ($ReleaseTag) {
        "$baseUrl/tags/$ReleaseTag"
    }
    else {
        "$baseUrl/latest"
    }
    $headers = @{ 'User-Agent' = 'local-skydive-windows-setup' }
    return Invoke-RestMethod -Uri $releaseUrl -Headers $headers -TimeoutSec 30
}

function Find-ReleaseAsset {
    param(
        [array]$Assets,
        [string]$Pattern
    )

    $match = $Assets | Where-Object { $_.name -match $Pattern } | Select-Object -First 1
    if (-not $match) {
        throw "Could not find release asset matching pattern '$Pattern'."
    }
    return $match
}

function Save-ReleaseFile {
    param(
        [string]$DownloadUrl,
        [string]$DestinationPath
    )

    Write-Host "Downloading $(Split-Path -Path $DestinationPath -Leaf)..." -ForegroundColor Cyan
    $headers = @{ 'User-Agent' = 'local-skydive-windows-setup' }
    Invoke-WebRequest -Uri $DownloadUrl -OutFile $DestinationPath -Headers $headers -UseBasicParsing
}

function Get-ExpectedHashFromSums {
    param(
        [string]$SumsPath,
        [string]$FileName
    )

    $lines = Get-Content -Path $SumsPath
    foreach ($line in $lines) {
        if ($line -match '^([a-fA-F0-9]{64})\s+\*?(.+)$') {
            $hashValue = $matches[1].ToLowerInvariant()
            $entryName = $matches[2].Trim()
            if ($entryName -eq $FileName) {
                return $hashValue
            }
        }
    }
    throw "No SHA-256 entry for '$FileName' found inside SHA256SUMS."
}

function Assert-InstallerIntegrity {
    param(
        [string]$InstallerPath,
        [string]$ExpectedSumsHash,
        [string]$ApiDigest
    )

    $actualHash = (Get-FileHash -Path $InstallerPath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actualHash -ne $ExpectedSumsHash) {
        throw "SHA256SUMS mismatch! Expected $ExpectedSumsHash, got $actualHash."
    }
    if ($ApiDigest -and ($ApiDigest -match '^sha256:([a-fA-F0-9]{64})$')) {
        $expectedApiHash = $matches[1].ToLowerInvariant()
        if ($actualHash -ne $expectedApiHash) {
            throw "GitHub release digest mismatch! Expected $expectedApiHash, got $actualHash."
        }
    }
    Write-Host "SHA-256 verified: $actualHash" -ForegroundColor Green

    $signature = Get-AuthenticodeSignature -FilePath $InstallerPath
    $signerText = if ($signature.SignerCertificate) { $signature.SignerCertificate.Subject } else { 'None' }
    Write-Host "Signature status: $($signature.Status) (Signer: $signerText)"
}

function Start-OpenskyInstaller {
    param(
        [string]$InstallerPath,
        [bool]$UseSilentMode
    )

    if ($UseSilentMode) {
        Write-Host 'Running Opensky installer silently...' -ForegroundColor Cyan
        $process = Start-Process -FilePath $InstallerPath -ArgumentList '/S' -Wait -PassThru
        if ($process.ExitCode -ne 0) {
            throw "Opensky silent installer exited with code $($process.ExitCode)."
        }
    }
    else {
        Write-Host 'Running Opensky installer interactively...' -ForegroundColor Cyan
        $process = Start-Process -FilePath $InstallerPath -Wait -PassThru
        if ($process.ExitCode -ne 0) {
            throw "Opensky installer exited with code $($process.ExitCode)."
        }
    }
    Write-Host 'Opensky installation completed.' -ForegroundColor Green
}

$repoRoot = Split-Path -Path $PSScriptRoot -Parent
if (-not $DownloadDir) {
    $DownloadDir = Join-Path -Path $repoRoot -ChildPath 'downloads'
}
if (-not (Test-Path -Path $DownloadDir)) {
    $null = New-Item -ItemType Directory -Path $DownloadDir -Force
}

$release = Get-OpenskyReleaseMetadata -ReleaseTag $Tag
Write-Host "Latest Opensky release: $($release.tag_name) ($($release.name))" -ForegroundColor Cyan

$installerAsset = Find-ReleaseAsset -Assets $release.assets -Pattern '^Opensky-.*-win-x64-Setup\.exe$'
$sumsAsset = Find-ReleaseAsset -Assets $release.assets -Pattern '^SHA256SUMS$'

$installerPath = Join-Path -Path $DownloadDir -ChildPath $installerAsset.name
$sumsPath = Join-Path -Path $DownloadDir -ChildPath 'SHA256SUMS'

Save-ReleaseFile -DownloadUrl $sumsAsset.browser_download_url -DestinationPath $sumsPath
Save-ReleaseFile -DownloadUrl $installerAsset.browser_download_url -DestinationPath $installerPath

$expectedHash = Get-ExpectedHashFromSums -SumsPath $sumsPath -FileName $installerAsset.name
$apiDigest = if ($installerAsset.PSObject.Properties['digest']) { [string]$installerAsset.digest } else { '' }
Assert-InstallerIntegrity -InstallerPath $installerPath -ExpectedSumsHash $expectedHash -ApiDigest $apiDigest

if ($SkipInstall) {
    Write-Host "SkipInstall specified. Verified installer saved at: $installerPath" -ForegroundColor Yellow
    exit 0
}

Start-OpenskyInstaller -InstallerPath $installerPath -UseSilentMode ([bool]$Silent)
