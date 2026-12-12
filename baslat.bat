@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title FaturaKalkan

rem ---- 1) Python 3.12+ kontrolu ----
set "PY="
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3,12) else 1)" >nul 2>nul && set "PY=py -3"
if not defined PY (
  python -c "import sys; sys.exit(0 if sys.version_info >= (3,12) else 1)" >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo.
  echo [HATA] Python 3.12 veya daha yeni bir surum bulunamadi.
  echo Lutfen https://www.python.org/downloads/ adresinden Python'u kurun.
  echo Kurulumda "Add python.exe to PATH" kutusunu isaretlemeyi unutmayin.
  echo.
  pause
  exit /b 1
)

set "VPY=.venv\Scripts\python.exe"

rem ---- 2) Sanal ortam ve paketler ----
if not exist ".venv\.kurulum_tamam" (
  echo [1/4] Sanal ortam olusturuluyor...
  if not exist "%VPY%" %PY% -m venv .venv || goto :hata
  "%VPY%" -m pip install --upgrade pip >nul
  echo [2/4] Paketler yukleniyor ^(ilk seferde birkac dakika surebilir^)...
  "%VPY%" -m pip install -r requirements.txt || goto :hata
  echo ok> ".venv\.kurulum_tamam"
)

rem ---- 3) Model (repoda yoksa egitilir) ----
if not exist "models\fraud_model.joblib" (
  echo [3/4] Sentetik veri uretiliyor ve model egitiliyor...
  "%VPY%" -m ml.generate_data --seed 42 || goto :hata
  "%VPY%" -m ml.train || goto :hata
  "%VPY%" -m ml.evaluate || goto :hata
)

rem ---- 4) Anahtarlar, veritabani ve demo verisi ----
if not exist "instance\faturakalkan.db" (
  echo [4/4] Anahtarlar, veritabani ve demo veriler olusturuluyor...
  "%VPY%" -m scripts.demo_verisi || goto :hata
)

rem ---- 5) Uygulamayi baslat (tarayici otomatik acilir) ----
echo.
echo FaturaKalkan baslatiliyor: http://127.0.0.1:5000
echo Durdurmak icin bu pencerede Ctrl+C'ye basin.
"%VPY%" run.py
goto :eof

:hata
echo.
echo [HATA] Kurulum sirasinda bir sorun olustu. Yukaridaki mesajlari kontrol edin.
pause
exit /b 1
