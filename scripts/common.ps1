# Shared by the other scripts. You do not run this file yourself.

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend"

# Runs a program and stops the script if that program reports a failure.
function Invoke-Checked {
    param([string]$What, [scriptblock]$Command)
    Write-Host ""
    Write-Host "== $What" -ForegroundColor Cyan
    & $Command
    if ($LASTEXITCODE -ne 0) {
        throw "$What failed. Copy the messages above when you ask for help."
    }
}

# The private copy of Python that setup.ps1 creates in backend\.venv, or the installer's own
function Get-ProjectPython {
    $installed = Join-Path $Root "python/python.exe"
    if (Test-Path $installed) { return $installed }
    foreach ($path in "Scripts/python.exe", "bin/python") {
        $python = Join-Path $Backend ".venv/$path"
        if (Test-Path $python) { return $python }
    }
    throw "SautiNexa is not set up yet. Run .\scripts\setup.ps1 first."
}

# Returns a version number, or $null when the program is missing.
function Get-ToolVersion {
    param([string]$Program, [string[]]$Arguments)
    if (-not (Get-Command $Program -ErrorAction SilentlyContinue)) { return $null }
    $ErrorActionPreference = "Continue"
    $text = (& $Program @Arguments 2>&1 | Out-String)
    if ($text -match "(\d+\.\d+\.\d+)") { return [version]$Matches[1] }
    return $null
}

function Test-PythonVersion {
    param($Version)
    return ($Version -and $Version -ge [version]"3.11" -and $Version -lt [version]"3.15")
}

function Test-NodeVersion {
    param($Version)
    if (-not $Version) { return $false }
    if ($Version.Major -eq 22) { return $Version -ge [version]"22.22.2" }
    return $Version -ge [version]"24.15.0"
}

# Finds a suitable Python, trying the Windows "py" launcher first.
function Find-Python {
    $choices = @(
        @("py", "-3.13"), @("py", "-3.12"), @("py", "-3.14"), @("py", "-3.11"),
        @("python"), @("python3")
    )
    foreach ($choice in $choices) {
        $extra = @($choice | Select-Object -Skip 1)
        $version = Get-ToolVersion $choice[0] ($extra + "--version")
        if (Test-PythonVersion $version) {
            return [pscustomobject]@{ Program = $choice[0]; Arguments = $extra; Version = $version }
        }
    }
    return $null
}

function Test-PortInUse {
    param([int]$Port)
    $client = New-Object System.Net.Sockets.TcpClient
    try { $client.Connect("127.0.0.1", $Port); return $true }
    catch { return $false }
    finally { $client.Close() }
}
