from math import ceil
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy import func, or_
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
    SentimentDetail,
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


def _admin_reviews_query(
    db: Session,
    product_id: int,
    q: str | None,
    sentiment: str | None,
):
    query = (
        db.query(Review)
        .join(User, Review.user_id == User.id)
        .filter(Review.product_id == product_id)
    )
    if q:
        escaped_q = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped_q}%"
        query = query.filter(
            or_(
                User.name.ilike(pattern, escape="\\"),
                Review.comment.ilike(pattern, escape="\\"),
            )
        )
    if sentiment:
        query = query.filter(Review.sentiment == sentiment)
    return query


@router.get("/{product_id}/reviews", response_model=ReviewPage)
def list_reviews(
    product_id: int = Path(ge=1),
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
    product_id: int = Path(ge=1),
    page: int = Query(default=1, ge=1),
    q: str | None = Query(default=None, max_length=160),
    sentiment: Literal["positive", "neutral", "negative"] | None = Query(
        default=None
    ),
    sort: Literal["newest", "oldest"] = Query(default="newest"),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    if not db.get(Product, product_id):
        raise HTTPException(404, "Produk tidak ditemukan")
    query = _admin_reviews_query(db, product_id, q, sentiment)
    total = query.count()
    pages = max(1, ceil(total / REVIEWS_PER_PAGE))
    page = min(page, pages)
    order = (
        (Review.created_at.asc(), Review.id.asc())
        if sort == "oldest"
        else (Review.created_at.desc(), Review.id.desc())
    )
    rows = (
        query.order_by(*order)
        .offset((page - 1) * REVIEWS_PER_PAGE)
        .limit(REVIEWS_PER_PAGE)
        .all()
    )
    result = _review_page(rows, page, pages, total)
    for item, review in zip(result["reviews"], rows):
        item["sentiment"] = review.sentiment
    return result


@router.get(
    "/{product_id}/sentiment", response_model=ReviewSentimentSummary
)
def sentiment(
    product_id: int = Path(ge=1),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    if not db.get(Product, product_id):
        raise HTTPException(404, "Produk tidak ditemukan")
    return product_sentiment_summary(db, product_id)


@router.get("/{product_id}/sentiment/detail", response_model=SentimentDetail)
def sentiment_detail(
    product_id: int = Path(ge=1),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(404, "Produk tidak ditemukan")

    sentiment_rows = (
        db.query(Review.sentiment, func.count(Review.id))
        .filter(Review.product_id == product_id)
        .group_by(Review.sentiment)
        .all()
    )
    rating_rows = (
        db.query(Review.rating, func.count(Review.id))
        .filter(Review.product_id == product_id)
        .group_by(Review.rating)
        .all()
    )
    sentiment_counts = dict(sentiment_rows)
    rating_counts = dict(rating_rows)

    return {
        "product": {
            "id": product.id,
            "name": product.name,
            "category": product.category,
            "image_url": product.image_url,
        },
        "total": db.query(Review).filter(Review.product_id == product_id).count(),
        "sentiment": {
            "positive": sentiment_counts.get("positive", 0),
            "neutral": sentiment_counts.get("neutral", 0),
            "negative": sentiment_counts.get("negative", 0),
        },
        "ratings": {str(rating): rating_counts.get(rating, 0) for rating in range(1, 6)},
    }
