from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from authorization.auth import require_admin
from app.models.review import Review
from app.models.product import Product
from app.models.user import User
from app.routers.reviews import (
    list_reviews,
    list_reviews_for_admin,
    router,
    sentiment_detail,
)
from app.schemas.review import ReviewPage, SentimentDetail
from app.services.report_service import product_sentiment_summary
from session.database_session import Base, get_db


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


def test_product_sentiment_summary_includes_all_sentiment_counts():
    db = Mock()
    (
        db.query.return_value.filter.return_value.group_by.return_value.all.return_value
    ) = [("positive", 3), ("neutral", 4), ("negative", 2)]

    assert product_sentiment_summary(db, 8) == {
        "positive": 3,
        "neutral": 4,
        "negative": 2,
    }


def test_classified_reviews_endpoint_is_admin_only():
    app = FastAPI()
    app.include_router(router)

    db = Mock()
    db.get.return_value = object()
    app.dependency_overrides[get_db] = lambda: db

    def reject_admin():
        raise HTTPException(status_code=403, detail="Admin only")

    app.dependency_overrides[require_admin] = reject_admin

    with TestClient(app) as client:
        assert client.get("/api/products/8/reviews/admin").status_code == 403
        assert client.get("/api/products/8/sentiment/detail").status_code == 403
    app.dependency_overrides.clear()


def test_admin_review_query_parameters_are_validated():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: Mock()
    app.dependency_overrides[require_admin] = lambda: object()

    with TestClient(app) as client:
        invalid_queries = [
            "/api/products/8/reviews/admin?page=0",
            "/api/products/8/reviews/admin?sort=recent",
            "/api/products/8/reviews/admin?sentiment=unknown",
            "/api/products/0/reviews/admin",
        ]
        assert all(client.get(path).status_code == 422 for path in invalid_queries)
    app.dependency_overrides.clear()


def test_admin_review_filters_escape_wildcards_and_paginate_after_filtering():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        product = Product(name="Test Shoe", category="sport", price=100, stock=2)
        user = User(
            name="Customer",
            email="customer@example.test",
            password_hash="not-a-real-password-hash",
        )
        db.add_all([product, user])
        db.flush()
        for index in range(6):
            db.add(
                Review(
                    user_id=user.id,
                    product_id=product.id,
                    rating=(index % 5) + 1,
                    comment=f"target_100% review {index}",
                    sentiment="positive",
                    created_at=datetime(2026, 1, index + 1),
                )
            )
        db.add(
            Review(
                user_id=user.id,
                product_id=product.id,
                rating=5,
                comment="targetX100Y review should not match wildcard search",
                sentiment="positive",
                created_at=datetime(2026, 1, 7),
            )
        )
        db.commit()

        result = list_reviews_for_admin(
            product_id=product.id,
            page=2,
            q="target_100%",
            sentiment="positive",
            sort="oldest",
            db=db,
            admin=user,
        )

    assert result["total"] == 6
    assert result["pages"] == 2
    assert result["page"] == 2
    assert len(result["reviews"]) == 1
    assert result["reviews"][0]["comment"] == "target_100% review 5"


def test_sentiment_detail_aggregates_counts_without_loading_review_rows():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        product = Product(
            name="Test Shoe",
            category="casual",
            price=100,
            stock=2,
            image_url="/static/images/products/test.jpg",
        )
        user = User(
            name="Customer",
            email="aggregate@example.test",
            password_hash="not-a-real-password-hash",
        )
        db.add_all([product, user])
        db.flush()
        db.add_all(
            [
                Review(
                    user_id=user.id,
                    product_id=product.id,
                    rating=5,
                    comment="Good",
                    sentiment="positive",
                ),
                Review(
                    user_id=user.id,
                    product_id=product.id,
                    rating=3,
                    comment="Okay",
                    sentiment="neutral",
                ),
                Review(
                    user_id=user.id,
                    product_id=product.id,
                    rating=1,
                    comment="Bad",
                    sentiment="negative",
                ),
            ]
        )
        db.commit()

        result = sentiment_detail(product_id=product.id, db=db, admin=user)

    validated = SentimentDetail.model_validate(result)
    assert validated.product.name == "Test Shoe"
    assert result["total"] == 3
    assert result["sentiment"] == {"positive": 1, "neutral": 1, "negative": 1}
    assert result["ratings"] == {"1": 1, "2": 0, "3": 1, "4": 0, "5": 1}
