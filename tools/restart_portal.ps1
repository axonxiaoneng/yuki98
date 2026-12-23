param([switch]$EnableAgent)
& (Join-Path $PSScriptRoot 'portal_ctl.ps1') restart @PSBoundParameters
exit $LASTEXITCODE
