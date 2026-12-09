@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"

echo.
echo ============================================================
echo   SOH-EXTREME Linux Builder - Ubuntu WSL2
echo ============================================================
echo.

if not exist "CMakeLists.txt" goto missing_repo
if not exist "BUILD_LINUX_WSL.sh" goto missing_helper
where wsl.exe >nul 2>nul
if errorlevel 1 goto missing_wsl

echo Checking whether Ubuntu can actually execute Linux programs...
wsl.exe -d Ubuntu --exec uname -s >nul
if errorlevel 1 goto ubuntu_failed

set "LINUX_SOURCE="
for /f "usebackq delims=" %%P in (`wsl.exe -d Ubuntu --exec wslpath -a -u "%CD%" 2^>nul`) do set "LINUX_SOURCE=%%P"
if not defined LINUX_SOURCE goto bad_path

echo Windows repository: %CD%
echo WSL repository:     %LINUX_SOURCE%
echo Linux checkout:    ~/SOH_EXTREME-Extreme-buildcopy

echo.
echo Launching separate Bash script without nested shell quotes...
wsl.exe -d Ubuntu --exec bash "%LINUX_SOURCE%/BUILD_LINUX_WSL.sh" "%LINUX_SOURCE%"
if errorlevel 1 goto build_failed

echo.
echo ============================================================
echo Linux build FINISHED successfully.
echo Open the Ubuntu files via Windows Explorer:
echo   \wsl.localhost\Ubuntu\home\
echo and navigate to SOH_EXTREME-Extreme-buildcopy\artifacts\linux

echo ============================================================
pause
exit /b 0

:missing_repo
echo ERROR: Place this CMD in the SOH-EXTREME repository root,
echo the folder containing CMakeLists.txt.
goto fail
:missing_helper
echo ERROR: BUILD_LINUX_WSL.sh must be next to this CMD.
goto fail
:missing_wsl
echo ERROR: wsl.exe is unavailable. Enable WSL2 and install Ubuntu.
goto fail
:ubuntu_failed
echo ERROR: Ubuntu cannot run a Linux process in WSL.
echo Test using: wsl.exe -d Ubuntu --exec uname -s
echo If Ubuntu is WSL1, switch to WSL2:
echo   wsl.exe --list --verbose
echo   wsl.exe --set-version Ubuntu 2
echo Note: the WSL1 warning from --status alone is NOT this failure.
goto fail
:bad_path
echo ERROR: Could not map the Windows source directory to a WSL path.
echo Test manually: wsl.exe -d Ubuntu --exec wslpath -a -u "%CD%"
goto fail
:build_failed
echo ERROR: A Linux command or build failed. Read the FIRST error above.
goto fail
:fail
echo.
pause
exit /b 1
