# Checks that this computer has the programs SautiNexa needs. It changes nothing.

. (Join-Path $PSScriptRoot "common.ps1")

$python = Find-Python
$node = Get-ToolVersion "node" @("--version")
$npm = Get-ToolVersion "npm" @("--version")
$git = Get-ToolVersion "git" @("--version")

$results = @(
    [pscustomobject]@{ Name = "Python"; Version = $python.Version; Good = [bool]$python
        Fix = "winget install --id Python.Python.3.13 -e" }
    [pscustomobject]@{ Name = "Node.js"; Version = $node; Good = (Test-NodeVersion $node)
        Fix = "winget install --id OpenJS.NodeJS.LTS -e" }
    [pscustomobject]@{ Name = "npm"; Version = $npm; Good = [bool]$npm
        Fix = "npm comes with Node.js" }
    [pscustomobject]@{ Name = "Git"; Version = $git; Good = [bool]$git
        Fix = "winget install --id Git.Git -e" }
    [pscustomobject]@{ Name = "PowerShell"; Version = $PSVersionTable.PSVersion
        Good = $PSVersionTable.PSVersion -ge [version]"5.1"; Fix = "Install Windows updates" }
)

foreach ($result in $results) {
    if ($result.Good) {
        Write-Host ("OK       {0,-11} {1}" -f $result.Name, $result.Version) -ForegroundColor Green
    }
    else {
        $found = if ($result.Version) { "$($result.Version) is too old" } else { "not found" }
        Write-Host ("MISSING  {0,-11} {1}. Fix: {2}" -f $result.Name, $found, $result.Fix) -ForegroundColor Red
    }
}

if ($results | Where-Object { -not $_.Good }) {
    Write-Host ""
    Write-Host "Run the commands shown after 'Fix', open a new PowerShell window, and check again."
    exit 1
}
Write-Host ""
Write-Host "This computer is ready. Next, run .\scripts\setup.ps1"
