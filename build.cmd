@echo off
setlocal EnableExtensions
cd /d "%~dp0"

cmake --build build-vs --config Release --target soh --parallel 4 -- /p:PreferredToolArchitecture=x64

copy /Y "%CD%\build-vs\soh\soh.o2r" "%CD%\x64\Release\soh.o2r" >nul
if errorlevel 1 goto :fail


:fail
echo.
echo ============================================================
echo BUILD FAILED - scroll up to the FIRST error.
echo ============================================================
exit /b 1
