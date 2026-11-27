cd /d %~dp0
DriverInstall.exe /S /DIR=%~dp0 /OPT=uninst /d1=KbFilter
shutdown -r -t 0
