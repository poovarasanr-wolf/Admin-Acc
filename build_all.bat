@echo off
setlocal
cd /d "%~dp0"
echo ============================================================
echo   Building Admin-Acc v1.0.0 - Console and Optional Installer
echo ============================================================

python -m pip install -r requirements.txt --disable-pip-version-check
if %errorlevel% neq 0 (
    echo [ERROR] Dependency installation failed.
    pause
    exit /b 1
)

python tools\check_zero_trace.py
if %errorlevel% neq 0 (
    echo [ERROR] Brand verification failed. Build aborted.
    pause
    exit /b 1
)

if exist "build" rmdir /s /q "build"
if exist "dist" rmdir /s /q "dist"
if exist "Output" rmdir /s /q "Output"

pyinstaller --noconfirm --clean --onefile --windowed --uac-admin ^
    --name "Admin-Acc" ^
    --icon "src\admin_acc\resources\images\admin-acc.ico" ^
    --version-file "packaging\version_info.txt" ^
    --add-data "config\admin-acc.json;config" ^
    --add-data "config\config.json;config" ^
    --add-data "src\admin_acc\resources;admin_acc\resources" ^
    --hidden-import customtkinter ^
    --paths "src" ^
    "src\admin_acc\__main__.py"
if %errorlevel% neq 0 (
    echo [ERROR] Application build failed.
    pause
    exit /b 1
)

set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles(x86)%\Inno Setup 7\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 7\ISCC.exe"

if defined ISCC (
    "%ISCC%" "packaging\Admin-Acc.iss"
    echo Standalone EXE : dist\Admin-Acc.exe
    echo Setup EXE      : Output\Admin-Acc_1.0.0_Setup.exe
) else (
    echo Standalone EXE : dist\Admin-Acc.exe
    echo [INFO] Inno Setup not found; installer step skipped.
)
echo ============================================================
pause
