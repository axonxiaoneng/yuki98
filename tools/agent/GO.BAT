@echo off
c:\windows\system\regsvr32.exe /s c:\windows\system\vbscript.dll
c:\windows\system\regsvr32.exe /s c:\windows\system\jscript.dll
c:\windows\system\regsvr32.exe /s c:\windows\system\scrrun.dll
c:\windows\regedit.exe /s c:\agent\vbs.reg
start /min c:\windows\wscript.exe c:\agent\yuki2.vbs
