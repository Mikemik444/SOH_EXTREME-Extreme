@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
if errorlevel 1 (
    echo ERROR: Could not enter the SOH_EXTREME repository folder.
    call :report_failure
    exit /b 1
)

echo ============================================================
echo SOH_EXTREME - Windows Release Build - APCpp identity-safe
echo ============================================================
echo.

where cmake >nul 2>&1
if errorlevel 1 (
    echo ERROR: CMake was not found in PATH.
    call :report_failure
    exit /b 1
)
if not exist "CMakeLists.txt" (
    echo ERROR: Run this build.bat from the SOH_EXTREME repository root.
    call :report_failure
    exit /b 1
)
if not exist "build-vs\CMakeCache.txt" (
    echo ERROR: Existing build-vs configuration was not found.
    echo Configure the Visual Studio 2022 x64 build directory first.
    call :report_failure
    exit /b 1
)

rem Verify that both extracted replacement files reached the right directory.
rem This guard prevents the old APCpp identity check from failing after a long
rem dependency configure because the replacement CMake script was misplaced.
if not exist "Cmake\SohExtremeAPCppIdentity.cmake" (
    echo ERROR: Missing Cmake\SohExtremeAPCppIdentity.cmake.
    echo Extract the complete replacement ZIP into this repository root.
    call :report_failure
    exit /b 1
)
findstr /C:"set(upstream_game" "Cmake\SohExtremeAPCppIdentity.cmake" >nul 2>&1
if errorlevel 1 (
    echo ERROR: The APCpp identity guard is still the old version.
    echo Replace Cmake\SohExtremeAPCppIdentity.cmake from the ZIP.
    call :report_failure
    exit /b 1
)

rem SOH_EXTREME modifies the fetched APCpp source during CMake configuration.
rem Git's later update would stash these modifications, and upstream main can
rem conflict with the generated patches and .soh-extreme-*.lock files.
rem Preserve the old fetched cache once; never touch the primary Git checkout.
set "SOH_APCPP_MARKER=build-vs\.soh_apcpp_cache_recovered_v1"
if not exist "%SOH_APCPP_MARKER%" (
    echo One-time APCpp FetchContent recovery...
    call :backup_apcpp
    if errorlevel 1 (
        call :report_failure
        exit /b 1
    )
    > "%SOH_APCPP_MARKER%" echo APCpp cache recovery completed. Upstream updates disabled for this build cache.
    if errorlevel 1 (
        echo ERROR: Could not write the APCpp cache recovery marker.
        call :report_failure
        exit /b 1
    )
)

echo.
echo Configuring Windows x64 Release with APCpp upstream updates disabled...
cmake -S . -B "build-vs" -DFETCHCONTENT_UPDATES_DISCONNECTED_APCPP:BOOL=ON
if errorlevel 1 (
    echo ERROR: CMake configuration failed; no compilation was attempted.
    call :report_failure
    exit /b 1
)

rem /FS protects against cl.exe concurrent writes to the same compiler PDB.
set "CL=%CL% /FS"
echo.
echo Building soh Release with MSBuild project parallelism 2 and /FS...
cmake --build "build-vs" --config Release --target soh --parallel 2 -- /p:PreferredToolArchitecture=x64
if errorlevel 1 (
    echo ERROR: MSBuild compilation or linking failed.
    call :report_failure
    exit /b 1
)

rem Only report success after CMake configuration and the build both succeeded.
rem Also verify that the executable exists; a stale executable on its own is
rem never considered success when one of the above commands failed.
set "SOH_EXE="
if exist "x64\Release\soh.exe" set "SOH_EXE=x64\Release\soh.exe"
if not defined SOH_EXE if exist "build-vs\soh\Release\soh.exe" set "SOH_EXE=build-vs\soh\Release\soh.exe"
if not defined SOH_EXE if exist "build-vs\Release\soh.exe" set "SOH_EXE=build-vs\Release\soh.exe"
if not defined SOH_EXE (
    echo ERROR: No soh.exe was found after the build completed.
    call :report_failure
    exit /b 1
)

if /I "%SOH_EXE%"=="x64\Release\soh.exe" (
    if exist "build-vs\soh\soh.o2r" (
        copy /Y "build-vs\soh\soh.o2r" "x64\Release\soh.o2r" >nul
        if errorlevel 1 (
            echo ERROR: Could not copy soh.o2r into x64\Release.
            call :report_failure
            exit /b 1
        )
    ) else (
        if not exist "x64\Release\soh.o2r" (
            echo WARNING: soh.o2r was not found; game assets may need generation.
        )
    )
)

echo.
echo ============================================================
echo BUILD SUCCEEDED - %SOH_EXE%
echo ============================================================
exit /b 0

:backup_apcpp
if not exist "build-vs\_deps" mkdir "build-vs\_deps"
if errorlevel 1 (
    echo ERROR: Cannot create build-vs\_deps.
    exit /b 1
)
set "SOH_APCPP_BACKUP="
for /L %%N in (1,1,99) do if not defined SOH_APCPP_BACKUP if not exist "build-vs\_deps\apcpp-conflict-backup-%%N" set "SOH_APCPP_BACKUP=build-vs\_deps\apcpp-conflict-backup-%%N"
if not defined SOH_APCPP_BACKUP (
    echo ERROR: No available APCpp backup folder number remains.
    exit /b 1
)
mkdir "%SOH_APCPP_BACKUP%"
if errorlevel 1 (
    echo ERROR: Could not create APCpp backup folder.
    exit /b 1
)
for %%D in (apcpp-src apcpp-subbuild apcpp-build) do (
    if exist "build-vs\_deps\%%D" (
        echo Backing up APCpp %%D to "%SOH_APCPP_BACKUP%"...
        move "build-vs\_deps\%%D" "%SOH_APCPP_BACKUP%\%%D" >nul
        if errorlevel 1 (
            echo ERROR: Could not back up %%D. Close open compiler or CMake processes.
            exit /b 1
        )
    )
)
echo Original APCpp cache and any conflict stashes saved under:
echo     %SOH_APCPP_BACKUP%
exit /b 0

:report_failure
echo.
echo ============================================================
echo BUILD FAILED - see the FIRST error above.
echo ============================================================
exit /b 0
