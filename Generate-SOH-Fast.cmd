@echo off
setlocal
rem Use the installed player files and output directory. Keep the item list and skip the detailed walkthrough.
if not exist "%ProgramData%\Archipelago\ArchipelagoGenerate.exe" (
  echo ArchipelagoGenerate.exe was not found in the standard ProgramData folder.
  pause
  exit /b 1
)
pushd "%ProgramData%\Archipelago" || exit /b 1
"%ProgramData%\Archipelago\ArchipelagoGenerate.exe" --spoiler 1
set "result=%errorlevel%"
popd
if not "%result%"=="0" echo Generation failed with exit code %result%.
pause
exit /b %result%
