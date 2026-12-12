#!/usr/bin/env bash
# FaturaKalkan - tek komutla kurulum ve calistirma (macOS / Linux)
set -e
cd "$(dirname "$0")"

PY=""
for cand in python3 python; do
  if command -v "$cand" >/dev/null 2>&1 && "$cand" -c "import sys; sys.exit(0 if sys.version_info >= (3,12) else 1)" 2>/dev/null; then
    PY="$cand"; break
  fi
done
if [ -z "$PY" ]; then
  echo "[HATA] Python 3.12 veya daha yeni bir surum bulunamadi."
  echo "macOS: brew install python@3.12  |  Ubuntu/Debian: sudo apt install python3 python3-venv"
  exit 1
fi

VPY=".venv/bin/python"
if [ ! -f ".venv/.kurulum_tamam" ]; then
  echo "[1/4] Sanal ortam olusturuluyor..."
  [ -x "$VPY" ] || "$PY" -m venv .venv
  "$VPY" -m pip install --upgrade pip >/dev/null
  echo "[2/4] Paketler yukleniyor (ilk seferde birkac dakika surebilir)..."
  "$VPY" -m pip install -r requirements.txt
  echo ok > .venv/.kurulum_tamam
fi

if [ ! -f "models/fraud_model.joblib" ]; then
  echo "[3/4] Sentetik veri uretiliyor ve model egitiliyor..."
  "$VPY" -m ml.generate_data --seed 42
  "$VPY" -m ml.train
  "$VPY" -m ml.evaluate
fi

if [ ! -f "instance/faturakalkan.db" ]; then
  echo "[4/4] Anahtarlar, veritabani ve demo veriler olusturuluyor..."
  "$VPY" -m scripts.demo_verisi
fi

echo "FaturaKalkan baslatiliyor: http://127.0.0.1:5000  (durdurmak icin Ctrl+C)"
exec "$VPY" run.py
