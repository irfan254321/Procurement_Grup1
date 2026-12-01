@echo off
setlocal
pushd "%~dp0"
if exist "electronics\.venv\Scripts\python.exe" (
  "electronics\.venv\Scripts\python.exe" "electronics\reset_demo_accounts.py"
) else (
  py -3.14 "electronics\reset_demo_accounts.py"
)
set "BIZ_RESET_EXIT=%ERRORLEVEL%"
if not "%BIZ_RESET_EXIT%"=="0" echo Reset belum berhasil. Pastikan Python 3.14 tersedia dan database dapat diakses.
popd
if not "%~1"=="--no-pause" pause
exit /b %BIZ_RESET_EXIT%
