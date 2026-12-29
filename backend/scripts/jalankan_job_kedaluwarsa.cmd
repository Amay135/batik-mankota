@echo off
setlocal
set "BACKEND=%~dp0.."
set "LOG=%BACKEND%\logs\expiry.log"
set "PYTHON=%~1"
if "%PYTHON%"=="" set "PYTHON=python"

if not exist "%BACKEND%\logs" mkdir "%BACKEND%\logs"
if not exist "%PYTHON%" (
  echo Python tidak ditemukan: %PYTHON%>>"%LOG%"
  exit /b 1
)

rem Rotasi sederhana: simpan satu berkas lama (~5 MB) agar log tidak tumbuh tanpa batas.
if exist "%LOG%" (
  for %%F in ("%LOG%") do if %%~zF GTR 5242880 move /Y "%LOG%" "%LOG%.1" >nul
)

cd /d "%BACKEND%"
"%PYTHON%" manage.py batalkan_pesanan_kedaluwarsa >>"%LOG%" 2>&1
exit /b %ERRORLEVEL%
