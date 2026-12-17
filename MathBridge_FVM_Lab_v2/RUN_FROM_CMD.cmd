@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
set "MBWSL="
if exist "%LOCALAPPDATA%\MathBridgeFVM2\distro.txt" set /p MBWSL=<"%LOCALAPPDATA%\MathBridgeFVM2\distro.txt"
for %%D in (Ubuntu-24.04 Ubuntu-22.04 Ubuntu) do (
    if "%%D"=="%MBWSL%" (
        wsl.exe -d %%D --exec /bin/bash ./start.sh terminal
        if errorlevel 1 goto fail
        goto done
    )
)
echo Please run INSTALL_WINDOWS.cmd first.
:fail
echo The app stopped or a study failed. Review the messages above.
pause
exit /b 1
:done
pause
exit /b 0
