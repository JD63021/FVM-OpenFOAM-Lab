@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "ERRORLEVEL="
cd /d "%~dp0"
if not "%errorlevel%"=="0" goto missing
echo MathBridge FVM Lab 2.2 - corrected Windows setup
echo This will check WSL2, Ubuntu and the Linux solver tools.
echo Your original MathBridge folder, cache and results will stay in place.
if not exist "setup.sh" goto missing
if not exist "SHA256SUMS" goto missing
if not exist "app\backend.sh" goto missing
choice /C YN /M "Check this PC and install the v2 app in a separate folder"
if not "%errorlevel%"=="1" exit /b 1
set "WSL=%SystemRoot%\System32\wsl.exe"
if not exist "%WSL%" goto now
set "MBWSL="
for %%D in (Ubuntu-24.04 Ubuntu-22.04 Ubuntu) do if not defined MBWSL call :probe %%D
if not defined MBWSL goto now
echo Using %MBWSL%
"%WSL%" -d %MBWSL% --exec /bin/bash ./setup.sh install
set "RC=%errorlevel%"
if not "%RC%"=="0" goto fail
if not exist "%LOCALAPPDATA%\MathBridgeFVM2" mkdir "%LOCALAPPDATA%\MathBridgeFVM2"
if not exist "%LOCALAPPDATA%\MathBridgeFVM2" goto failed_save
> "%LOCALAPPDATA%\MathBridgeFVM2\distro.txt" echo %MBWSL%
if not "%errorlevel%"=="0" goto failed_save
echo Setup complete. Open START_FVM_LAB.cmd to run the GUI.
pause
exit /b 0

:probe
"%WSL%" -d %~1 --exec /bin/bash ./setup.sh probe >nul 2>&1
set "RC=%errorlevel%"
if "%RC%"=="0" set "MBWSL=%~1"
if not "%RC%"=="0" echo Ubuntu probe %~1 returned %RC%
exit /b 0

:now
echo No supported Ubuntu environment could be started.
echo Registered distributions:
if exist "%WSL%" "%WSL%" --list --verbose
if not exist "%WSL%" echo Windows WSL executable is missing.
echo If Ubuntu is listed already, try opening it from Start and complete its initial setup.
echo Also make sure the entire ZIP was extracted to a local Windows drive.
choice /C YN /M "Request administrator approval to install WSL and Ubuntu-24.04"
if not "%errorlevel%"=="1" goto incomplete
powershell.exe -NoProfile -Command "try { $p = Start-Process -FilePath 'wsl.exe' -ArgumentList '--install','-d','Ubuntu-24.04' -Verb RunAs -Wait -PassThru -ErrorAction Stop; exit $p.ExitCode } catch { Write-Error $_; exit 1 }"
set "RC=%errorlevel%"
echo WSL installer returned %RC%.
if not "%RC%"=="0" echo If the install failed, open PowerShell as Administrator and run: wsl --install -d Ubuntu-24.04
echo Restart if requested. Open Ubuntu-24.04 under your normal Windows account.
echo Complete Ubuntu setup (Linux username and password) if prompted.
echo Confirm that wsl --list --verbose shows Ubuntu-24.04 with version 2.
echo Then run INSTALL_WINDOWS.cmd again under your normal Windows account.
goto incomplete

:missing
echo Extract the entire MathBridge ZIP and run the installer next to setup.sh and SHA256SUMS.
goto incomplete

:failed_save
echo Linux setup returned success, but the Windows launcher settings could not be saved.
goto incomplete

:fail
echo Linux setup returned %RC%. Review the messages above.

:incomplete
echo MathBridge setup is not complete yet. No successful installation is being reported.
pause
exit /b 1
