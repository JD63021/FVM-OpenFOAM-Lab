@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "ERRORLEVEL="
cd /d "%~dp0"
if not "%errorlevel%"=="0" goto fail
set "MBWSL="
if exist "%LOCALAPPDATA%\MathBridgeFVM2\distro.txt" set /p MBWSL=<"%LOCALAPPDATA%\MathBridgeFVM2\distro.txt"
set "DISTRO="
for %%D in (Ubuntu-24.04 Ubuntu-22.04 Ubuntu) do if "%%D"=="%MBWSL%" set "DISTRO=%%D"
if not defined DISTRO goto not_installed
"%SystemRoot%\System32\wsl.exe" -d %DISTRO% --exec /bin/bash ./start.sh terminal
set "RC=%errorlevel%"
if "%RC%"=="0" goto done
echo WSL launcher returned %RC%.
goto fail
:not_installed
echo Please run INSTALL_WINDOWS.cmd first.
:fail
echo The app stopped or a study failed. Review the messages above.
pause
exit /b 1
:done
pause
exit /b 0
