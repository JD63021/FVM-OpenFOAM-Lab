@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
echo MathBridge FVM Lab 2 - setup for Windows x64
echo This will check WSL2, Ubuntu and the Linux solver tools.
echo Your original MathBridge folder and results will stay in place.
choice /C YN /M "Check this PC and install the v2 app in a separate folder"
if errorlevel 2 exit /b 1
if not exist "%SystemRoot%\System32\wsl.exe" goto now
set "MBWSL="
for %%D in (Ubuntu-24.04 Ubuntu-22.04 Ubuntu) do (
    if not defined MBWSL (
        wsl.exe -d %%D --exec /bin/bash ./setup.sh probe >nul 2>&1
        if not errorlevel 1 set "MBWSL=%%D"
    )
)
if not defined MBWSL goto now
echo Using %MBWSL%
wsl.exe -d %MBWSL% --exec /bin/bash ./setup.sh install
if errorlevel 1 goto fail
if not exist "%LOCALAPPDATA%\MathBridgeFVM2" mkdir "%LOCALAPPDATA%\MathBridgeFVM2"
> "%LOCALAPPDATA%\MathBridgeFVM2\distro.txt" echo %MBWSL%
if errorlevel 1 goto fail
echo Setup complete. Open START_FVM_LAB.cmd to run the GUI.
pause
exit /b 0
:now
echo A supported Ubuntu environment could not be started from this folder.
echo Extract the ZIP to a local drive. You can inspect distributions with wsl -l -v.
choice /C YN /M "Request administrator approval to install WSL and Ubuntu-24.04"
if errorlevel 2 goto fail
powershell.exe -NoProfile -Command "Start-Process -FilePath 'wsl.exe' -ArgumentList '--install','-d','Ubuntu-24.04' -Verb RunAs -Wait -ErrorAction Stop"
echo Restart if requested, open Ubuntu-24.04 and create your Linux username and password.
echo Then run this installer again under the same Windows account.
pause
exit /b 1
:fail
echo Setup incomplete. See the messages above and README.txt.
pause
exit /b 1
