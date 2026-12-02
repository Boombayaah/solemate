from sqlalchemy.orm import Session

from app.models.review import Review
from app.services.ml_service import predict_sentiment


def create_review(
    db: Session,
    *,
    user_id: int,
    product_id: int,
    rating: int,
    comment: str,
) -> Review:
    clean_comment = comment.strip()
    review = Review(
        user_id=user_id,
        product_id=product_id,
        rating=rating,
        comment=clean_comment,
        sentiment=predict_sentiment(clean_comment, rating),
    )
    db.add(review)
    db.commit()
    return review
