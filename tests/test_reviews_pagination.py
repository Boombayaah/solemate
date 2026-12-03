from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from authorization.auth import require_admin
from app.models.review import Review
from app.models.product import Product
from app.routers.reviews import list_reviews, router
from app.schemas.review import ReviewPage
from app.services.report_service import product_sentiment_summary
from session.database_session import get_db


def test_list_reviews_returns_only_requested_five_review_window():
    reviews = [
        SimpleNamespace(
            user=SimpleNamespace(name=f"Customer {index}"),
            rating=5,
            comment=f"Review {index}",
            sentiment="positive",
            created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        )
        for index in range(5)
    ]
    db = Mock()
    db.get.return_value = object()

    count_query = Mock()
    count_query.filter_by.return_value.count.return_value = 12

    reviews_query = Mock()
    (
        reviews_query.filter_by.return_value.order_by.return_value
        .offset.return_value.limit.return_value.all.return_value
    ) = reviews
    db.query.side_effect = [count_query, reviews_query]

    result = list_reviews(product_id=8, page=2, db=db, user=object())

    assert result["page"] == 2
    assert result["pages"] == 3
    assert result["page_size"] == 5
    assert result["total"] == 12
    assert len(ReviewPage.model_validate(result).reviews) == 5
    assert all("sentiment" not in review for review in result["reviews"])
    reviews_query.filter_by.return_value.order_by.return_value.offset.assert_called_once_with(
        5
    )
    reviews_query.filter_by.return_value.order_by.return_value.offset.return_value.limit.assert_called_once_with(
        5
    )
    db.get.assert_called_once_with(Product, 8)


def test_product_sentiment_summary_exposes_only_positive_and_negative():
    db = Mock()
    (
        db.query.return_value.filter.return_value.group_by.return_value.all.return_value
    ) = [("positive", 3), ("neutral", 4), ("negative", 2)]

    assert product_sentiment_summary(db, 8) == {"positive": 3, "negative": 2}


def test_classified_reviews_endpoint_is_admin_only():
    app = FastAPI()
    app.include_router(router)

    reviews = [
        SimpleNamespace(
            user=SimpleNamespace(name="Customer"),
            rating=1,
            comment="Not comfortable",
            sentiment="negative",
            created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        )
    ]
    db = Mock()
    db.get.return_value = object()

    count_query = Mock()
    count_query.filter_by.return_value.count.return_value = 1
    reviews_query = Mock()
    (
        reviews_query.filter_by.return_value.order_by.return_value
        .offset.return_value.limit.return_value.all.return_value
    ) = reviews
    db.query.side_effect = [count_query, reviews_query]
    app.dependency_overrides[get_db] = lambda: db

    def reject_admin():
        raise HTTPException(status_code=403, detail="Admin only")

    app.dependency_overrides[require_admin] = reject_admin

    with TestClient(app) as client:
        response = client.get("/api/products/8/reviews/admin")
        assert response.status_code == 403

        app.dependency_overrides[require_admin] = lambda: object()
        response = client.get("/api/products/8/reviews/admin")

    assert response.status_code == 200
    assert response.json()["reviews"][0]["sentiment"] == "negative"
