import secrets
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.models.order import Order, OrderItem
from app.models.product import Product
from app.models.user import User
from app.schemas.order import CheckoutIn, StatusIn
from authorization.auth import get_current_user, require_admin
from authorization.settings import settings
from session.database_session import get_db

router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.post("/checkout", status_code=201)
def checkout(
    data: CheckoutIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    ids = [i.product_id for i in data.items]
    if len(ids) != len(set(ids)):
        raise HTTPException(422, "Produk duplikat dalam keranjang")
    products = {
        p.id: p
        for p in db.query(Product)
        .filter(Product.id.in_(ids), Product.is_active == True)
        .with_for_update()
        .all()
    }
    if len(products) != len(ids):
        raise HTTPException(404, "Produk tidak ditemukan")
    total = 0
    lines = []
    for item in data.items:
        p = products[item.product_id]
        if p.stock < item.quantity:
            raise HTTPException(409, f"Stok {p.name} tidak mencukupi")
        total += p.price * item.quantity
        lines.append((p, item.quantity))
    order = Order(
        order_code="SM-" + secrets.token_hex(5).upper(),
        user_id=user.id,
        total=total,
        shipping_address=data.shipping_address.strip(),
    )
    db.add(order)
    db.flush()
    for p, q in lines:
        p.stock -= q
        db.add(
            OrderItem(
                order_id=order.id, product_id=p.id, quantity=q, unit_price=p.price
            )
        )
    db.commit()
    db.refresh(order)
    return {
        "order_code": order.order_code,
        "total": total,
        "status": order.status,
        "payment": {
            "method": "transfer_bank",
            "bank": settings.bank_name,
            "account_name": settings.bank_account_name,
            "account_number": settings.bank_account_number,
            "instruction": "Transfer sesuai total, lalu tunggu verifikasi administrator.",
        },
    }


@router.get("")
def my_orders(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(Order)
    if user.role != "admin":
        q = q.filter_by(user_id=user.id)
    return [
        {
            "id": o.id,
            "order_code": o.order_code,
            "user": o.user.name,
            "total": o.total,
            "status": o.status,
            "address": o.shipping_address,
            "tracking_number": o.tracking_number,
            "created_at": o.created_at,
            "items": [
                {
                    "product": i.product.name,
                    "quantity": i.quantity,
                    "unit_price": i.unit_price,
                }
                for i in o.items
            ],
        }
        for o in q.order_by(Order.created_at.desc()).all()
    ]


@router.patch("/{order_id}/status")
def update_status(
    order_id: int,
    data: StatusIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    allowed = {
        "awaiting_payment",
        "paid",
        "processing",
        "shipped",
        "completed",
        "cancelled",
    }
    if data.status not in allowed:
        raise HTTPException(422, "Status tidak valid")
    o = db.get(Order, order_id)
    if not o:
        raise HTTPException(404, "Pesanan tidak ditemukan")
    o.status = data.status
    o.tracking_number = data.tracking_number.strip()
    db.commit()
    return {"message": "Status pesanan diperbarui", "status": o.status}
