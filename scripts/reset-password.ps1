# Gives the owner a new password when it was forgotten. SautiNexa may be running.

. (Join-Path $PSScriptRoot "common.ps1")

$python = Get-ProjectPython
Push-Location $Backend
try { & $python -m app.access.reset }
finally { Pop-Location }
