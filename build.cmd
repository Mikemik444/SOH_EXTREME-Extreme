@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || goto :fail

echo ============================================================
echo SOH_EXTREME - Windows Release Build
echo ============================================================
echo.

where cmake >nul 2>&1
if errorlevel 1 (
    echo ERROR: CMake is not available in PATH.
    goto :fail
)

if not exist "CMakeLists.txt" (
    echo ERROR: Place build.bat in the SOH_EXTREME repository root.
    goto :fail
)

if not exist "build-vs\CMakeCache.txt" (
    echo ERROR: build-vs has not been configured.
    echo Configure this existing project with CMake before building.
    echo No files have been deleted or overwritten.
    goto :fail
)

rem /FS serializes compiler access to shared PDB files (prevents C1041).
rem This is inherited by cl.exe; it does not edit CMake-generated files.
set "CL=%CL% /FS"

echo Building target soh - Release - x64 preferred tools.
echo Compiler PDB synchronization: /FS
echo MSBuild parallel project jobs: 2
 echo.
cmake --build "build-vs" --config Release --target soh --parallel 2 -- /p:PreferredToolArchitecture=x64
if errorlevel 1 goto :fail

rem Do not assume one particular CMake output directory layout.
set "SOH_EXE="
if exist "x64\Release\soh.exe" set "SOH_EXE=x64\Release\soh.exe"
if not defined SOH_EXE if exist "build-vs\soh\Release\soh.exe" set "SOH_EXE=build-vs\soh\Release\soh.exe"
if not defined SOH_EXE if exist "build-vs\Release\soh.exe" set "SOH_EXE=build-vs\Release\soh.exe"

if not defined SOH_EXE (
    echo ERROR: The build reported success, but soh.exe was not found at an expected path.
    echo Check the CMake target's actual RUNTIME_OUTPUT_DIRECTORY.
    goto :fail
)

rem Preserve existing O2R packaging behavior without failing on absent optional assets.
if /I "%SOH_EXE%"=="x64\Release\soh.exe" (
    if exist "build-vs\soh\soh.o2r" (
        copy /Y "build-vs\soh\soh.o2r" "x64\Release\soh.o2r" >nul
        if errorlevel 1 (
            echo ERROR: Could not copy soh.o2r into x64\Release.
            goto :fail
        )
    ) else (
        if not exist "x64\Release\soh.o2r" (
            echo WARNING: soh.o2r not found; game assets may need generation.
        )
    )
)

echo.
echo ============================================================
echo BUILD SUCCEEDED - %SOH_EXE%
echo ============================================================
exit /b 0

:fail
echo.
echo ============================================================
echo BUILD FAILED - see the error above.
echo ============================================================
exit /b 1
