import argparse
from pathlib import Path
import numpy as np, pandas as pd
from datetime import datetime, timedelta

OUT = Path(__file__).resolve().parent
CITIES = ["Jakarta", "Bandung", "Surabaya", "Medan", "Yogyakarta", "Semarang"]


def generate_customers(n=1000000, seed=42):
    rng = np.random.default_rng(seed)
    age = rng.integers(15, 60, n)
    city = rng.choice(CITIES, n)
    gender = rng.choice(["man", "woman"], n)
    category = np.where((city == "Bandung") | (age >= 30), "sport", "casual")
    flip = rng.random(n) < 0.18
    category = np.where(
        flip, np.where(category == "sport", "casual", "sport"), category
    )
    interest = np.where(
        category == "sport",
        rng.choice(["basket", "football"], n),
        rng.choice(["fashion", "lifestyle"], n),
    )
    base = np.where(
        category == "sport",
        rng.integers(600000, 2000000, n),
        rng.integers(300000, 1200000, n),
    )
    discount = rng.choice([0, 0.1, 0.2, 0.3, 0.5], n, p=[0.6, 0.15, 0.1, 0.1, 0.05])
    units = rng.choice([1, 2, 3, 4, 5], n, p=[0.55, 0.25, 0.12, 0.05, 0.03])
    price = (np.round(base * (1 - discount) / 10000) * 10000).astype(int)
    start = datetime(2024, 1, 1)
    days = rng.integers(0, 366, n)
    df = pd.DataFrame(
        {
            "order_date": [start + timedelta(days=int(x)) for x in days],
            "id": [f"TRX-{i:07d}" for i in range(1, n + 1)],
            "user_id": [
                f"USR-{x:06d}" for x in rng.integers(1, max(2, int(n * 0.3)), n)
            ],
            "age": age,
            "price_per_unit": price,
            "units_sold": units,
            "base_price": base,
            "gender": gender,
            "interested_in": interest,
            "color": rng.choice(["b&w", "colorful"], n, p=[0.6, 0.4]),
            "size": rng.integers(36, 46, n),
            "discount": discount,
            "city": city,
            "jenis_sepatu": category,
        }
    )
    df.to_csv(OUT / "customer_profil.csv", index=False)
    return df


def generate_reviews(n=12000, seed=42):
    rng = np.random.default_rng(seed)
    positive = [
        "Sepatu nyaman dipakai seharian",
        "Kualitas bahan bagus dan kuat",
        "Pengiriman cepat, produk sesuai foto",
        "Sol empuk dan nyaman untuk berjalan",
        "Model keren dan ukurannya pas",
        "Harga sesuai kualitas, sangat puas",
        "Jahitan rapi dan tidak mengecewakan",
        "Ringan dipakai untuk aktivitas harian",
    ]
    negative = [
        "Ukuran tidak sesuai dan terasa sempit",
        "Bahan kurang bagus dan mudah rusak",
        "Pengiriman sangat lambat",
        "Sol keras dan tidak nyaman",
        "Warna berbeda dari foto produk",
        "Harga terlalu mahal untuk kualitas ini",
        "Jahitan kurang rapi",
        "Sepatu terasa berat saat digunakan",
    ]
    neutral = [
        "Produk sudah diterima sesuai pesanan",
        "Warna hitam dengan ukuran empat puluh",
        "Sepatu digunakan untuk kegiatan sehari-hari",
        "Barang datang dalam kemasan standar",
    ]
    rows = []
    for i in range(n):
        label = rng.choice(["positive", "negative", "neutral"], p=[0.55, 0.3, 0.15])
        pool = {"positive": positive, "negative": negative, "neutral": neutral}[label]
        rating = {
            "positive": rng.choice([4, 5]),
            "negative": rng.choice([1, 2]),
            "neutral": 3,
        }[label]
        rows.append(
            {
                "review_id": i + 1,
                "product_id": int(rng.integers(1, 31)),
                "rating": rating,
                "comment": rng.choice(pool),
                "sentiment": label,
            }
        )
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "customer_comments.csv", index=False)
    return df


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--customers", type=int, default=1000000)
    p.add_argument("--reviews", type=int, default=12000)
    a = p.parse_args()
    generate_customers(a.customers)
    generate_reviews(a.reviews)
    print(
        "Dataset dummy berhasil dibuat:",
        a.customers,
        "transaksi dan",
        a.reviews,
        "ulasan",
    )
