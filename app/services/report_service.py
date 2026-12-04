from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models.order import Order
from app.models.user import User
from app.models.product import Product
from app.models.review import Review


def sales_report(db: Session) -> bytes:
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    y = height - 45
    c.setFont("Helvetica-Bold", 16)
    c.drawString(40, y, "SoleMate — Laporan Transaksi")
    y -= 28
    c.setFont("Helvetica", 9)
    c.drawString(40, y, f"Total pesanan: {db.query(Order).count()}")
    y -= 18
    c.drawString(
        40,
        y,
        f"Total produk aktif: {db.query(Product).filter_by(is_active=True).count()}",
    )
    y -= 28
    c.setFont("Helvetica-Bold", 9)
    c.drawString(40, y, "Kode")
    c.drawString(145, y, "Tanggal")
    c.drawString(245, y, "Status")
    c.drawString(360, y, "Total (IDR)")
    y -= 15
    c.setFont("Helvetica", 8)
    for o in db.query(Order).order_by(Order.created_at.desc()).limit(500):
        if y < 45:
            c.showPage()
            y = height - 45
            c.setFont("Helvetica", 8)
        c.drawString(40, y, o.order_code[:18])
        c.drawString(145, y, str(o.created_at)[:16])
        c.drawString(245, y, o.status)
        c.drawRightString(450, y, f"{o.total:,}")
        y -= 13
    c.save()
    return buf.getvalue()


def product_sentiment_summary(db: Session, product_id: int):
    sentiment_counts = (
        db.query(Review.sentiment, func.count(Review.id))
        .filter(Review.product_id == product_id)
        .group_by(Review.sentiment)
        .all()
    )
    counts = dict(sentiment_counts)
    return {
        "positive": counts.get("positive", 0),
        "neutral": counts.get("neutral", 0),
        "negative": counts.get("negative", 0),
    }
