cd /d %~dp0
DriverInstall.exe /S /DIR=%~dp0  /OPT=install /d1=FbdATS /d2=easyusbflt /d3=ProcFireWall /d4=OeNetLimit
shutdown -r -t 0
