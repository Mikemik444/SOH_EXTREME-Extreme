@echo off
setlocal EnableExtensions
cd /d "%~dp0" || goto :fail

where cmake >nul 2>&1
if errorlevel 1 (
    echo ERROR: CMake was not found in PATH.
    goto :fail
)

if not exist "build-vs\CMakeCache.txt" (
    echo ERROR: The build-vs folder has not been configured by CMake.
    goto :fail
)

echo Building SOH Release...
cmake --build "build-vs" --config Release --target soh --parallel 4 -- /p:PreferredToolArchitecture=x64
if errorlevel 1 goto :fail

if not exist "x64\Release\soh.exe" (
    echo ERROR: CMake reported success but x64\Release\soh.exe was not found.
    goto :fail
)

if exist "build-vs\soh\soh.o2r" (
    copy /Y "build-vs\soh\soh.o2r" "x64\Release\soh.o2r" >nul
    if errorlevel 1 (
        echo ERROR: Could not copy soh.o2r into x64\Release.
        goto :fail
    )
) else (
    if not exist "x64\Release\soh.o2r" (
        echo WARNING: soh.o2r was not found in build-vs\soh or x64\Release.
        echo The executable built, but game assets may still need to be generated.
    )
)

echo.
echo ============================================================
echo BUILD SUCCEEDED - x64\Release\soh.exe
 echo ============================================================
exit /b 0

:fail
echo.
echo ============================================================
echo BUILD FAILED - see the error above.
echo ============================================================
exit /b 1
