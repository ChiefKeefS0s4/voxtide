@echo off
rem Builds dist\Voxtide.exe and dist\Voxtide-Setup.exe. Needs Python and: pip install -r requirements.txt
cd /d "%~dp0"
python tools\check.py || exit /b 1
python -m PyInstaller --noconfirm --clean --log-level WARN voxtide.spec || exit /b 1
copy /y "dist\Voxtide.exe" "dist\Voxtide-Setup.exe" >nul
echo Done: dist\Voxtide.exe and dist\Voxtide-Setup.exe
