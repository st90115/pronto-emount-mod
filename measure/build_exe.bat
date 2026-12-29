@echo off
rem Windows: needs Python 3.10+ . Builds dist\PRONTO_Measure.exe (single file)
rem Built in the TEMP folder first and copied here at the end: a virus scanner or a sync program
rem can hold the new exe for a moment ("Permission denied").  Tries up to 3 times.
setlocal
cd /d "%~dp0"
set "SRC=%~dp0measure_gui.py"
set "WORK=%TEMP%\PRONTO_Measure_build"
if exist dist\PRONTO_Measure.exe del /f /q dist\PRONTO_Measure.exe
if exist dist\PRONTO_Measure.exe goto inuse
if exist build rmdir /s /q build
if exist PRONTO_Measure.spec del /f /q PRONTO_Measure.spec
python -m pip install --upgrade pyinstaller numpy opencv-python-headless keystone-engine
set N=0

:again
set /a N+=1
echo.
echo === Build, attempt %N% of 3 ===
if exist "%WORK%" rmdir /s /q "%WORK%"
python -m PyInstaller --clean --noconfirm --onefile --noconsole --name PRONTO_Measure --paths "%~dp0.." --collect-all keystone --distpath "%WORK%\dist" --workpath "%WORK%\build" --specpath "%WORK%" "%SRC%"
if errorlevel 1 goto retry
if not exist "%WORK%\dist\PRONTO_Measure.exe" goto retry
if not exist dist mkdir dist
copy /y "%WORK%\dist\PRONTO_Measure.exe" "dist\PRONTO_Measure.exe"
if errorlevel 1 goto nocopy
rmdir /s /q "%WORK%"
echo.
echo OK: dist\PRONTO_Measure.exe
pause
exit /b 0

:retry
if %N% GEQ 3 goto failed
echo.
echo Build failed. Trying again in 15 seconds...
timeout /t 15 /nobreak >nul
goto again

:failed
echo.
echo FAILED: no exe was made. The program also runs without it:  python measure_gui.py
pause
exit /b 1

:nocopy
echo.
echo The exe is ready but could not be copied. It is here:
echo %WORK%\dist\PRONTO_Measure.exe
pause
exit /b 1

:inuse
echo dist\PRONTO_Measure.exe is still in use. Close it and run again.
pause
exit /b 1
