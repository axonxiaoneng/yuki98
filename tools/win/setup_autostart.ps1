$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8

$srv = 'D:\win9x\yuki98\tools\serve_portal.py'
if (-not (Test-Path $srv)) { Write-Output "FAIL: script not found: $srv"; exit 1 }

$py = 'E:\python\pythonw.exe'
if (-not (Test-Path $py)) { $py = 'E:\python\python.exe' }
if (-not (Test-Path $py)) { Write-Output 'FAIL: python not found'; exit 1 }
Write-Output "python  = $py"
Write-Output "script  = $srv"

Write-Output ''
Write-Output '=== 1) delete old task (if any) ==='
schtasks /delete /tn 'Yuki98PortalServer' /f 2>&1 | Out-Null

Write-Output '=== 2) create logon task ==='
$tr = '"{0}" "{1}"' -f $py, $srv
schtasks /create /tn 'Yuki98PortalServer' /tr $tr /sc onlogon /delay 0000:20 /f 2>&1

Write-Output ''
Write-Output '=== 3) start it now ==='
schtasks /run /tn 'Yuki98PortalServer' 2>&1
Start-Sleep -Seconds 4

Write-Output ''
Write-Output '=== 4) verify ==='
$listen = (netstat -ano | Select-String ':8000\s.*LISTENING')
if ($listen) { Write-Output '  port 8000 LISTENING:'; $listen | ForEach-Object { Write-Output ("   " + $_.ToString().Trim()) } }
else { Write-Output '  port 8000 NOT listening yet' }

Write-Output ''
Write-Output '=== 5) HTTP check ==='
foreach ($u in @('http://127.0.0.1:8000/index.html','http://127.0.0.1:8000/player98.html')) {
  $code = & curl.exe -s -o NUL -w "%{http_code} %{size_download}B" --max-time 8 $u
  Write-Output ("  $u -> $code")
}
Write-Output ''
Write-Output '=== 6) task info ==='
schtasks /query /tn 'Yuki98PortalServer' /fo LIST /v 2>&1 | Select-String 'TaskName|Status|状态|Next Run|下次|Task To Run|要运行的任务'
