<#
.SYNOPSIS
    Extracts visible interactive Windows UI Automation controls from the active foreground window.
.DESCRIPTION
    Uses Microsoft-signed PowerShell + UIAutomationClient assemblies (no unsigned .exe
    compiled to disk, so it works cleanly under Windows 11 Smart App Control).
    Reads only the foreground window and skips password field values.
#>
param(
    [int]$MaxControls = 80
)

$ErrorActionPreference = 'Stop'

Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type -AssemblyName WindowsBase

if (-not ('LocalSkydiveWin32' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class LocalSkydiveWin32 {
    [DllImport("user32.dll")]
    public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")]
    public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint processId);
}
'@
}

$targetTypes = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
@('Button', 'Edit', 'ComboBox', 'CheckBox', 'RadioButton', 'Hyperlink', 'MenuItem', 'TabItem', 'ListItem', 'Document') | ForEach-Object {
    [void]$targetTypes.Add($_)
}

function Convert-RectToMap {
    param([System.Windows.Rect]$RectValue)
    if ($RectValue.IsEmpty) {
        return @{ left = 0; top = 0; width = 0; height = 0 }
    }
    $left = if ([double]::IsInfinity($RectValue.Left) -or [double]::IsNaN($RectValue.Left)) { 0 } else { [int][math]::Round($RectValue.Left) }
    $top = if ([double]::IsInfinity($RectValue.Top) -or [double]::IsNaN($RectValue.Top)) { 0 } else { [int][math]::Round($RectValue.Top) }
    $width = if ([double]::IsInfinity($RectValue.Width) -or [double]::IsNaN($RectValue.Width) -or $RectValue.Width -lt 0) { 0 } else { [int][math]::Round($RectValue.Width) }
    $height = if ([double]::IsInfinity($RectValue.Height) -or [double]::IsNaN($RectValue.Height) -or $RectValue.Height -lt 0) { 0 } else { [int][math]::Round($RectValue.Height) }
    return @{ left = $left; top = $top; width = $width; height = $height }
}

$timer = [System.Diagnostics.Stopwatch]::StartNew()
$hwnd = [LocalSkydiveWin32]::GetForegroundWindow()
if ($hwnd -eq [IntPtr]::Zero) {
    @{
        window_title = ''
        process_name = ''
        window_rect  = @{ left = 0; top = 0; width = 0; height = 0 }
        controls     = @()
        capture_ms   = 0
    } | ConvertTo-Json -Compress -Depth 4
    exit 0
}

$root = [System.Windows.Automation.AutomationElement]::FromHandle($hwnd)
$windowTitle = ''
try { $windowTitle = [string]$root.Current.Name } catch {}

$processName = ''
try {
    [uint32]$procId = 0
    [void][LocalSkydiveWin32]::GetWindowThreadProcessId($hwnd, [ref]$procId)
    if ($procId -gt 0) {
        $proc = Get-Process -Id $procId -ErrorAction SilentlyContinue
        if ($proc) { $processName = "$($proc.ProcessName).exe" }
    }
}
catch {}

$windowRect = @{ left = 0; top = 0; width = 0; height = 0 }
try { $windowRect = Convert-RectToMap -RectValue $root.Current.BoundingRectangle } catch {}

$condition = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::IsOffscreenProperty,
    $false
)
$elements = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $condition)
$controls = [System.Collections.Generic.List[object]]::new()
$refId = 1

for ($i = 0; $i -lt $elements.Count -and $refId -le $MaxControls; $i++) {
    $el = $elements[$i]
    try {
        $controlType = $el.Current.ControlType
        if (-not $controlType) { continue }
        $typeName = $controlType.ProgrammaticName -replace '^ControlType\.', ''
        if (-not $targetTypes.Contains($typeName)) { continue }

        $bounds = $el.Current.BoundingRectangle
        if ($bounds.IsEmpty -or $bounds.Width -lt 6 -or $bounds.Height -lt 6) { continue }

        $isPassword = [bool]$el.Current.IsPassword
        $name = [string]$el.Current.Name
        if ([string]::IsNullOrWhiteSpace($name) -and $typeName -notin @('Edit', 'Document')) { continue }
        if ($name.Length -gt 80) { $name = $name.Substring(0, 80) }

        $controls.Add(@{
            ref           = $refId
            name          = if ($isPassword) { '' } else { $name }
            control_type  = $typeName
            rect          = (Convert-RectToMap -RectValue $bounds)
            is_enabled    = [bool]$el.Current.IsEnabled
            is_password   = $isPassword
            value_preview = ''
        })
        $refId++
    }
    catch {
        # Skip transient UI elements closed during enumeration.
    }
}

$timer.Stop()
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
@{
    window_title = $windowTitle
    process_name = $processName
    window_rect  = $windowRect
    controls     = $controls
    capture_ms   = [math]::Round($timer.Elapsed.TotalMilliseconds, 2)
} | ConvertTo-Json -Compress -Depth 5
