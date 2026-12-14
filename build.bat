@echo off
setlocal
title DNS Changer - Build

echo ==========================================
echo        DNS Changer EXE Builder
echo ==========================================
echo.

where py >nul 2>nul
if %errorlevel%==0 (
    set PY=py
) else (
    set PY=python
)

echo [1/3] Installing/updating PyInstaller...
%PY% -m pip install --upgrade pyinstaller
if errorlevel 1 (
    echo.
    echo ERROR: Could not install PyInstaller.
    pause
    exit /b 1
)

echo.
echo [2/3] Building DNS-Changer.exe...
%PY% -m PyInstaller --noconfirm --clean --onefile --windowed --name DNS-Changer dns_changer.py
if errorlevel 1 (
    echo.
    echo ERROR: Build failed.
    pause
    exit /b 1
)

echo.
echo [3/3] Done!
echo.
echo Your EXE is here:
echo %cd%\dist\DNS-Changer.exe
echo.
pause
