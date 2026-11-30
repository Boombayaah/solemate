import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.models.order import Order, OrderItem
from app.models.product import Product
from app.models.user import User
from app.schemas.order import CheckoutIn
from authorization.auth import get_current_user, require_admin
from authorization.settings import settings
from session.database_session import get_db
from app.services.order_workflow import advance_due_order_statuses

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
        .order_by(Product.id)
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
        status="awaiting_payment",
        status_updated_at=datetime.now(timezone.utc),
    )
    db.add(order)
    db.flush()
    for product, quantity in lines:
        product.stock -= quantity
        db.add(
            OrderItem(
                order_id=order.id,
                product_id=product.id,
                quantity=quantity,
                unit_price=product.price,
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
    advance_due_order_statuses(db)
    q = db.query(Order)
    if user.role != "admin":
        q = q.filter_by(user_id=user.id)
    return [
        {
            "id": order.id,
            "order_code": order.order_code,
            "user": order.user.name,
            "total": order.total,
            "status": order.status,
            "address": order.shipping_address,
            "created_at": order.created_at,
            "items": [
                {
                    "product": item.product.name,
                    "quantity": item.quantity,
                    "unit_price": item.unit_price,
                }
                for item in order.items
            ],
        }
        for order in q.order_by(Order.created_at.desc()).all()
    ]


@router.post("/{order_id}/verify-payment")
def verify_payment(
    order_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(404, "Pesanan tidak ditemukan")
    if order.status != "awaiting_payment":
        raise HTTPException(
            409, "Pembayaran hanya dapat diverifikasi satu kali sebelum diproses"
        )

    updated = (
        db.query(Order)
        .filter(Order.id == order_id, Order.status == "awaiting_payment")
        .update(
            {
                Order.status: "paid",
                Order.status_updated_at: datetime.now(timezone.utc),
            },
            synchronize_session=False,
        )
    )
    if updated != 1:
        db.rollback()
        raise HTTPException(409, "Status pesanan telah berubah. Muat ulang halaman.")
    db.commit()
    return {"message": "Pembayaran berhasil diverifikasi", "status": "paid"}


@router.post("/{order_id}/cancel")
def cancel_order(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = db.get(Order, order_id)
    if order is None or (user.role != "admin" and order.user_id != user.id):
        raise HTTPException(404, "Pesanan tidak ditemukan")
    if order.status != "awaiting_payment":
        raise HTTPException(
            409, "Pesanan tidak dapat dibatalkan setelah pembayaran diverifikasi"
        )

    updated = (
        db.query(Order)
        .filter(Order.id == order_id, Order.status == "awaiting_payment")
        .update(
            {
                Order.status: "cancelled",
                Order.status_updated_at: datetime.now(timezone.utc),
            },
            synchronize_session=False,
        )
    )
    if updated != 1:
        db.rollback()
        raise HTTPException(409, "Status pesanan telah berubah. Muat ulang halaman.")

    items = db.query(OrderItem).filter(OrderItem.order_id == order_id).all()
    product_ids = {item.product_id for item in items}
    products = (
        db.query(Product)
        .filter(Product.id.in_(product_ids))
        .order_by(Product.id)
        .with_for_update()
        .all()
    )
    products_by_id = {product.id: product for product in products}
    if len(products_by_id) != len(product_ids):
        db.rollback()
        raise HTTPException(409, "Stok tidak dapat dipulihkan karena data produk berubah")
    for item in items:
        products_by_id[item.product_id].stock += item.quantity

    db.commit()
    return {"message": "Pesanan dibatalkan dan stok telah dipulihkan", "status": "cancelled"}
