# OpenSpec Tracker - PowerShell wrapper for Windows
# Usage: .\track.ps1 [-Path <path>] [-Format <ascii|markdown|json|html>] [-Save <file>]
#
# Examples:
#   .\track.ps1                                    # Generate HTML report
#   .\track.ps1 -Path "C:\my-project"             # Scan specific path
#   .\track.ps1 -Format html -Save report.html    # Generate and save HTML report
#   .\track.ps1 -Format ascii                     # Generate ASCII table

param(
    [string]$Path = ".",
    [ValidateSet("ascii", "markdown", "json", "html")]
    [string]$Format = "html",
    [string]$Save
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$pythonScript = Join-Path $scriptDir "main.py"

# Find Python executable
function Find-Python {
    $candidates = @("python3", "python")
    foreach ($candidate in $candidates) {
        try {
            $result = Get-Command $candidate -ErrorAction SilentlyContinue
            if ($null -ne $result) {
                return $candidate
            }
        } catch {
            # Continue searching
        }
    }
    return $null
}

$python = Find-Python
if ($null -eq $python) {
    Write-Error "Python interpreter not found. Please install Python 3.x."
    exit 1
}

# Verify Python script exists
if (-not (Test-Path $pythonScript)) {
    Write-Error "Python script not found: $pythonScript"
    exit 1
}

# Build arguments
$argsList = @()

if ($Path -ne ".") {
    # Resolve to absolute path for Windows
    $absPath = Resolve-Path $Path -ErrorAction SilentlyContinue
    if ($null -eq $absPath) {
        Write-Error "Path not found: $Path"
        exit 1
    }
    $argsList += "--path", $absPath.Path
}

$argsList += "--format", $Format

if ($Save) {
    $argsList += "--save", $Save
}

# Execute
try {
    & $python $pythonScript @argsList
} catch {
    Write-Error "Script execution failed: $_"
    exit 1
}
