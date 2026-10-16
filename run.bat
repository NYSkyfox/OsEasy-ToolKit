@echo off
title Os-Easy Password Capture
echo.
echo ============================================
echo   Os-Easy Original Password Capture Tool
echo ============================================
echo.
echo [Step 1] Checking Frida...
where frida >nul 2>nul
if errorlevel 1 (
    echo [WARN] frida not found in PATH.
    echo Installing frida + frida-tools (pip)...
    pip install frida frida-tools
)
echo.
echo [Step 2] Locating Student.exe...
setlocal EnableDelayedExpansion

rem Find Student.exe relative to this bat (search common locations)
set "EXE="
for %%D in ("%~dp0" "%~dp0.." "%~dp0os-easy multicast teaching system" "%~dp0oe") do (
    if not defined EXE if exist "%%~D\Student.exe" set "EXE=%%~D\Student.exe"
)
if not defined EXE (
    echo [ERR] Student.exe not found.
    echo Put this run.bat in the SAME folder as Student.exe, or in a parent folder.
    pause
    exit /b 1
)
echo Found: %EXE%
echo.
echo [Step 3] Starting Frida (spawn + inject agent.js)...
echo   - This launches Student.exe suspended.
    echo   - It hooks the core.conf decrypt function.
    echo   - After it prints [OK] hook armed, TRIGGER 'Exit/Unlock' on the Student screen
    echo     (enter ANY password, click OK). The original password will be printed as
    echo     *** PASSWORD CANDIDATE ***
echo.
set "AGENT=%~dp0agent.js"
if not exist "%AGENT%" (
    echo [ERR] agent.js not found next to run.bat
    pause
    exit /b 1
)

rem Run frida in spawn mode, output to a log file AND console
set "LOG=%~dp0capture_log.txt"
frida -f "%EXE%" -l "%AGENT%" 2>&1 | tee "%LOG%"
echo.
echo [DONE] Full log saved to: %LOG%
echo.
pause
endlocal
