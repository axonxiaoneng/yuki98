[CmdletBinding()]
param(
    [Parameter(Position=0)]
    [ValidateSet('start','stop','restart','status')]
    [string]$Action = 'status',
    [ValidateRange(1,65535)]
    [int]$Port = 8000,
    [switch]$EnableAgent
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$server = Join-Path $PSScriptRoot 'serve_portal.py'
$logs = Join-Path $root 'logs'
$statePath = Join-Path $logs "portal-$Port.pid"
$controlLog = Join-Path $logs 'portal-control.log'
$escapedServer = [regex]::Escape($server)
# Match the full script argument; the interpreter itself can be quoted.
$commandPattern = '^(?:"[^"]+"|\S+) (?:"' + $escapedServer + '"|' + $escapedServer + ') --port ' + $Port + ' --managed ([a-f0-9]{32})(?: --enable-agent)?$'

function Get-ManagedPortal {
    if (-not (Test-Path -LiteralPath $statePath -PathType Leaf)) { return }
    $record = (Get-Content -LiteralPath $statePath -Raw) -split '\s+'
    $processId = 0
    if ($record.Count -lt 4 -or -not [int]::TryParse($record[0], [ref]$processId)) {
        throw 'Invalid portal PID record.'
    }
    $process = Get-Process -Id $processId -ErrorAction SilentlyContinue
    if (-not $process) { return }
    try {
        $null = $process.Handle
        $ticks = $process.StartTime.ToUniversalTime().Ticks.ToString()
    } catch {
        if ($process.HasExited) { return }
        throw
    }
    if ($ticks -ne $record[1]) { return }
    $instance = Get-CimInstance Win32_Process -Filter "ProcessId=$processId"
    if (-not $instance -and $process.HasExited) { return }
    $command = [regex]::Match(([string]$instance.CommandLine).Trim(), $commandPattern, 'IgnoreCase')
    if ($instance.Name -notmatch '^python(?:w|[0-9.]*)\.exe$' -or -not $command.Success) {
        throw 'Portal PID record does not identify the managed Yuki98 process.'
    }
    if ($command.Groups[1].Value -cne $record[2]) { throw 'Portal instance ID does not match the PID record.' }
    $process | Add-Member -NotePropertyName PortalInstance -NotePropertyValue $record[2]
    $process | Add-Member -NotePropertyName AgentEnabled -NotePropertyValue ($record[3] -eq '1')
    return $process
}

function Start-Portal([bool]$withAgent) {
    if (Get-ManagedPortal) { Write-Output "Yuki98 is already running on port $Port."; return }
    $python = $env:YUKI98_PYTHON
    if (-not $python) {
        $python = 'E:\python\python.exe'
        if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
            $python = (Get-Command python.exe -CommandType Application).Source
        }
    }
    $instanceId = [Guid]::NewGuid().ToString('N')
    $argumentList = '"{0}" --port {1} --managed {2}' -f $server, $Port, $instanceId
    $agentFlag = [int]($withAgent -or $env:YUKI98_ENABLE_AGENT -eq '1')
    if ($agentFlag) { $argumentList += ' --enable-agent' }
    $process = Start-Process -FilePath $python -ArgumentList $argumentList -WorkingDirectory $root -WindowStyle Hidden -PassThru
    $ready = Join-Path $logs "portal-$Port-$instanceId.ready"
    try {
        $ticks = $process.StartTime.ToUniversalTime().Ticks
        Set-Content -LiteralPath $statePath -Value "$($process.Id) $ticks $instanceId $agentFlag" -Encoding Ascii
        for ($i = 0; $i -lt 50; $i++) {
            if ($process.HasExited) { throw "Portal exited during startup (exit $($process.ExitCode)). See logs/portal.log." }
            if (Test-Path -LiteralPath $ready -PathType Leaf) {
                Write-Output "Yuki98 started (PID $($process.Id), 127.0.0.1:$Port)."
                return
            }
            Start-Sleep -Milliseconds 200
        }
        throw 'Timed out waiting for the portal to bind. See logs/portal.log.'
    } catch {
        if (-not $process.HasExited) {
            # This Process object holds the handle for the child we just launched.
            $process.Kill()
            $process.WaitForExit()
        }
        if (Test-Path -LiteralPath $statePath) { Remove-Item -LiteralPath $statePath }
        throw
    }
}

function Stop-Portal {
    $process = Get-ManagedPortal
    if ($process) {
        $stopFile = Join-Path $logs "portal-$Port-$($process.PortalInstance).stop"
        Set-Content -LiteralPath $stopFile -Value 'stop' -Encoding Ascii
        if (-not $process.WaitForExit(6000)) {
            throw 'Managed portal did not exit after the stop request. See logs/portal.log.'
        }
        if (Test-Path -LiteralPath $stopFile) { Remove-Item -LiteralPath $stopFile }
        Write-Output "Yuki98 stopped (PID $($process.Id))."
    } else {
        Write-Output "Yuki98 managed portal is stopped on port $Port."
    }
    if (Test-Path -LiteralPath $statePath) { Remove-Item -LiteralPath $statePath }
}

$mutex = New-Object Threading.Mutex($false, ('Global\Yuki98Portal-' + $root.Replace('\','_').Replace(':','_')))
$locked = $false
try {
    try { $locked = $mutex.WaitOne(20000) } catch [Threading.AbandonedMutexException] { $locked = $true }
    if (-not $locked) { throw 'Portal controller is busy.' }
    if ($Action -ne 'status') { [IO.Directory]::CreateDirectory($logs) | Out-Null }
    switch ($Action) {
        'start' { Start-Portal $EnableAgent.IsPresent }
        'stop' { Stop-Portal }
        'restart' {
            $withAgent = $EnableAgent.IsPresent
            if (-not $PSBoundParameters.ContainsKey('EnableAgent')) {
                $previous = Get-ManagedPortal
                if ($previous) { $withAgent = $previous.AgentEnabled }
            }
            Stop-Portal
            Start-Portal $withAgent
        }
        'status' {
            $process = Get-ManagedPortal
            if ($process) { Write-Output "Yuki98 is running (PID $($process.Id), 127.0.0.1:$Port)." }
            else { Write-Output "Yuki98 managed portal is stopped on port $Port." }
        }
    }
} catch {
    if ($locked -and (Test-Path -LiteralPath $logs)) {
        if ((Test-Path -LiteralPath $controlLog) -and (Get-Item -LiteralPath $controlLog).Length -ge 1MB) {
            [IO.File]::Copy($controlLog, "$controlLog.1", $true)
            [IO.File]::WriteAllText($controlLog, '')
        }
        Add-Content -LiteralPath $controlLog -Encoding Ascii -Value "$(Get-Date -Format o) $Action failed ($($_.Exception.GetType().Name))"
    }
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
} finally {
    if ($locked) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
