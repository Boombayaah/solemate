from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session
from app.models.order import Order, OrderItem
from app.models.product import Product
from app.models.review import Review
from app.models.user import User
from app.schemas.product import ProductOut
from app.services.report_service import sales_report
from ai_model.inference.clustering import refresh_customer_clusters
from authorization.auth import require_admin
from session.database_session import get_db

router = APIRouter(prefix="/api/admin", tags=["administrator"])


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    return {
        "orders": db.query(Order).count(),
        "revenue": sum(
            o.total for o in db.query(Order).filter(Order.status != "cancelled").all()
        ),
        "awaiting_payment": db.query(Order)
        .filter_by(status="awaiting_payment")
        .count(),
        "users": db.query(User).filter_by(role="user").count(),
    }


@router.get("/products", response_model=list[ProductOut])
def admin_products(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    return db.query(Product).order_by(Product.created_at.desc()).all()


@router.delete("/products/{product_id}")
def delete_product(
    product_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)
):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(404, "Produk tidak ditemukan")

    has_order_items = (
        db.query(OrderItem.id).filter_by(product_id=product_id).first() is not None
    )
    has_reviews = (
        db.query(Review.id).filter_by(product_id=product_id).first() is not None
    )
    if has_order_items or has_reviews:
        raise HTTPException(
            409,
            "Produk tidak dapat dihapus karena memiliki riwayat pesanan atau ulasan. "
            "Nonaktifkan produk untuk menyembunyikannya dari katalog.",
        )

    db.delete(product)
    db.commit()
    return {"message": "Produk berhasil dihapus."}


@router.patch("/products/{product_id}/activate", response_model=ProductOut)
def activate_product(
    product_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)
):
    p = db.get(Product, product_id)
    if not p:
        raise HTTPException(404, "Produk tidak ditemukan")
    p.is_active = True
    db.commit()
    db.refresh(p)
    return p


@router.get("/report.pdf")
def report(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    return Response(
        sales_report(db),
        media_type="application/pdf",
        headers={
            "Content-Disposition": "attachment; filename=solemate-sales-report.pdf"
        },
    )


@router.get("/clusters")
def clusters(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    return refresh_customer_clusters(db)
