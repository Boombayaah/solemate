from pathlib import Path
import joblib
import pandas as pd
from sqlalchemy.orm import Session
from app.models.user import User
from app.models.order import Order, OrderItem

ART = Path(__file__).resolve().parents[1] / "artifacts"


def _build_cluster_profiles(bundle):
    model = bundle["model"]
    scaler = bundle["scaler"]
    features = bundle["features"]
    centroids = scaler.inverse_transform(model.cluster_centers_)

    profiles = []
    for cluster_id, values in enumerate(centroids):
        profile = dict(zip(features, values))
        profiles.append(
            {
                "cluster": cluster_id,
                "age": round(float(profile["age"]), 2),
                "price_per_unit": round(float(profile["price_per_unit"]), 2),
                "units_sold": round(float(profile["units_sold"]), 2),
            }
        )

    max_units = max(p["units_sold"] for p in profiles)
    max_price = max(p["price_per_unit"] for p in profiles)
    min_age = min(p["age"] for p in profiles)
    min_price = min(p["price_per_unit"] for p in profiles)

    for profile in profiles:
        if profile["units_sold"] == max_units:
            label = "Pembeli dengan Volume Tinggi"
        elif profile["price_per_unit"] == max_price:
            label = "Pembeli dengan Preferensi Harga Tinggi"
        elif profile["age"] == min_age and profile["price_per_unit"] == min_price:
            label = "Pelanggan Muda dengan Harga Lebih Rendah"
        else:
            label = "Profil Pembelian Menengah"

        profile["label"] = label

    return profiles


def get_customer_cluster(age: int, price_per_unit: float, units_sold: int):
    path = ART / "clustering.joblib"
    if not path.exists():
        return {"cluster": None, "label": "model_not_trained"}
    bundle = joblib.load(path)
    X = pd.DataFrame(
        [[age, price_per_unit, units_sold]],
        columns=["age", "price_per_unit", "units_sold"],
    )
    return {
        "cluster": int(bundle["model"].predict(bundle["scaler"].transform(X))[0]),
        "label": "predicted",
    }


def refresh_customer_clusters(db: Session):
    path = ART / "clustering.joblib"
    if not path.exists():
        return {"message": "Model clustering belum dilatih", "clusters": []}
    bundle = joblib.load(path)
    profiles = _build_cluster_profiles(bundle)
    rows = db.query(User).filter(User.role == "user").all()
    records = []
    for u in rows:
        items = (
            db.query(OrderItem)
            .join(Order)
            .filter(Order.user_id == u.id, Order.status != "cancelled")
            .all()
        )
        if not items:
            continue
        units = sum(i.quantity for i in items)
        weighted = sum(i.unit_price * i.quantity for i in items) / max(units, 1)
        result = get_customer_cluster(u.age, weighted, units)
        records.append(
            {
                "user_id": u.id,
                "name": u.name,
                "age": u.age,
                "cluster": result.get("cluster"),
                "units_sold": units,
                "price_per_unit": round(weighted),
            }
        )
    return {
        "total_customers_with_purchase": len(records),
        "clusters": [
            {
                "cluster": i,
                "display_cluster": i + 1,
                "customer_count": sum(x["cluster"] == i for x in records),
                "customers": [x for x in records if x["cluster"] == i],
                "profile": profiles[i],
            }
            for i in range(3)
        ],
    }
