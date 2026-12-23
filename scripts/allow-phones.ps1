# Lets phones on the same Wi-Fi reach SautiNexa through the Windows firewall.
# Windows asks for permission, because only an administrator may change the firewall.
# To take it back: .\scripts\allow-phones.ps1 -Remove

param([switch]$Remove, [switch]$Elevated)

. (Join-Path $PSScriptRoot "common.ps1")

$name = "SautiNexa phones"
$port = 8443

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$administrator = [Security.Principal.WindowsBuiltInRole]::Administrator
if (-not ([Security.Principal.WindowsPrincipal]$identity).IsInRole($administrator)) {
    Write-Host "Windows now asks for permission. Choose Yes."
    $arguments = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "`"$PSCommandPath`"", "-Elevated")
    if ($Remove) { $arguments += "-Remove" }
    $done = Start-Process powershell -Verb RunAs -Wait -PassThru -ArgumentList $arguments
    if ($done.ExitCode -ne 0) { throw "The firewall was not changed." }
    if ($Remove) { Write-Host "Phones can no longer reach SautiNexa." -ForegroundColor Green }
    else { Write-Host "Phones on the same Wi-Fi can now reach SautiNexa." -ForegroundColor Green }
    exit 0
}

try {
    Get-NetFirewallRule -DisplayName $name -ErrorAction SilentlyContinue | Remove-NetFirewallRule
    if (-not $Remove) {
        # Only devices on the same network, and only this one port.
        New-NetFirewallRule -DisplayName $name -Direction Inbound -Action Allow -Protocol TCP `
            -LocalPort $port -RemoteAddress LocalSubnet -Profile Any | Out-Null

        # If somebody pressed Cancel when Windows asked about Python, Windows made a rule that blocks
        # it, and that rule is stronger than ours. Switch off only the ones for our own Python.
        $python = Get-ProjectPython
        $ours = @($python, (& $python -c "import sys; print(sys._base_executable)")) |
            ForEach-Object { [IO.Path]::GetFullPath($_) }
        Get-NetFirewallRule -Direction Inbound -Action Block -Enabled True -ErrorAction SilentlyContinue |
            Where-Object {
                $program = ($_ | Get-NetFirewallApplicationFilter).Program
                $program -and $ours -contains [Environment]::ExpandEnvironmentVariables($program)
            } | Disable-NetFirewallRule
    }
    Write-Host "Done." -ForegroundColor Green
}
catch {
    Write-Host $_ -ForegroundColor Red
    if ($Elevated) { Read-Host "Copy the red text, then press Enter" }
    exit 1
}
exit 0
