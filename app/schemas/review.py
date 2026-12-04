from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ReviewSentiment = Literal["positive", "negative", "neutral"]


class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = Field(min_length=3, max_length=1000)


class ReviewCreated(BaseModel):
    message: str


class ReviewItem(BaseModel):
    name: str
    rating: int
    comment: str
    created_at: datetime


class AdminReviewItem(ReviewItem):
    sentiment: ReviewSentiment


class ReviewPage(BaseModel):
    reviews: list[ReviewItem]
    page: int
    pages: int
    page_size: int
    total: int


class AdminReviewPage(BaseModel):
    reviews: list[AdminReviewItem]
    page: int
    pages: int
    page_size: int
    total: int


class ReviewSentimentSummary(BaseModel):
    positive: int
    neutral: int
    negative: int


class SentimentProduct(BaseModel):
    id: int
    name: str
    category: str
    image_url: str


class SentimentCounts(BaseModel):
    positive: int
    neutral: int
    negative: int


class SentimentDetail(BaseModel):
    product: SentimentProduct
    total: int
    sentiment: SentimentCounts
    ratings: dict[str, int]
