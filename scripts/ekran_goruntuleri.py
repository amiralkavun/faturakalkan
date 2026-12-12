"""Sunum ve rapor için ekran görüntülerini Playwright ile otomatik alır (sadece geliştirme aracı).

Geçici bir instance klasöründe demo verisi (sahte kullanıcılar ve sahte veriler) oluşturulur, birkaç saldırı
denemesi simüle edilir (admin güvenlik sayfaları dolu görünsün), uygulama 127.0.0.1:5055'te başlatılır ve
sayfalar 1920x1080 çözünürlükte, tam sayfa olarak docs/ekran_goruntuleri/ altına kaydedilir.
Gerçek instance/ verisine dokunulmaz; geçici klasör iş bitince silinir.

Gizlilik: parola alanları tarayıcıda maskelenir, 2FA kurulum anahtarının metni bulanıklaştırılır,
e-posta adresleri yalnızca sahte "@faturakalkan.local" adresleridir.

Gereksinim:  pip install -r requirements-dev.txt && python -m playwright install chromium
Kullanım:    python -m scripts.ekran_goruntuleri
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import threading
from datetime import datetime, timedelta
from pathlib import Path

import pyotp
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from app import create_app
from app.config import BASE_DIR, REPORTS_DIR
from app.extensions import db
from app.models import Alert, AuditLog, Invoice, Transaction, User
from app.security.crypto import decrypt_str
from app.security.passwords import hash_password
from scripts.demo_verisi import ACCOUNTS, seed

OUT = BASE_DIR / "docs" / "ekran_goruntuleri"
PORT = 5055
BASE = f"http://127.0.0.1:{PORT}"
VIEWPORT = {"width": 1920, "height": 1080}
PASSWORDS = {name: password for name, _, password, _ in ACCOUNTS}

# (dosya adı, başlık, açıklama) — README'de kullanılır
CAPTIONS: list[tuple[str, str, str]] = []

FIGURES = [
    ("roc_curves.png", "ROC eğrileri (işlemler)",
     "Logistic Regression, Random Forest, Isolation Forest, kural motoru ve hibrit sistemin test setindeki ROC "
     "eğrileri. Sol üst köşeye yakın eğri daha iyi ayırma gücü demektir."),
    ("pr_curves.png", "Precision-Recall eğrileri (işlemler)",
     "Dengesiz veride ROC'tan daha bilgilendirici olan PR eğrileri; her modelin PR-AUC değeri lejantta."),
    ("confusion_matrix_hybrid.png", "Karışıklık matrisi — hibrit sistem",
     "Hibrit sistemin test setindeki doğru/yanlış pozitif ve negatif sayıları."),
    ("confusion_matrix_random_forest.png", "Karışıklık matrisi — Random Forest", "Ana modelin test sonuçları."),
    ("confusion_matrix_logistic_regression.png", "Karışıklık matrisi — Logistic Regression",
     "Yüksek recall, çok sayıda yanlış alarm."),
    ("confusion_matrix_isolation_forest.png", "Karışıklık matrisi — Isolation Forest",
     "Etiket kullanmayan anomali tespitinin sonuçları."),
    ("confusion_matrix_rules.png", "Karışıklık matrisi — kural motoru", "R1–R7 kurallarının tek başına sonuçları."),
    ("confusion_matrix_dummy.png", "Karışıklık matrisi — sahte model",
     "Her şeye \"normal\" diyen model: %97,3 accuracy ama sıfır tespit (accuracy tuzağı)."),
    ("feature_importance.png", "Özellik önemi",
     "Random Forest'a göre en etkili özellikler (önceki işlemden geçen süre, son 1 saatteki işlem sayısı vb.)."),
    ("threshold_vs_f1.png", "Eşik seçimi",
     "Validation (out-of-fold) olasılıklarında eşiğe göre F1; seçilen eşik işaretli."),
    ("data_distribution.png", "Veri dağılımı",
     "Normal ve dolandırıcılık işlemlerinin tutar ve saat dağılımlarının karşılaştırması."),
    ("roc_curves_invoices.png", "ROC eğrileri (faturalar)", "Fatura modellerinin ROC eğrileri."),
    ("pr_curves_invoices.png", "Precision-Recall eğrileri (faturalar)", "Fatura modellerinin PR eğrileri."),
    ("confusion_matrix_hybrid_invoices.png", "Karışıklık matrisi — hibrit (faturalar)",
     "Fatura tespitinde hibrit sistemin sonuçları."),
    ("confusion_matrix_random_forest_invoices.png", "Karışıklık matrisi — Random Forest (faturalar)", ""),
    ("confusion_matrix_logistic_regression_invoices.png", "Karışıklık matrisi — Logistic Regression (faturalar)", ""),
    ("confusion_matrix_isolation_forest_invoices.png", "Karışıklık matrisi — Isolation Forest (faturalar)", ""),
    ("confusion_matrix_rules_invoices.png", "Karışıklık matrisi — kurallar (faturalar)", ""),
    ("confusion_matrix_dummy_invoices.png", "Karışıklık matrisi — sahte model (faturalar)", ""),
]


def _simulate_attacks(instance_dir: Path) -> None:
    """Admin güvenlik izleme sayfası için saldırı denemeleri (CSRF kapalı ayrı bir uygulama nesnesiyle,
    aynı geçici veritabanı üzerinde; farklı belgesel IP aralıklarından)."""
    sim = create_app({"WTF_CSRF_ENABLED": False, "LOGIN_MIN_RESPONSE_SECONDS": 0}, instance_dir=instance_dir)
    with sim.app_context():
        db.session.add(User(username="mehmet_ornek", email="mehmet@faturakalkan.local",
                            password_hash=hash_password("Ornek!Kurban2026"), role="user"))
        db.session.commit()
    client = sim.test_client()
    # Dağıtık brute-force: 6 farklı IP'den aynı hesaba → hesap kilidi
    for i in range(6):
        client.post("/login", data={"username": "mehmet_ornek", "password": f"Yanlis{i}Parola"},
                    environ_base={"REMOTE_ADDR": f"203.0.113.{40 + i}"})
    # Password spraying: tek IP'den 6 farklı kullanıcı adı → IP engeli
    for name in ["ali", "veli", "ayse", "fatma", "yonetici", "mehmet"]:
        client.post("/login", data={"username": name, "password": "Yaz2026!Parola"},
                    environ_base={"REMOTE_ADDR": "198.51.100.77"})
    # demo için yeni konumdan giriş (bilgi uyarısı)
    client.post("/login", data={"username": "demo", "password": PASSWORDS["demo"]},
                environ_base={"REMOTE_ADDR": "192.0.2.15", "HTTP_USER_AGENT": "Mozilla/5.0 (Android 14)"})
    with sim.app_context():
        db.session.remove()
        db.engine.dispose()


class Shooter:
    def __init__(self, page):
        self.page = page
        self.counter = 0

    def shot(self, slug: str, title: str, caption: str) -> None:
        self.page.wait_for_load_state("networkidle")
        self.page.wait_for_timeout(600)  # Chart.js animasyonu
        self.counter += 1
        name = f"{self.counter:02d}_{slug}.png"
        self.page.screenshot(path=str(OUT / name), full_page=True)
        CAPTIONS.append((name, title, caption))
        print(f"  {name}")

    def login(self, username: str, password: str | None = None) -> None:
        self.page.goto(f"{BASE}/login")
        self.page.fill("#username", username)
        self.page.fill("#password", password or PASSWORDS[username])
        self.page.click("#submit")
        self.page.wait_for_load_state("networkidle")

    def logout(self) -> None:
        self.page.context.clear_cookies()


def capture(app) -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport=VIEWPORT, device_scale_factor=1, locale="tr-TR")
        page = context.new_page()
        s = Shooter(page)

        # --- Kimlik doğrulama ---
        page.goto(f"{BASE}/login")
        s.shot("giris_sayfasi", "Giriş sayfası", "Kullanıcı adı ve parola ile giriş ekranı. Tüm formlar gizli CSRF "
               "token'ı içerir.")
        s.login("demo", "YanlisParola123")
        s.shot("hatali_giris_genel_mesaj", "Hatalı giriş",
               "Yanlış parolada genel hata mesajı gösterilir; kullanıcı adının var olup olmadığı mesajdan veya cevap "
               "süresinden anlaşılamaz (G2).")
        page.goto(f"{BASE}/register")
        s.shot("kayit_sayfasi", "Kayıt sayfası", "Yeni hesap oluşturma formu ve parola politikası açıklaması.")
        page.fill("#username", "yeni_kullanici")
        page.fill("#email", "ornek@faturakalkan.local")
        page.fill("#password", "Password2026")
        page.fill("#confirm", "Password2026")
        page.click("#submit")
        s.shot("kayit_zayif_parola_reddi", "Zayıf parola reddi",
               "\"Password2026\" gibi yaygın bir parolanın türevi reddedilir; en yaygın 1000 parola ve kökleri "
               "yasaktır (G1).")

        # --- Ana özellikler (demo kullanıcısı) ---
        s.login("demo")
        s.shot("ana_panel", "Ana panel", "Bu ayın gelir, gider ve neti; 12 aylık gelir-gider grafiği; kategori "
               "dağılımı; yaklaşan ve gecikmiş faturalar; açık güvenlik uyarıları.")
        page.goto(f"{BASE}/invoices/")
        s.shot("fatura_listesi", "Fatura listesi", "Tür, sağlayıcı, dönem ve duruma göre filtreleme; durum ve risk "
               "rozetleri; fatura türlerine göre 12 aylık grafik.")
        page.goto(f"{BASE}/invoices/new")
        s.shot("fatura_ekleme_formu", "Fatura ekleme formu",
               "Fatura türü, sağlayıcı, abone numarası (şifreli saklanır), tutar, dönem, tarihler ve PDF/PNG/JPG ek.")
        with app.app_context():
            demo_id = User.query.filter_by(username="demo").one().id
            with_attachment = Invoice.query.filter(Invoice.user_id == demo_id,
                                                   Invoice.attachment_path.isnot(None)).first().id
        page.goto(f"{BASE}/invoices/{with_attachment}")
        s.shot("fatura_detay_sifreli_veri", "Fatura detayı",
               "Abone numarası veritabanında Fernet ile şifreli durur, ekranda maskelenir (****). Ek dosya diskte "
               "şifreli ve rastgele adla saklanır (G10, G11).")

        page.goto(f"{BASE}/invoices/new")
        page.fill("#provider", "Test Sağlayıcı")
        page.fill("#amount", "450,00")
        page.fill("#period", "2026-11")
        page.fill("#due_date", "2026-12-30")
        page.fill("#notes", "<script>alert('xss')</script>")
        page.set_input_files("#attachment", files=[{"name": "fatura.pdf", "mimeType": "application/pdf",
                                                    "buffer": b"MZ\x90\x00" + b"\x00" * 64}])
        page.click("#submit")
        s.shot("zararli_dosya_reddi", "Zararlı dosya reddi",
               "Uzantısı .pdf yapılmış bir .exe dosyası, dosya imzası (magic bytes) kontrolüyle reddedilir (G10).")
        page.set_input_files("#attachment", files=[])
        page.click("#submit")
        s.shot("xss_kacislama", "XSS koruması",
               "Fatura notuna yazılan <script> etiketi çalıştırılmaz, düz metin olarak gösterilir (G8). Yeni "
               "sağlayıcı olduğu için fatura ayrıca şüpheli olarak işaretlendi.")

        page.goto(f"{BASE}/transactions/")
        s.shot("islem_listesi", "İşlem listesi", "Gelir-gider işlemleri; tespit sisteminin şüpheli bulduğu işlemler "
               "kırmızı satır ve risk rozetiyle gösterilir.")
        page.goto(f"{BASE}/transactions/new")
        page.select_option("#type", "expense")
        page.select_option("#category_id", label="Elektronik (Gider)")
        page.fill("#amount", "35000")
        night = (datetime.now() - timedelta(days=1)).replace(hour=3, minute=0)
        page.fill("#occurred_at", night.strftime("%Y-%m-%dT%H:%M"))
        page.fill("#merchant", "Gece Elektronik")
        page.select_option("#channel", "card")
        page.fill("#city", "Antalya")
        s.shot("supheli_islem_girisi", "Şüpheli işlem girişi",
               "Gece 03:00'te, başka bir şehirde, normal harcamanın çok üstünde (35.000 TL) bir kart işlemi giriliyor.")
        page.click("#submit")
        s.shot("supheli_islem_sonucu", "Şüpheli işlem sonucu",
               "İşlem kaydedildiği anda kural motoru ve Random Forest tarafından skorlanır ve şüpheli olarak "
               "işaretlenir.")
        page.goto(f"{BASE}/transactions/import")
        s.shot("csv_ice_aktarma", "CSV içe aktarma", "Toplu işlem yükleme; biçim açıklaması ve örnek şablon. "
               "Hatalı satır varsa hiçbir satır eklenmez.")
        page.goto(f"{BASE}/analysis")
        s.shot("analiz_sayfasi", "Analiz", "Aylık gelir-gider özeti, kategori karşılaştırması ve en çok harcama "
               "yapılan işyerleri.")
        page.goto(f"{BASE}/reports")
        s.shot("raporlar_csv_disa_aktarma", "Raporlar", "Seçilen ayın işlem ve fatura dökümünü CSV olarak indirme "
               "(formül enjeksiyonuna karşı korumalı).")

        # --- Uyarılar ve tespit sonuçları ---
        page.goto(f"{BASE}/alerts/")
        s.shot("uyari_listesi", "Uyarı listesi", "Şüpheli işlem, anormal fatura ve giriş uyarıları; ciddiyet ve "
               "durum bilgisiyle.")
        with app.app_context():
            tx = Transaction.query.filter_by(user_id=demo_id, merchant="Gece Elektronik").one()
            tx_alert = Alert.query.filter_by(related_transaction_id=tx.id).one().id
            invoice_alert = (Alert.query.filter_by(user_id=demo_id, alert_type="abnormal_invoice")
                             .order_by(Alert.id).first().id)
        page.goto(f"{BASE}/alerts/{tx_alert}")
        s.shot("uyari_detay_supheli_islem", "Uyarı detayı: şüpheli işlem",
               "Neden şüpheli bulunduğu: tetiklenen kural (R1: gece + farklı şehir + yüksek tutar), Random Forest "
               "olasılığı ve karar eşiği, en etkili özellikler.")
        page.click("button[value='confirmed_fraud']")
        s.shot("uyari_geri_bildirim", "Kullanıcı geri bildirimi",
               "Kullanıcı \"Bu işlem bana ait değil\" dedi; uyarı \"dolandırıcılık onaylandı\" olarak kapanır. Bu "
               "etiketler canlı precision hesabında kullanılır.")
        page.goto(f"{BASE}/alerts/{invoice_alert}")
        s.shot("uyari_detay_anormal_fatura", "Uyarı detayı: anormal fatura",
               "Elektrik faturası, aynı sağlayıcının son 6 fatura medyanının yaklaşık 3 katı (R5); model olasılığı "
               "ve en etkili özellikler.")

        # --- Güvenlik ayarları ve 2FA ---
        page.goto(f"{BASE}/security")
        s.shot("guvenlik_ayarlari", "Güvenlik ayarları", "2FA durumu, parola değiştirme ve son 10 giriş (tarih, IP, "
               "tarayıcı, sonuç).")
        page.fill("#current_password", "YanlisMevcutParola1")
        page.fill("#new_password", "Yeni!Takip2027x")
        page.fill("#confirm", "Yeni!Takip2027x")
        page.click("text=Parolayı değiştir")
        s.shot("parola_degistirme_hatasi", "Parola değiştirme",
               "Mevcut parola doğrulanmadan parola değiştirilemez; parolalar ekranda maskelenir.")
        page.goto(f"{BASE}/security")
        page.click("text=2FA kurulumunu başlat")
        page.wait_for_load_state("networkidle")
        # Gizlilik: elle giriş anahtarının metni bulanıklaştırılır (geçici hesap, veritabanı iş bitince silinir)
        page.evaluate("""() => document.querySelectorAll('p.small .mono').forEach(e => e.style.filter = 'blur(7px)')""")
        s.shot("2fa_kurulum_qr_kod", "2FA kurulumu",
               "Google Authenticator gibi bir uygulamayla okutulacak QR kod (TOTP, RFC 6238). Elle giriş anahtarı "
               "gizlilik için bulanıklaştırıldı; QR kod silinmiş geçici bir demo hesabına aittir.")
        with app.app_context():
            secret = decrypt_str(db.session.get(User, demo_id).totp_secret_encrypted)
        page.fill("#code", pyotp.TOTP(secret).now())
        page.click("text=2FA'yı etkinleştir")
        s.shot("2fa_etkin", "2FA etkin", "Kod doğrulandıktan sonra iki faktörlü doğrulama etkinleşir; gizli anahtar "
               "veritabanında şifreli saklanır (G4, G11).")
        s.logout()
        s.login("demo")
        s.shot("2fa_giris_kodu", "2FA ile giriş", "2FA açık hesapta parola doğru olsa bile 6 haneli doğrulama kodu "
               "girilmeden oturum açılmaz.")

        # --- Erişim kontrolü ---
        with app.app_context():
            other = Invoice.query.filter_by(user_id=demo_id).first().id
        s.logout()
        s.login("demo2")
        page.goto(f"{BASE}/invoices/{other}")
        s.shot("idor_denemesi_404", "IDOR denemesi",
               "demo2 kullanıcısı adres çubuğundan demo'nun faturasını açmaya çalışır; kaydın var olduğu bile "
               "sızdırılmadan 404 döner (G9).")
        page.goto(f"{BASE}/admin/users")
        s.shot("yetkisiz_erisim_403", "Yetkisiz erişim", "Admin olmayan kullanıcı yönetim sayfasına giremez: 403 "
               "(G9, G14).")

        # --- Yönetim paneli ---
        s.logout()
        s.login("admin")
        page.goto(f"{BASE}/admin/users")
        s.shot("admin_kullanici_yonetimi", "Admin: kullanıcı yönetimi",
               "Kullanıcılar, roller, 2FA durumu, son giriş; rol değiştirme ve kilitleme/açma (admin kendi rolünü "
               "değiştiremez).")
        page.goto(f"{BASE}/admin/security")
        s.shot("admin_guvenlik_izleme", "Admin: güvenlik izleme",
               "Son 24 saatteki giriş denemeleri, password spraying nedeniyle engellenen IP, dağıtık brute-force "
               "nedeniyle kilitlenen hesap ve gerekçeli saldırı uyarıları (G2, G3).")
        page.goto(f"{BASE}/admin/audit")
        page.click("text=Bütünlüğü doğrula")
        s.shot("admin_denetim_kaydi_saglam", "Admin: denetim kaydı",
               "Hash zincirli denetim kaydı; \"Bütünlüğü doğrula\" tüm zinciri yeniden hesaplar: zincir sağlam (G13).")
        with app.app_context():
            entry = AuditLog.query.order_by(AuditLog.id).offset(5).first()
            entry.details = json.dumps({"username": "kayit-elle-degistirildi"})
            db.session.commit()
        page.goto(f"{BASE}/admin/audit")
        page.click("text=Bütünlüğü doğrula")
        s.shot("admin_denetim_kaydi_bozuk", "Admin: değiştirilmiş kayıt tespiti",
               "Veritabanında bir kayıt elle değiştirildiğinde doğrulama, zincirin bozulduğu ilk kaydı bulur ve "
               "işaretler (G13).")
        page.goto(f"{BASE}/admin/model")
        s.shot("admin_model_metrikleri", "Admin: model ve tespit sonuçları",
               "Aktif model bilgisi, test seti metrik tablosu (LR, RF, IF, kurallar, hibrit), ROC/PR eğrileri, "
               "karışıklık matrisi, özellik önemi ve kullanıcı geri bildirimlerinden canlı istatistikler.")

        # --- IP engeli (en sonda: tarayıcının IP'si engellenir) ---
        s.logout()
        for i in range(8):
            page.goto(f"{BASE}/login")
            if page.locator("#username").count() == 0:
                break
            page.fill("#username", f"deneme_kullanici{i}")
            page.fill("#password", "Yaz2026!Parola")
            page.click("#submit")
            page.wait_for_load_state("networkidle")
            if page.locator("text=429").count() > 0:
                break
        s.shot("ip_engeli_429", "IP engeli (password spraying)",
               "Aynı IP'den 10 dakikada 5 farklı kullanıcı adına başarısız giriş denendiğinde IP 30 dakika "
               "engellenir; sonraki giriş denemeleri 429 alır (G3).")
        browser.close()


def write_index() -> None:
    lines = [
        "# Ekran Görüntüleri",
        "",
        "Sunum ve rapor için hazırlanmıştır. Tüm görüntüler `python -m scripts.ekran_goruntuleri` komutuyla, "
        "**1920x1080** çözünürlükte ve **tam sayfa** olarak otomatik üretilir.",
        "",
        "- Veriler tamamen **sahtedir**: demo kullanıcılar (`admin`, `demo`, `demo2`) ve sentetik işlemler/faturalar; "
        "e-posta adresleri `@faturakalkan.local` uzantılı sahte adreslerdir.",
        "- Görüntüler geçici bir veritabanında alınır; çekimden sonra bu veritabanı ve anahtarları silinir.",
        "- Parolalar ekranda maskelidir; 2FA kurulum ekranındaki elle giriş anahtarı bulanıklaştırılmıştır.",
        "- Güvenlik ekranlarındaki saldırılar, belgeleme için ayrılmış IP aralıklarından (203.0.113.x, "
        "198.51.100.x, 192.0.2.x) simüle edilmiştir.",
        "",
        "## Uygulama ekranları",
        "",
    ]
    for name, title, caption in CAPTIONS:
        lines += [f"### {name}", "", f"![{title}]({name})", "", f"**{title}.** {caption}", ""]
    lines += [
        "## Model ve değerlendirme grafikleri (`reports/figures/`)",
        "",
        "`python -m ml.evaluate` ile test seti üzerinde üretilir. Sayısal sonuçlar: `reports/metrics.md`.",
        "",
    ]
    for name, title, caption in FIGURES:
        if (REPORTS_DIR / "figures" / name).exists():
            lines += [f"### {name}", "", f"![{title}](../../reports/figures/{name})", "",
                      f"**{title}.**" + (f" {caption}" if caption else ""), ""]
    (OUT / "README.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    workdir = Path(tempfile.mkdtemp(prefix="faturakalkan_shots_"))
    instance_dir = workdir / "instance"
    app = create_app(instance_dir=instance_dir)
    seed(app)
    _simulate_attacks(instance_dir)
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
