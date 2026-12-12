"""FaturaKalkan'ı http://127.0.0.1:5000 adresinde başlatır."""
import sys
import threading
import webbrowser

from app import create_app

HOST, PORT = "127.0.0.1", 5000

app = create_app()

if __name__ == "__main__":
    if "--no-browser" not in sys.argv:
        threading.Timer(1.5, lambda: webbrowser.open(f"http://{HOST}:{PORT}")).start()
    print(f"FaturaKalkan çalışıyor: http://{HOST}:{PORT}  (durdurmak için Ctrl+C)")
    app.run(host=HOST, port=PORT, debug=False)
