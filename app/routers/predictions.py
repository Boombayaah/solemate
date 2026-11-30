from pathlib import Path

import joblib
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.prediction import PredictionHistory
from app.models.product import Product
from app.schemas.prediction import PredictionIn, PredictionOut
from authorization.auth import get_current_user
from session.database_session import get_db

router = APIRouter(prefix="/api/prediksi", tags=["prediction-ai"])
MODEL_PATH = Path(__file__).resolve().parents[2] / "scripts" / "artifacts" / "recommendation_model.joblib"


def _fallback(data: PredictionIn) -> tuple[int, str, float]:
    size = round(29 + (data.panjang_kaki - 20) * 1.35)
    size = max(36, min(46, size))
    category = "sport" if data.aktivitas in ("Lari", "Olahraga") else "casual"
    return size, category, 0.72


def predict(data: PredictionIn) -> tuple[int, str, float]:
    if not MODEL_PATH.exists():
        return _fallback(data)
    bundle = joblib.load(MODEL_PATH)
    frame = pd.DataFrame([{
        "umur": data.umur,
        "jenis_kelamin": data.jenis_kelamin,
        "panjang_kaki": data.panjang_kaki,
        "aktivitas": data.aktivitas,
        "anggaran": data.anggaran,
    }])
    size = int(bundle["size_model"].predict(frame)[0])
    category = str(bundle["category_model"].predict(frame)[0])
    size_probability = float(max(bundle["size_model"].predict_proba(frame)[0]))
    category_probability = float(max(bundle["category_model"].predict_proba(frame)[0]))
    confidence = (size_probability + category_probability) / 2
    return size, category, confidence


@router.post("", response_model=PredictionOut, status_code=201)
def create_prediction(
    data: PredictionIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    size, category, confidence = predict(data)
    row = PredictionHistory(
        **data.model_dump(),
        user_id=user.id,
        ukuran_prediksi=size,
        kategori_prediksi=category,
        tingkat_keyakinan=round(confidence, 4),
        catatan="Model rekomendasi SoleMate",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("", response_model=list[PredictionOut])
def prediction_history(
    db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    query = db.query(PredictionHistory)
    if user.role != "admin":
        query = query.filter_by(user_id=user.id)
    return query.order_by(PredictionHistory.created_at.desc()).all()


@router.delete("/{prediction_id}")
def delete_prediction(
    prediction_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = db.get(PredictionHistory, prediction_id)
    if not row or (user.role != "admin" and row.user_id != user.id):
        raise HTTPException(404, "Riwayat prediksi tidak ditemukan")
    db.delete(row)
    db.commit()
    return {"message": "Riwayat prediksi berhasil dihapus"}


@router.get("/rekomendasi/{prediction_id}")
def recommended_products(
    prediction_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = db.get(PredictionHistory, prediction_id)
    if not row or (user.role != "admin" and row.user_id != user.id):
        raise HTTPException(404, "Riwayat prediksi tidak ditemukan")
    products = db.query(Product).filter_by(is_active=True).all()
    products.sort(key=lambda p: (p.category != row.kategori_prediksi, p.price))
    return {
        "produk": [
            {
                "id": p.id,
                "nama": p.name,
                "kategori": p.category,
                "harga": p.price,
                "stok": p.stock,
            }
            for p in products
        ]
    }
