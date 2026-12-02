from typing import Literal

from pydantic import BaseModel, Field

ReviewSentiment = Literal["positive", "negative", "neutral"]


class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = Field(min_length=3, max_length=1000)


class ReviewCreated(BaseModel):
    message: str
    sentiment: ReviewSentiment
