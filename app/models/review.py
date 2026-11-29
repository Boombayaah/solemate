from sqlalchemy import Integer, ForeignKey, Text, DateTime, func, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from session.database_session import Base


class Review(Base):
    __tablename__ = "reviews"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str] = mapped_column(Text, nullable=False)
    sentiment: Mapped[str] = mapped_column(String(12), default="unknown")
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    user = relationship("User", back_populates="reviews")
    product = relationship("Product", back_populates="reviews")
