@echo off
rem Yuki command channel agent (telnet raw TCP version)
cd \agent
:loop
if exist cmd.txt del cmd.txt >nul
if exist run.bat del run.bat >nul
if exist out.txt del out.txt >nul
telnet 10.0.2.2 9998 > cmd.txt
if not exist cmd.txt goto idle
copy cmd.txt run.bat >nul
echo ---END--- >> run.bat
type run.bat > out.txt
call run.bat >> out.txt
if not exist out.txt echo (no output) > out.txt
telnet 10.0.2.2 9997 < out.txt
del cmd.txt >nul
:idle
ping -n 3 127.0.0.1 >nul
goto loop
