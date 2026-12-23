[CmdletBinding(SupportsShouldProcess=$true)]
param([switch]$EnableAgent)

$ErrorActionPreference = 'Stop'
$controller = Join-Path (Split-Path -Parent $PSScriptRoot) 'portal_ctl.ps1'
if (-not (Test-Path -LiteralPath $controller -PathType Leaf)) { throw 'Portal controller is missing.' }
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$ps = Join-Path $PSHOME 'powershell.exe'
$arguments = '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "{0}" start' -f $controller
if ($EnableAgent) { $arguments += ' -EnableAgent' }
if ($PSCmdlet.ShouldProcess('Yuki98PortalServer', "Register current-user logon task with a 20-second delay for $user")) {
    $action = New-ScheduledTaskAction -Execute $ps -Argument $arguments -WorkingDirectory (Split-Path $controller)
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
    $trigger.Delay = 'PT20S'
    $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
    $settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    Register-ScheduledTask -TaskName 'Yuki98PortalServer' -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force
}
