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

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--customers", type=int, default=1000000)
    p.add_argument("--reviews", type=int, default=12000)
    a = p.parse_args()
    generate_customers(a.customers)
    print(
        "Dataset dummy berhasil dibuat:",
        a.customers,
        "transaksi",
    )
