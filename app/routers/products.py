from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.models.product import Product
from app.models.user import User
from app.schemas.product import ProductIn, ProductOut
from authorization.auth import get_current_user, require_admin
from session.database_session import get_db

router = APIRouter(prefix="/api/products", tags=["products"])


@router.get("", response_model=list[ProductOut])
def products(
    category: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = db.query(Product).filter_by(is_active=True)
    if category in ("sport", "casual"):
        q = q.filter_by(category=category)
    return q.order_by(Product.created_at.desc()).all()


@router.get("/{product_id}", response_model=ProductOut)
def get_product(
    product_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    p = db.get(Product, product_id)
    if not p or (not p.is_active and user.role != "admin"):
        raise HTTPException(404, "Produk tidak ditemukan")
    return p


@router.post("", response_model=ProductOut, status_code=201)
def create_product(
    data: ProductIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)
):
    if data.category not in ("sport", "casual"):
        raise HTTPException(422, "Kategori harus sport atau casual")
    p = Product(**data.model_dump())
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


@router.patch("/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int,
    data: ProductIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    p = db.get(Product, product_id)
    if not p:
        raise HTTPException(404, "Produk tidak ditemukan")
    if data.category not in ("sport", "casual"):
        raise HTTPException(422, "Kategori tidak valid")
    for k, v in data.model_dump().items():
        setattr(p, k, v)
    db.commit()
    db.refresh(p)
    return p


@router.delete("/{product_id}")
def delete_product(
    product_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)
):
    p = db.get(Product, product_id)
    if not p:
        raise HTTPException(404, "Produk tidak ditemukan")
    p.is_active = False
    db.commit()
    return {"message": "Produk dinonaktifkan"}
