from pathlib import Path
import joblib
import pandas as pd
from sqlalchemy.orm import Session
from app.models.user import User
from app.models.order import Order, OrderItem

ART = Path(__file__).resolve().parents[1] / "artifacts"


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
                "customer_count": sum(x["cluster"] == i for x in records),
                "customers": [x for x in records if x["cluster"] == i],
            }
            for i in range(3)
        ],
    }
