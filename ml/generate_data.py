"""Etiketli sentetik fatura ve işlem verisi üreticisi (Bölüm 6.1).

Gerçek banka verisi kişisel veri olduğu için kullanıcı profillerine dayalı sentetik veri üretilir.
Aynı --seed her zaman birebir aynı veriyi üretir.

Kullanım:
    python -m ml.generate_data --seed 42
Çıktı:
    ml/data/transactions.csv, ml/data/invoices.csv  (etiket kolonları: is_fraud, scenario)
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent / "data"
DEFAULT_START = date(2025, 1, 1)
DEFAULT_END = date(2025, 12, 31)
DEFAULT_USERS = 80
FRAUD_SHARE = 0.03  # verinin ~%3'ü dolandırıcılık

TX_SCENARIOS = ["card_theft_burst", "card_testing", "account_takeover_transfer", "duplicate_charge"]
TX_SCENARIO_WEIGHTS = [0.30, 0.20, 0.25, 0.25]
INVOICE_SCENARIOS = ["inflated_invoice", "fake_provider_invoice"]
EXPECTED_ROWS_PER_EVENT = 3.5

CITIES = ["İstanbul", "Ankara", "İzmir", "Bursa", "Antalya", "Eskişehir", "Konya", "Trabzon", "Kayseri", "Samsun"]
CITY_WEIGHTS = [0.30, 0.15, 0.12, 0.08, 0.07, 0.07, 0.06, 0.05, 0.05, 0.05]

# Kategori: (temel tutar TL, lognormal sigma, saat profili, kanal olasılıkları card/cash/online)
CATEGORY_SPECS = {
    "Market": (320, 0.55, "day", (0.82, 0.12, 0.06)),
    "Restoran": (260, 0.50, "meal", (0.85, 0.10, 0.05)),
    "Ulaşım": (55, 0.65, "commute", (0.90, 0.05, 0.05)),
    "Sağlık": (420, 0.80, "office", (0.85, 0.10, 0.05)),
    "Eğitim": (650, 0.80, "office", (0.70, 0.05, 0.25)),
    "Eğlence": (300, 0.70, "evening", (0.55, 0.10, 0.35)),
    "Giyim": (850, 0.65, "shopping", (0.62, 0.03, 0.35)),
    "Elektronik": (1800, 0.85, "shopping", (0.50, 0.00, 0.50)),
    "Diğer Gider": (220, 0.90, "day", (0.70, 0.20, 0.10)),
}

PROFILES = {
    "student": {
        "weight": 0.30, "daily_rate": 1.3, "scale": 0.55, "income": ("Burs", 3500, 6000, 5),
        "rent_prob": 0.35, "rent": (5000, 9000),
        "categories": {"Market": 0.30, "Restoran": 0.22, "Ulaşım": 0.20, "Eğitim": 0.07, "Eğlence": 0.10,
                       "Giyim": 0.04, "Elektronik": 0.01, "Sağlık": 0.02, "Diğer Gider": 0.04},
        "invoices": ["phone", "internet"],
    },
    "employee": {
        "weight": 0.40, "daily_rate": 1.8, "scale": 1.0, "income": ("Maaş", 28000, 65000, 1),
        "rent_prob": 0.55, "rent": (12000, 25000),
        "categories": {"Market": 0.30, "Restoran": 0.20, "Ulaşım": 0.18, "Eğitim": 0.02, "Eğlence": 0.09,
                       "Giyim": 0.07, "Elektronik": 0.02, "Sağlık": 0.04, "Diğer Gider": 0.08},
        "invoices": ["electricity", "water", "natural_gas", "internet", "phone"],
    },
    "family": {
        "weight": 0.30, "daily_rate": 2.4, "scale": 1.35, "income": ("Maaş", 40000, 95000, 15),
        "rent_prob": 0.40, "rent": (15000, 35000),
        "categories": {"Market": 0.40, "Restoran": 0.12, "Ulaşım": 0.14, "Eğitim": 0.06, "Eğlence": 0.06,
                       "Giyim": 0.08, "Elektronik": 0.02, "Sağlık": 0.06, "Diğer Gider": 0.06},
        "invoices": ["electricity", "water", "natural_gas", "internet", "phone"],
    },
}

# Fatura türü: (aylık temel tutar, mevsimsellik katsayıları Oca..Ara)
INVOICE_SPECS = {
    "electricity": (650, [1.10, 1.05, 0.95, 0.90, 0.90, 1.05, 1.25, 1.25, 1.00, 0.90, 0.95, 1.05]),
    "water": (280, [0.95, 0.95, 0.95, 1.00, 1.05, 1.10, 1.15, 1.15, 1.05, 1.00, 0.95, 0.95]),
    "natural_gas": (900, [1.65, 1.55, 1.25, 0.95, 0.75, 0.65, 0.65, 0.65, 0.70, 0.95, 1.30, 1.55]),
    "internet": (420, [1.0] * 12),
    "phone": (350, [1.0] * 12),
}
PROVIDERS = {
    "electricity": ["Anadolu Elektrik Dağıtım A.Ş.", "Marmara Enerji Perakende A.Ş.", "Ege Elektrik Satış A.Ş."],
    "water": ["Büyükşehir Su ve Kanalizasyon İdaresi", "Kent Su Hizmetleri"],
    "natural_gas": ["Şehir Doğalgaz Dağıtım A.Ş.", "Anadolu Gaz Dağıtım A.Ş."],
    "internet": ["HızlıNet Fiber İletişim", "Kablo Internet Hizmetleri", "Yıldız Telekom"],
    "phone": ["Mavi Mobil İletişim", "Turkuaz GSM", "Yıldız Telekom Mobil"],
}
FAKE_PROVIDERS = ["Hızlı Enerji Tahsilat Ltd.", "Ulusal Fatura Ödeme Merkezi", "E-Devlet Abonelik Hizmetleri",
                  "Global Su Tahsilat A.Ş.", "Net Fatura Takip Ltd.", "Enerji Borç Yapılandırma Ofisi"]

MERCHANTS = {
    "Market": ["Mahalle Market", "Yıldız Süpermarket", "Ekonomi Market", "Taze Manav", "Bereket Bakkal",
               "Kardeşler Market", "Şehir Hipermarket", "Günlük Market", "Doğal Şarküteri", "Fırın Ekmek Evi"],
    "Restoran": ["Lezzet Lokantası", "Köşe Kafe", "Usta Dönerci", "Deniz Balık Evi", "Pizza Durağı",
                 "Ev Yemekleri", "Kahve Molası", "Sokak Burger", "Mantı Evi", "Çay Bahçesi"],
    "Ulaşım": ["Şehir Ulaşım Kart", "Taksi Durağı", "Akaryakıt İstasyonu", "Otopark A.Ş.", "Şehirlerarası Otobüs"],
    "Sağlık": ["Merkez Eczanesi", "Hayat Eczanesi", "Özel Poliklinik", "Diş Kliniği", "Göz Merkezi"],
    "Eğitim": ["Kitap Dünyası", "Kırtasiye Evi", "Dil Kursu", "Online Eğitim Platformu", "Fotokopi Merkezi"],
    "Eğlence": ["Film Salonu", "Konser Bileti", "Oyun Mağazası", "Müzik Abonelik", "Bowling Salonu", "Tiyatro"],
    "Giyim": ["Moda Butik", "Ayakkabı Dünyası", "Spor Giyim", "Online Moda", "Çocuk Giyim"],
    "Elektronik": ["Teknoloji Mağazası", "Bilgisayar Dünyası", "Telefon Aksesuar", "Online Elektronik"],
    "Diğer Gider": ["Kuru Temizleme", "Berber", "Hırdavat", "Çiçekçi", "Pet Shop", "Kargo Şubesi"],
}
FRAUD_MERCHANTS = ["Gece Elektronik Outlet", "Lüks Saat Dünyası", "Altın Kuyumcu", "Hızlı Elektronik Pazarı",
                   "Premium Giyim Outlet", "Döviz Bürosu", "Parfüm Toptan", "Oyun Konsolu Merkezi"]
TEST_MERCHANTS = ["Dijital Bağış Platformu", "Mini Oyun Kredisi", "Bulut Depolama Deneme", "Uygulama Mağazası",
                  "Online Abonelik Servisi", "Sanal Hediye Kartı", "Dijital Kupon", "Mikro Ödeme Hizmeti"]
FIRST_NAMES = ["Ahmet", "Ayşe", "Mehmet", "Fatma", "Mustafa", "Zeynep", "Ali", "Elif", "Hüseyin", "Emine", "Can",
               "Deniz", "Burak", "Selin", "Emre", "Merve", "Kerem", "Ece", "Onur", "Gizem"]
LAST_NAMES = ["Yılmaz", "Kaya", "Demir", "Şahin", "Çelik", "Yıldız", "Aydın", "Öztürk", "Arslan", "Doğan"]


@dataclass
class UserContext:
    user_id: int
    profile: str
    home_city: str
    favorites: dict[str, list[str]]
    payees: list[str]
    providers: dict[str, str]
    invoice_scale: float
    rent: float | None
    landlord: str
    income: float
    rent_day: int = 3
    rows: list[dict] = field(default_factory=list)
    invoices: list[dict] = field(default_factory=list)


def _hour(rng: np.random.Generator, profile: str) -> float:
    """Kategori tipine göre gün içi saat (ondalıklı)."""
    if profile == "meal":
        base = rng.choice([12.5, 19.5, 23.5], p=[0.45, 0.50, 0.05])
        return float(np.clip(rng.normal(base, 0.9), 7, 25.5)) % 24
    if profile == "commute":
        base = rng.choice([8.0, 18.0, 13.0], p=[0.42, 0.42, 0.16])
        return float(np.clip(rng.normal(base, 1.0), 6, 23.5))
    if profile == "evening":
        return float(np.clip(rng.normal(20.5, 2.0), 10, 25.8)) % 24
    if profile == "office":
        return float(rng.uniform(9, 18.5))
    if profile == "shopping":
        return float(np.clip(rng.normal(16, 3.0), 10, 22.5))
    return float(np.clip(rng.normal(17, 3.2), 8, 22.8))  # day


def _at(day: date, hour: float) -> datetime:
    return datetime(day.year, day.month, day.day) + timedelta(hours=hour)


def _person(rng: np.random.Generator) -> str:
    return f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"


def make_user(rng: np.random.Generator, user_id: int, profile: str | None = None,
              home_city: str | None = None) -> UserContext:
    names = list(PROFILES)
    profile = profile or str(rng.choice(names, p=[PROFILES[p]["weight"] for p in names]))
    spec = PROFILES[profile]
    home_city = home_city or str(rng.choice(CITIES, p=CITY_WEIGHTS))
    favorites = {cat: list(rng.choice(m, size=min(4, len(m)), replace=False)) for cat, m in MERCHANTS.items()}
    _, low, high, _ = spec["income"]
    rent = float(round(rng.uniform(*spec["rent"]), -2)) if rng.random() < spec["rent_prob"] else None
    return UserContext(
        user_id=user_id, profile=profile, home_city=home_city, favorites=favorites,
        payees=[_person(rng) for _ in range(3)],
        providers={t: str(rng.choice(PROVIDERS[t])) for t in spec["invoices"]},
        invoice_scale=float(spec["scale"] * rng.uniform(0.8, 1.25)),
        rent=rent, landlord=f"Ev Sahibi {_person(rng)}",
        income=float(round(rng.uniform(low, high), -2)),
        rent_day=int(rng.integers(1, 6)),
    )


def _row(ctx: UserContext, when: datetime, kind: str, category: str, amount: float, merchant: str,
         channel: str, city: str, scenario: str = "normal") -> dict:
    return {
        "user_id": ctx.user_id, "profile": ctx.profile, "home_city": ctx.home_city,
        "occurred_at": when.replace(microsecond=0), "type": kind, "category": category,
        "amount": round(max(amount, 1.0), 2), "merchant": merchant, "channel": channel, "city": city,
        "is_fraud": int(scenario != "normal"), "scenario": scenario,
    }


# ---------------------------------------------------------------- Normal davranış

def _trips(rng: np.random.Generator, ctx: UserContext, start: date, end: date) -> dict[date, str]:
    """Yılda 1-3 şehir dışı seyahat: bu günlerde harcamalar başka şehirde yapılır (normal davranış)."""
    days: dict[date, str] = {}
    span = (end - start).days
    for _ in range(int(rng.integers(1, 4))):
        first = start + timedelta(days=int(rng.integers(0, max(span - 5, 1))))
        city = str(rng.choice([c for c in CITIES if c != ctx.home_city]))
        for d in range(int(rng.integers(2, 6))):
            days[first + timedelta(days=d)] = city
    return days


def generate_normal(rng: np.random.Generator, ctx: UserContext, start: date, end: date) -> None:
    spec = PROFILES[ctx.profile]
    trips = _trips(rng, ctx, start, end)
    cats = list(spec["categories"])
    weights = np.array([spec["categories"][c] for c in cats])
    weights = weights / weights.sum()
    income_cat, _, _, payday = spec["income"]

    day = start
    while day <= end:
        city = trips.get(day, ctx.home_city)
        # Aylık sabitler: gelir ve kira
        if day.day == payday:
            ctx.rows.append(_row(ctx, _at(day, rng.uniform(9, 11)), "income", income_cat,
                                 ctx.income * rng.uniform(0.98, 1.02), "İşveren / Kurum", "transfer", ctx.home_city))
        if ctx.profile == "student" and day.day == 20 and rng.random() < 0.35:
            ctx.rows.append(_row(ctx, _at(day, rng.uniform(10, 18)), "income", "Diğer Gelir",
                                 rng.uniform(1000, 4000), "Yarı zamanlı iş", "transfer", ctx.home_city))
        if ctx.rent and day.day == ctx.rent_day:
            ctx.rows.append(_row(ctx, _at(day, rng.uniform(9, 21)), "expense", "Kira", ctx.rent,
                                 ctx.landlord, "transfer", ctx.home_city))

        # Günlük harcamalar (hafta sonu biraz daha fazla)
        rate = spec["daily_rate"] * (1.25 if day.weekday() >= 5 else 1.0)
        for _ in range(int(rng.poisson(rate))):
            category = str(rng.choice(cats, p=weights))
            base, sigma, hour_profile, channel_p = CATEGORY_SPECS[category]
            amount = base * spec["scale"] * rng.lognormal(0, sigma)
            channel = str(rng.choice(["card", "cash", "online"], p=channel_p))
            if rng.random() < 0.88:
                merchant = str(rng.choice(ctx.favorites[category]))
            else:
                merchant = str(rng.choice(MERCHANTS[category]))
            ctx.rows.append(_row(ctx, _at(day, _hour(rng, hour_profile)), "expense", category, amount,
                                 merchant, channel, city))

        # Tanıdık kişilere ara sıra havale; nadiren yeni bir alıcıya makul tutarda havale
        if rng.random() < 0.05:
            ctx.rows.append(_row(ctx, _at(day, rng.uniform(9, 22)), "expense", "Diğer Gider",
                                 rng.uniform(200, 2500) * spec["scale"], f"Havale: {rng.choice(ctx.payees)}",
                                 "transfer", ctx.home_city))
        if rng.random() < 0.006:
            ctx.rows.append(_row(ctx, _at(day, rng.uniform(9, 21)), "expense", "Diğer Gider",
                                 rng.uniform(300, 4000) * spec["scale"], f"Havale: {_person(rng)}",
                                 "transfer", ctx.home_city))
        _hard_negatives(rng, ctx, day, city, city != ctx.home_city)
        day += timedelta(days=1)


def _hard_negatives(rng: np.random.Generator, ctx: UserContext, day: date, city: str, traveling: bool) -> None:
    """Meşru ama şüpheli GÖRÜNEN davranışlar. Modelin işini zorlaştırır, sonuçları gerçekçi kılar."""
    scale = PROFILES[ctx.profile]["scale"]
    # Yılda birkaç kez meşru büyük alışveriş (yeni işyerinde olabilir)
    if rng.random() < 0.006:
        category = str(rng.choice(["Elektronik", "Giyim", "Sağlık"]))
        ctx.rows.append(_row(ctx, _at(day, rng.uniform(11, 20)), "expense", category,
                             CATEGORY_SPECS[category][0] * scale * rng.uniform(4, 12),
                             str(rng.choice(MERCHANTS[category] + FRAUD_MERCHANTS[:3])),
                             str(rng.choice(["card", "online"])), city))
    # AVM'de alışveriş turu: 1-2 saatte 3-6 işlem
    if rng.random() < 0.008:
        when = _at(day, rng.uniform(11, 19))
        for _ in range(int(rng.integers(3, 7))):
            category = str(rng.choice(["Giyim", "Market", "Restoran", "Eğlence", "Elektronik"],
                                      p=[0.35, 0.2, 0.2, 0.15, 0.1]))
            ctx.rows.append(_row(ctx, when, "expense", category,
                                 CATEGORY_SPECS[category][0] * scale * rng.lognormal(0.3, 0.6),
                                 str(rng.choice(MERCHANTS[category])), "card", city))
            when += timedelta(minutes=float(rng.uniform(8, 30)))
    # Uygulama içi küçük online alımlar: birkaç dakikada 2-4 küçük işlem
    if rng.random() < 0.008:
        when = _at(day, rng.uniform(8, 24) % 24)
        merchant = str(rng.choice(["Uygulama Mağazası", "Oyun Mağazası", "Müzik Abonelik", "Mini Oyun Kredisi"]))
        for _ in range(int(rng.choice([2, 3, 4], p=[0.5, 0.35, 0.15]))):
            ctx.rows.append(_row(ctx, when, "expense", "Eğlence", rng.uniform(5, 45), merchant, "online", city))
            when += timedelta(seconds=float(rng.uniform(40, 200)))
    # Seyahatte gece eğlencesi (gece + farklı şehir, ama makul tutar)
    if traveling and rng.random() < 0.35:
        category = str(rng.choice(["Restoran", "Eğlence"]))
        ctx.rows.append(_row(ctx, _at(day, rng.uniform(0, 3.5)), "expense", category,
                             CATEGORY_SPECS[category][0] * scale * rng.lognormal(0.5, 0.6),
                             str(rng.choice(MERCHANTS[category])), "card", city))
    # Yeni bir alıcıya meşru büyük havale (kapora, araç/eşya alımı)
    if rng.random() < 0.0015:
        ctx.rows.append(_row(ctx, _at(day, rng.uniform(9, 20)), "expense", "Diğer Gider",
                             rng.uniform(4000, 30000) * scale, f"Havale: {_person(rng)}", "transfer", ctx.home_city))
    # Aynı işyerinden aynı tutarda iki meşru alım (ör. iki bilet, iki kahve)
    if rng.random() < 0.003:
        category = str(rng.choice(["Restoran", "Eğlence", "Ulaşım"]))
        when = _at(day, _hour(rng, CATEGORY_SPECS[category][2]))
        amount = round(CATEGORY_SPECS[category][0] * scale * rng.lognormal(-0.3, 0.4), 2)
        merchant = str(rng.choice(ctx.favorites[category]))
        for k in range(2):
            ctx.rows.append(_row(ctx, when + timedelta(minutes=float(rng.uniform(0.5, 6)) * k), "expense",
                                 category, amount, merchant, "card", city))


def generate_invoices(rng: np.random.Generator, ctx: UserContext, start: date, end: date) -> None:
    """Her ay her abonelik için bir fatura ve ödemesi (Fatura kategorisinde gider)."""
    year, month = start.year, start.month
    while date(year, month, 1) <= end:
        for invoice_type, provider in ctx.providers.items():
            base, season = INVOICE_SPECS[invoice_type]
            amount = base * ctx.invoice_scale * season[month - 1] * rng.uniform(0.88, 1.12)
            ny, nm = (year + (month == 12), month % 12 + 1)
            issue = date(ny, nm, int(rng.integers(1, 6)))
            due = issue + timedelta(days=int(rng.integers(10, 16)))
            if issue > end:
                continue
            ctx.invoices.append({
                "user_id": ctx.user_id, "invoice_type": invoice_type, "provider": provider,
                "amount": round(amount, 2), "period": f"{year:04d}-{month:02d}",
                "issue_date": issue, "due_date": due, "is_fraud": 0, "scenario": "normal",
            })
            pay_day = issue + timedelta(days=int(rng.integers(0, (due - issue).days + 1)))
            if pay_day <= end:
                ctx.rows.append(_row(ctx, _at(pay_day, rng.uniform(9, 22.5)), "expense", "Fatura",
                                     amount, provider, "online", ctx.home_city))
        year, month = (year + (month == 12), month % 12 + 1)


# ---------------------------------------------------------------- Dolandırıcılık senaryoları

def _median_expense(ctx: UserContext) -> float:
    amounts = [r["amount"] for r in ctx.rows if r["type"] == "expense" and r["scenario"] == "normal"]
    return float(np.median(amounts)) if amounts else 300.0


def _random_moment(rng: np.random.Generator, start: date, end: date, night_prob: float) -> datetime:
    day = start + timedelta(days=int(rng.integers(0, (end - start).days + 1)))
    hour = rng.uniform(0, 5.9) if rng.random() < night_prob else rng.uniform(6, 23.9)
    return _at(day, hour)


def inject_tx_scenario(rng: np.random.Generator, ctx: UserContext, scenario: str, start: date, end: date) -> int:
    """Bir dolandırıcılık olayı ekler; eklenen satır sayısını döndürür."""
    median = _median_expense(ctx)
    added = 0
    if scenario == "card_theft_burst":
        # Çalınan kartla 1 saat içinde art arda yüksek tutarlı harcamalar; çoğunlukla başka şehirde ve gece
        # %30 "sinsi" varyant: kullanıcının şehrinde, gündüz, daha düşük tutarlarla, bilinen türde işyerlerinde
        stealthy = rng.random() < 0.30
        when = _random_moment(rng, start, end, night_prob=0.15 if stealthy else 0.8)
        city = ctx.home_city if stealthy or rng.random() < 0.1 else str(
            rng.choice([c for c in CITIES if c != ctx.home_city]))
        for _ in range(int(rng.integers(2, 5) if stealthy else rng.integers(3, 8))):
            category = str(rng.choice(["Elektronik", "Giyim", "Market", "Diğer Gider"], p=[0.45, 0.25, 0.15, 0.15]))
            if stealthy:
                amount = median * rng.uniform(1.5, 5)
                merchant = str(rng.choice(MERCHANTS[category]))
            else:
                amount = max(median * rng.uniform(4, 12), rng.uniform(900, 2500))
                merchant = str(rng.choice(FRAUD_MERCHANTS))
            ctx.rows.append(_row(ctx, when, "expense", category, amount, merchant, "card", city, scenario))
            when += timedelta(minutes=float(rng.uniform(3, 14)))
            added += 1
    elif scenario == "card_testing":
        # Kartın çalışıp çalışmadığını denemek için kısa sürede çok sayıda küçük online işlem
        # %25 varyant: kural eşiğinin (20 TL) biraz üstünde tutarlar ve daha az deneme
        above_limit = rng.random() < 0.25
        when = _random_moment(rng, start, end, night_prob=0.4)
        for _ in range(int(rng.integers(3, 7) if above_limit else rng.integers(4, 11))):
            amount = rng.uniform(20.5, 60) if above_limit else rng.uniform(1, 19.99)
            ctx.rows.append(_row(ctx, when, "expense", "Diğer Gider", amount,
                                 str(rng.choice(TEST_MERCHANTS)), "online", ctx.home_city, scenario))
            when += timedelta(seconds=float(rng.uniform(20, 110)))
            added += 1
    elif scenario == "account_takeover_transfer":
        # Hesabı ele geçiren saldırgan yeni bir alıcıya normalin çok üstünde transfer yapar
        when = _random_moment(rng, start, end, night_prob=0.45)
        payee = f"Havale: {_person(rng)}"
        for _ in range(1 if rng.random() < 0.6 else 2):
            if rng.random() < 0.3:   # daha düşük tutarlı, dikkat çekmemeye çalışan transfer
                amount = max(median * rng.uniform(4, 10), rng.uniform(1500, 4000))
            else:
                amount = max(median * rng.uniform(10, 30), rng.uniform(6000, 20000))
            ctx.rows.append(_row(ctx, when, "expense", "Diğer Gider", amount, payee, "transfer",
                                 ctx.home_city, scenario))
            when += timedelta(minutes=float(rng.uniform(2, 25)))
            added += 1
    elif scenario == "duplicate_charge":
        # Aynı işyerinden aynı tutar dakikalar içinde ikinci kez çekilir
        candidates = [r for r in ctx.rows if r["type"] == "expense" and r["scenario"] == "normal"
                      and r["channel"] in ("card", "online") and r["category"] not in ("Kira", "Fatura")
                      and start <= r["occurred_at"].date() <= end]
        if candidates:
            original = candidates[int(rng.integers(0, len(candidates)))]
            when = original["occurred_at"] + timedelta(minutes=float(rng.uniform(1, 8)))
            ctx.rows.append(_row(ctx, when, "expense", original["category"], original["amount"],
                                 original["merchant"], original["channel"], original["city"], scenario))
            added = 1
    return added


def inject_invoice_scenario(rng: np.random.Generator, ctx: UserContext, scenario: str) -> bool:
    normals = [inv for inv in ctx.invoices if inv["scenario"] == "normal"]
    if scenario == "inflated_invoice":
        # Aynı sağlayıcının faturası son 6 ayın medyanının 2,5 katından fazla (sahte/hatalı fatura)
        eligible = [inv for inv in normals
                    if sum(1 for o in normals if o["provider"] == inv["provider"] and o["issue_date"] < inv["issue_date"]) >= 3]
        if not eligible:
            return False
        target = eligible[int(rng.integers(0, len(eligible)))]
        target["amount"] = round(target["amount"] * rng.uniform(2.8, 5.0), 2)
        target["is_fraud"], target["scenario"] = 1, scenario
        return True
    if scenario == "fake_provider_invoice":
        # Kullanıcının daha önce hiç kullanmadığı sağlayıcıdan beklenmedik fatura
        if len(normals) < 6:
            return False
        model = normals[int(rng.integers(3, len(normals)))]
        ctx.invoices.append({
            **model, "provider": str(rng.choice(FAKE_PROVIDERS)),
            "amount": round(model["amount"] * rng.uniform(0.8, 2.2), 2),
            "issue_date": model["issue_date"] + timedelta(days=int(rng.integers(1, 12))),
            "is_fraud": 1, "scenario": scenario,
        })
        ctx.invoices[-1]["due_date"] = ctx.invoices[-1]["issue_date"] + timedelta(days=int(rng.integers(5, 12)))
        return True
    return False


def generate_user_data(rng: np.random.Generator, ctx: UserContext, start: date, end: date,
                       tx_events: int | None = None, invoice_events: int | None = None) -> UserContext:
    """Bir kullanıcının normal geçmişini ve (istenirse) dolandırıcılık olaylarını üretir."""
    generate_normal(rng, ctx, start, end)
    generate_invoices(rng, ctx, start, end)
    if tx_events is None:
        n_normal = sum(1 for r in ctx.rows if r["type"] == "expense")
        lam = FRAUD_SHARE / (1 - FRAUD_SHARE) * n_normal / EXPECTED_ROWS_PER_EVENT
        tx_events = int(rng.poisson(lam))
    for _ in range(tx_events):
        inject_tx_scenario(rng, ctx, str(rng.choice(TX_SCENARIOS, p=TX_SCENARIO_WEIGHTS)), start, end)
    if invoice_events is None:
        invoice_events = int(rng.poisson(FRAUD_SHARE / (1 - FRAUD_SHARE) * len(ctx.invoices) * 1.0))
    for _ in range(invoice_events):
        inject_invoice_scenario(rng, ctx, str(rng.choice(INVOICE_SCENARIOS)))
    return ctx


def generate(seed: int = 42, n_users: int = DEFAULT_USERS, start: date = DEFAULT_START,
             end: date = DEFAULT_END) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    rows, invoices = [], []
    for user_id in range(1, n_users + 1):
        ctx = generate_user_data(rng, make_user(rng, user_id), start, end)
        rows.extend(ctx.rows)
        invoices.extend(ctx.invoices)
    tx = pd.DataFrame(rows).sort_values(["user_id", "occurred_at"], kind="stable").reset_index(drop=True)
    tx.insert(0, "tx_id", np.arange(1, len(tx) + 1))
    inv = pd.DataFrame(invoices).sort_values(["user_id", "issue_date"], kind="stable").reset_index(drop=True)
    inv.insert(0, "invoice_id", np.arange(1, len(inv) + 1))
    return tx, inv


def main() -> None:
    parser = argparse.ArgumentParser(description="Etiketli sentetik veri üretir.")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--users", type=int, default=DEFAULT_USERS)
    parser.add_argument("--out", type=Path, default=DATA_DIR)
    args = parser.parse_args()
    tx, inv = generate(seed=args.seed, n_users=args.users)
    args.out.mkdir(parents=True, exist_ok=True)
    tx.to_csv(args.out / "transactions.csv", index=False)
    inv.to_csv(args.out / "invoices.csv", index=False)
    print(f"İşlem: {len(tx)} satır, dolandırıcılık oranı %{tx.is_fraud.mean() * 100:.2f}")
    print(tx[tx.is_fraud == 1].scenario.value_counts().to_string())
    print(f"Fatura: {len(inv)} satır, dolandırıcılık oranı %{inv.is_fraud.mean() * 100:.2f}")
    print(inv[inv.is_fraud == 1].scenario.value_counts().to_string())


if __name__ == "__main__":
    main()
