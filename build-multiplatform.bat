@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"

if not exist "CMakeLists.txt" (
  echo ERROR: Place this file in the SOH-EXTREME repository root.
  pause
  exit /b 1
)

echo.
echo =======================================
echo SOH-EXTREME multi-platform build launcher
echo =======================================
echo [1] Windows x64 - existing build.cmd
echo [2] Linux x64 - WSL2 Ubuntu
echo [3] macOS - remote Mac via SSH
echo [Q] Quit
echo.
choice /C 123Q /N /M "Select platform: "
if errorlevel 4 exit /b 0
if errorlevel 3 goto mac
if errorlevel 2 goto linux
if errorlevel 1 goto windows
exit /b 1

:windows
if not exist "build.cmd" (
  echo ERROR: Existing build.cmd is missing.
  goto fail
)
call "%~dp0build.cmd"
if errorlevel 1 goto fail
goto success

:linux
where wsl.exe >nul 2>nul
if errorlevel 1 (
  echo ERROR: WSL2 is not installed. Run: wsl --install -d Ubuntu
  goto fail
)
wsl.exe --status >nul 2>nul
if errorlevel 1 (
  echo ERROR: WSL2 does not appear to be configured.
  goto fail
)
set "LINUX_PATH="
for /f "usebackq delims=" %%P in (`wsl.exe wslpath -a "%CD%"`) do set "LINUX_PATH=%%P"
if not defined LINUX_PATH (
  echo ERROR: Could not translate the repository path into WSL.
  goto fail
)
wsl.exe bash "%LINUX_PATH%/tools/build-unix.sh" linux
if errorlevel 1 goto fail
goto success

:mac
echo.
echo This requires a Mac with SSH enabled and a checkout of this repository.
echo The Mac must have Xcode command line tools, CMake and Ninja installed.
set /p "MAC_HOST=Mac SSH destination (example: user@mac.local): "
if not defined MAC_HOST goto fail
set /p "MAC_PATH=Absolute repository directory on the Mac: "
if not defined MAC_PATH goto fail
echo.
echo Building on Mac. Files are NOT automatically synced from this Windows checkout.
ssh "%MAC_HOST%" "cd '%MAC_PATH%' && bash tools/build-unix.sh macos"
if errorlevel 1 goto fail
echo macOS binaries remain on the Mac under artifacts/macos/.
goto success

:success
echo.
echo Build command finished successfully.
pause
exit /b 0

:fail
echo.
echo Build failed. Read the first error above.
pause
exit /b 1
