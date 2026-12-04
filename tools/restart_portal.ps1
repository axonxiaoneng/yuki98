$procs = Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -like '*serve_portal.py*' }
if ($procs) {
  foreach ($p in $procs) { "killing PID $($p.ProcessId) : $($p.Name)"; Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }
} else { "no serve_portal process found" }
Start-Sleep -Seconds 1
$exe = 'E:\python\python.exe'
if (-not (Test-Path $exe)) { "MISSING $exe" ; exit 1 }
Start-Process -FilePath $exe -ArgumentList 'D:\win9x\yuki98\tools\serve_portal.py' -WorkingDirectory 'D:\win9x\yuki98' -WindowStyle Hidden
Start-Sleep -Seconds 3
$new = Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -like '*serve_portal.py*' }
foreach ($p in $new) { "started PID $($p.ProcessId)" }
