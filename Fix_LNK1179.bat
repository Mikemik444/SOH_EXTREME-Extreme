@echo off
setlocal EnableExtensions DisableDelayedExpansion

rem Run from the project root (E:\test\bb\). No gameplay code is modified.
set "ROOT=%~dp0"
set "PLAYER=%ROOT%src\overlays\actors\ovl_player_actor\z_player.c"
set "DUPLICATE=%ROOT%src\src\overlays\actors\ovl_player_actor\z_player.c"
set "BUILD=%ROOT%build-vs"

if not exist "%PLAYER%" (
    echo ERROR: Canonical z_player.c not found at:
    echo "%PLAYER%"
    exit /b 1
)

if exist "%DUPLICATE%" (
    rem Never delete the extra file unless its contents are exactly identical.
    fc /b "%PLAYER%" "%DUPLICATE%" >nul 2>&1
    if errorlevel 1 (
        echo ERROR: The two z_player.c files differ.
        echo No files were deleted. Keep both and review manually.
        exit /b 1
    )
    echo Removing duplicate src\src\...\z_player.c ...
    del /f /q "%DUPLICATE%"
    if exist "%DUPLICATE%" (
        echo ERROR: Could not delete duplicate file.
        exit /b 1
    )
    rem Remove empty accidental directories only; never delete populated directories.
    rd "%ROOT%src\src\overlays\actors\ovl_player_actor" 2>nul
    rd "%ROOT%src\src\overlays\actors" 2>nul
    rd "%ROOT%src\src\overlays" 2>nul
    rd "%ROOT%src\src" 2>nul
) else (
    echo No duplicate player source found; continuing with object cleanup.
)

if exist "%BUILD%" (
    echo Removing stale z_player.c.obj object files ...
    for /r "%BUILD%" %%F in (z_player.c.obj) do (
        if exist "%%~fF" (
            echo   %%~fF
            del /f /q "%%~fF"
        )
    )
)

rem Reconfigure the existing CMake build to forget the duplicate source path.
if exist "%ROOT%CMakeLists.txt" if exist "%BUILD%\CMakeCache.txt" (
    where cmake >nul 2>&1
    if not errorlevel 1 (
        echo Reconfiguring existing Visual Studio build ...
        cmake -S "%ROOT%." -B "%BUILD%"
        if errorlevel 1 (
            echo ERROR: CMake reconfigure failed. Build was not started.
            exit /b 1
        )
    )
)

if not exist "%ROOT%build.bat" (
    echo Cleanup completed. Run your usual build script from the project root.
    exit /b 0
)

echo Running build.bat ...
call "%ROOT%build.bat"
exit /b %ERRORLEVEL%
