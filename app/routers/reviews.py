from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.models.review import Review
from app.models.product import Product
from app.models.user import User
from app.schemas.review import ReviewIn
from authorization.auth import get_current_user, require_admin
from session.database_session import get_db
from ai_model.inference.comments_segmenting import predict_sentiment
from app.services.report_service import product_sentiment_summary

router = APIRouter(prefix="/api/products", tags=["reviews"])


@router.post("/{product_id}/reviews", status_code=201)
def add_review(
    product_id: int,
    data: ReviewIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not db.get(Product, product_id):
        raise HTTPException(404, "Produk tidak ditemukan")
    # Plain text only: escaped by frontend; no file uploads or HTML rendering.
    sentiment = predict_sentiment(data.comment, data.rating)
    r = Review(
        user_id=user.id,
        product_id=product_id,
        rating=data.rating,
        comment=data.comment.strip(),
        sentiment=sentiment,
    )
    db.add(r)
    db.commit()
    return {"message": "Ulasan tersimpan", "sentiment": sentiment}


@router.get("/{product_id}/reviews")
def list_reviews(
    product_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not db.get(Product, product_id):
        raise HTTPException(404, "Produk tidak ditemukan")
    rows = (
        db.query(Review)
        .filter_by(product_id=product_id)
        .order_by(Review.created_at.desc())
        .all()
    )
    return {
        "summary": product_sentiment_summary(db, product_id),
        "reviews": [
            {
                "name": r.user.name,
                "rating": r.rating,
                "comment": r.comment,
                "sentiment": r.sentiment,
                "created_at": r.created_at,
            }
            for r in rows
        ],
    }


@router.get("/{product_id}/sentiment")
def sentiment(
    product_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)
):
    if not db.get(Product, product_id):
        raise HTTPException(404, "Produk tidak ditemukan")
    return product_sentiment_summary(db, product_id)
