"""Rapor için ekran görüntülerini Playwright ile otomatik alır (sadece geliştirme aracı).

Geçici bir veritabanına demo verisi yüklenir, birkaç saldırı denemesi yapılır (admin sayfaları dolu görünsün),
uygulama 127.0.0.1:5055'te başlatılır ve sayfalar docs/ekran_goruntuleri/ altına kaydedilir.

Gereksinim:  pip install -r requirements-dev.txt && python -m playwright install chromium
Kullanım:    python -m scripts.ekran_goruntuleri
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from app import create_app
from app.config import BASE_DIR
from app.extensions import db
from app.models import Alert, AuditLog, Invoice, User
from scripts.demo_verisi import ACCOUNTS, seed

OUT = BASE_DIR / "docs" / "ekran_goruntuleri"
PORT = 5055
BASE = f"http://127.0.0.1:{PORT}"
PASSWORDS = {name: password for name, _, password, _ in ACCOUNTS}

# (dosya adı, açıklama) — README ve rapor materyallerinde kullanılır
CAPTIONS: list[tuple[str, str]] = []


def _simulate_attacks(app) -> None:
    """Admin güvenlik izleme sayfası için birkaç saldırı denemesi (farklı IP'lerden)."""
    client = app.test_client()
    for i in range(6):
        client.post("/login", data={"username": "demo2", "password": f"Yanlis{i}Parola"},
                    environ_base={"REMOTE_ADDR": "203.0.113.45"})
    for name in ["ali", "veli", "ayse", "fatma", "admin", "mehmet"]:
        client.post("/login", data={"username": name, "password": "123456Aa"},
                    environ_base={"REMOTE_ADDR": "198.51.100.77"})
    client.post("/login", data={"username": "demo", "password": PASSWORDS["demo"]},
                environ_base={"REMOTE_ADDR": "192.0.2.15", "HTTP_USER_AGENT": "Mozilla/5.0 (Android 14)"})


class Shooter:
    def __init__(self, page):
        self.page = page

    def shot(self, name: str, caption: str, full_page: bool = True) -> None:
        self.page.wait_for_load_state("networkidle")
        self.page.wait_for_timeout(400)  # Chart.js animasyonu
        self.page.screenshot(path=str(OUT / f"{name}.png"), full_page=full_page)
        CAPTIONS.append((f"{name}.png", caption))
        print(f"  {name}.png")

    def login(self, username: str, password: str | None = None) -> None:
        self.page.goto(f"{BASE}/login")
        self.page.fill("#username", username)
        self.page.fill("#password", password or PASSWORDS[username])
        self.page.click("#submit")

    def logout(self) -> None:
        self.page.context.clear_cookies()


def capture(app) -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={"width": 1366, "height": 860}, locale="tr-TR")
        page = context.new_page()
        s = Shooter(page)

        page.goto(f"{BASE}/login")
        s.shot("01_giris", "Giriş ekranı", full_page=False)
        s.login("demo", "YanlisParola123")
        s.shot("02_hatali_giris", "Hatalı girişte genel hata mesajı (kullanıcı adının var olup olmadığı sızdırılmaz)",
               full_page=False)

        page.goto(f"{BASE}/register")
        page.fill("#username", "yeni_kullanici")
        page.fill("#email", "yeni@ornek.com")
        page.fill("#password", "Password2026")
        page.fill("#confirm", "Password2026")
        page.click("#submit")
        s.shot("03_kayit_parola_politikasi", "Kayıt: yaygın parola kökü içeren parola reddedilir (G1)", full_page=False)

        s.login("demo")
        s.shot("04_panel", "Panel: aylık gelir-gider, 12 aylık grafik, kategori dağılımı, yaklaşan/gecikmiş faturalar, "
                           "açık uyarılar")
        page.goto(f"{BASE}/invoices/")
        s.shot("05_faturalar", "Faturalar: filtreler, durum ve risk rozetleri, türe göre 12 aylık grafik")
        with app.app_context():
            demo_id = User.query.filter_by(username="demo").one().id
            with_attachment = Invoice.query.filter(Invoice.user_id == demo_id,
                                                   Invoice.attachment_path.isnot(None)).first().id
        page.goto(f"{BASE}/invoices/{with_attachment}")
        s.shot("06_fatura_detay", "Fatura detayı: maskelenmiş (şifreli saklanan) abone no, şifreli ek, risk skoru",
               full_page=False)

        page.goto(f"{BASE}/invoices/new")
        page.fill("#provider", "Test Sağlayıcı")
        page.fill("#amount", "450,00")
        page.fill("#period", "2026-11")
        page.fill("#due_date", "2026-12-30")
        page.fill("#notes", "<script>alert('xss')</script>")
        page.set_input_files("#attachment", files=[{"name": "fatura.pdf", "mimeType": "application/pdf",
                                                    "buffer": b"MZ\x90\x00" + b"\x00" * 64}])
        page.click("#submit")
        s.shot("07_zararli_dosya_reddi", "Uzantısı .pdf yapılmış .exe dosyası, dosya imzası kontrolüyle reddedilir (G10)")

        page.set_input_files("#attachment", files=[])
        page.click("#submit")
        s.shot("08_xss_kacislandi", "Fatura notuna yazılan <script> etiketi metin olarak gösterilir (G8)",
               full_page=False)

        page.goto(f"{BASE}/transactions/")
        s.shot("09_islemler", "İşlemler: riskli işlemler kırmızı satır ve rozetle")
        page.goto(f"{BASE}/transactions/import")
        s.shot("10_csv_ice_aktar", "CSV içe aktarma ve biçim açıklaması", full_page=False)
        page.goto(f"{BASE}/analysis")
        s.shot("11_analiz", "Analiz: aylık özet, kategori karşılaştırması, en çok harcama yapılan işyerleri")
        page.goto(f"{BASE}/reports")
        s.shot("12_raporlar", "Raporlar: seçilen ay için CSV dışa aktarma", full_page=False)
        page.goto(f"{BASE}/alerts/")
        s.shot("13_uyarilar", "Uyarılar listesi (açık uyarılar)")
        with app.app_context():
            alert = (Alert.query.filter_by(user_id=demo_id, status="open", alert_type="suspicious_transaction")
                     .order_by(Alert.id.desc()).all())
            alert = next(a for a in alert if json.loads(a.reasons).get("rule_codes"))
            invoice_alert = Alert.query.filter_by(user_id=demo_id, alert_type="abnormal_invoice").first()
        page.goto(f"{BASE}/alerts/{alert.id}")
        s.shot("14_uyari_detay", "Uyarı detayı: tetiklenen kurallar, model olasılığı, en etkili özellikler, "
                                 "geri bildirim düğmeleri")
        page.goto(f"{BASE}/alerts/{invoice_alert.id}")
        s.shot("15_anormal_fatura", "Anormal fatura uyarısı", full_page=False)

        page.goto(f"{BASE}/security")
        page.click("text=2FA kurulumunu başlat")
        s.shot("16_2fa_kurulum", "Güvenlik ayarları: 2FA kurulumu (QR kod), parola değiştirme, son 10 giriş")

        with app.app_context():
            other = Invoice.query.filter_by(user_id=demo_id).first().id
        s.logout()
        s.login("demo2")
        page.goto(f"{BASE}/invoices/{other}")
        s.shot("17_idor_404", "IDOR denemesi: demo2, demo'nun faturasını açamaz → 404 (G9)", full_page=False)
        page.goto(f"{BASE}/admin/users")
        s.shot("18_yetkisiz_403", "Admin olmayan kullanıcı admin sayfasında → 403 (G9, G14)", full_page=False)

        s.logout()
        s.login("admin")
        page.goto(f"{BASE}/admin/users")
        s.shot("19_admin_kullanicilar", "Admin: kullanıcılar, rol değiştirme, kilitle/aç")
        page.goto(f"{BASE}/admin/security")
        s.shot("20_admin_guvenlik_izleme", "Admin: giriş denemeleri, engelli IP'ler, kilitli hesaplar, saldırı uyarıları")
        page.goto(f"{BASE}/admin/audit")
        page.click("text=Bütünlüğü doğrula")
        s.shot("21_denetim_kaydi_saglam", "Denetim kaydı: hash zinciri doğrulandı", full_page=False)
        with app.app_context():
            entry = AuditLog.query.order_by(AuditLog.id).offset(5).first()
            entry.details = json.dumps({"username": "kayit-elle-degistirildi"})
            db.session.commit()
        page.goto(f"{BASE}/admin/audit")
        page.click("text=Bütünlüğü doğrula")
        s.shot("22_denetim_kaydi_bozuk", "Veritabanında bir kayıt elle değiştirildiğinde zincirin bozulduğu kayıt bulunur "
                                         "(G13)", full_page=False)
        page.goto(f"{BASE}/admin/model")
        s.shot("23_admin_model", "Admin: aktif model, test metrikleri, ROC eğrisi ve canlı istatistikler")
        browser.close()


def write_index() -> None:
    lines = ["# Ekran Görüntüleri", "", "`python -m scripts.ekran_goruntuleri` ile otomatik üretilir.", "",
             "| Dosya | Açıklama |", "|---|---|"]
    lines += [f"| [{name}]({name}) | {caption} |" for name, caption in CAPTIONS]
    (OUT / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    workdir = Path(tempfile.mkdtemp(prefix="faturakalkan_shots_"))
    app = create_app(instance_dir=workdir / "instance")
    seed(app)
    _simulate_attacks(app)
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.png"):
        old.unlink()
    server = make_server("127.0.0.1", PORT, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        capture(app)
        write_index()
    finally:
        server.shutdown()
        with app.app_context():
            db.session.remove()
            db.engine.dispose()
        shutil.rmtree(workdir, ignore_errors=True)
    print(f"{len(CAPTIONS)} ekran görüntüsü: {OUT}")


if __name__ == "__main__":
    main()
