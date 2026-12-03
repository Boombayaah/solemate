from math import ceil

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.models.review import Review
from app.models.product import Product
from app.models.user import User
from app.schemas.review import (
    AdminReviewPage,
    ReviewCreated,
    ReviewIn,
    ReviewPage,
    ReviewSentimentSummary,
)
from authorization.auth import get_current_user, require_admin
from session.database_session import get_db
from app.services.report_service import product_sentiment_summary
from app.services.review_service import create_review

router = APIRouter(prefix="/api/products", tags=["reviews"])
REVIEWS_PER_PAGE = 5


@router.post("/{product_id}/reviews", status_code=201, response_model=ReviewCreated)
def add_review(
    product_id: int,
    data: ReviewIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not db.get(Product, product_id):
        raise HTTPException(404, "Produk tidak ditemukan")
    # Plain text only: escaped by frontend; no file uploads or HTML rendering.
    create_review(
        db,
        user_id=user.id,
        product_id=product_id,
        rating=data.rating,
        comment=data.comment,
    )
    return {"message": "Ulasan tersimpan"}


def _review_window(db: Session, product_id: int, requested_page: int):
    total = db.query(Review).filter_by(product_id=product_id).count()
    pages = max(1, ceil(total / REVIEWS_PER_PAGE))
    page = min(requested_page, pages)
    rows = (
        db.query(Review)
        .filter_by(product_id=product_id)
        .order_by(Review.created_at.desc(), Review.id.desc())
        .offset((page - 1) * REVIEWS_PER_PAGE)
        .limit(REVIEWS_PER_PAGE)
        .all()
    )
    return rows, page, pages, total


def _review_page(rows: list[Review], page: int, pages: int, total: int):
    return {
        "page": page,
        "pages": pages,
        "page_size": REVIEWS_PER_PAGE,
        "total": total,
        "reviews": [
            {
                "name": review.user.name,
                "rating": review.rating,
                "comment": review.comment,
                "created_at": review.created_at,
            }
            for review in rows
        ],
    }


@router.get("/{product_id}/reviews", response_model=ReviewPage)
def list_reviews(
    product_id: int,
    page: int = Query(default=1, ge=1),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not db.get(Product, product_id):
        raise HTTPException(404, "Produk tidak ditemukan")
    rows, page, pages, total = _review_window(db, product_id, page)
    return _review_page(rows, page, pages, total)


@router.get("/{product_id}/reviews/admin", response_model=AdminReviewPage)
def list_reviews_for_admin(
    product_id: int,
    page: int = Query(default=1, ge=1),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    if not db.get(Product, product_id):
        raise HTTPException(404, "Produk tidak ditemukan")
    rows, page, pages, total = _review_window(db, product_id, page)
    result = _review_page(rows, page, pages, total)
    for item, review in zip(result["reviews"], rows):
        item["sentiment"] = review.sentiment
    return result


@router.get(
    "/{product_id}/sentiment", response_model=ReviewSentimentSummary
)
def sentiment(
    product_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)
):
    if not db.get(Product, product_id):
        raise HTTPException(404, "Produk tidak ditemukan")
    return product_sentiment_summary(db, product_id)
