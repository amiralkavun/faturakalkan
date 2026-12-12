"""FaturaKalkan'ı http://127.0.0.1:5000 adresinde başlatır.

Tarayıcının otomatik açılmasını istemiyorsanız:  python run.py --no-browser
(veya FATURAKALKAN_NO_BROWSER=1 ortam değişkeni)
"""
import os
import sys
import threading
import webbrowser

from app import create_app

HOST, PORT = "127.0.0.1", 5000

app = create_app()

if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if "--no-browser" not in sys.argv and os.environ.get("FATURAKALKAN_NO_BROWSER") != "1":
        threading.Timer(1.5, lambda: webbrowser.open(f"http://{HOST}:{PORT}")).start()
    print(f"FaturaKalkan çalışıyor: http://{HOST}:{PORT}  (durdurmak için Ctrl+C)")
    app.run(host=HOST, port=PORT, debug=False)
