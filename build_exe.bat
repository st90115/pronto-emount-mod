@echo off
rem Windows: needs Python 3.10+ . Builds PRONTO_Editor.exe (single file)
rem Close any running PRONTO_Editor.exe first.
cd /d "%~dp0"
if exist build rmdir /s /q build
if exist dist\PRONTO_Editor.exe del /f /q dist\PRONTO_Editor.exe
if exist dist\PRONTO_Editor.exe (
  echo dist\PRONTO_Editor.exe is still in use. Close it and run again.
  pause
  exit /b 1
)
if exist PRONTO_Editor.spec del /f /q PRONTO_Editor.spec
python -m pip install --upgrade pyinstaller keystone-engine
python -m PyInstaller --clean --onefile --noconsole --name PRONTO_Editor --collect-all keystone pronto_gui.py
echo.
echo Done: dist\PRONTO_Editor.exe
pause
