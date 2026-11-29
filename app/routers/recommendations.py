from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.models.user import User
from app.models.product import Product
from app.models.order import Order, OrderItem
from authorization.auth import get_current_user
from session.database_session import get_db
from ai_model.inference.classification import recommend_category

router = APIRouter(prefix="/api/recommendations", tags=["machine-learning"])


@router.get("/me")
def recommendation(
    db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    age = user.age
    gender = user.gender
    city = user.city
    price = 100000
    units = 1
    # Derive purchase profile from existing transactions; otherwise use conservative defaults.
    recent = (
        db.query(OrderItem)
        .join(Order)
        .filter(Order.user_id == user.id)
        .order_by(Order.id.desc())
        .first()
    )
    if recent:
        price = recent.unit_price
        units = recent.quantity
    category, confidence = recommend_category(age, gender, city, price, units)
    products = db.query(Product).filter_by(is_active=True).all()
    products.sort(key=lambda p: (p.category != category, p.name))
    return {
        "recommended_category": category,
        "confidence": confidence,
        "products": [
            {
                "id": p.id,
                "name": p.name,
                "category": p.category,
                "price": p.price,
                "stock": p.stock,
                "description": p.description,
                "image_url": p.image_url,
            }
            for p in products
        ],
    }
