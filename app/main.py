from pathlib import Path
import logging
from threading import Event, Thread
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError
from session.database_session import Base, engine
import app.models
from app.routers import auth, products, orders, reviews, admin, recommendations, pages, predictions
from app.models.product import Product
from app.services.order_workflow import advance_due_order_statuses
from authorization.settings import settings

BASE = Path(__file__).resolve().parent
logger = logging.getLogger(__name__)
_order_status_stop = Event()
_order_status_thread: Thread | None = None
app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="SoleMate shoe store and ML API",
)
app.mount("/static", StaticFiles(directory=str(BASE / "static")), name="static")


@app.on_event("startup")
def startup():
    global _order_status_thread
    Base.metadata.create_all(bind=engine)
    prediction_columns = {
        column["name"] for column in inspect(engine).get_columns("riwayat_prediksi_ai")
    }
    if "user_id" not in prediction_columns:
        with engine.begin() as connection:
            connection.execute(
                text("ALTER TABLE riwayat_prediksi_ai ADD COLUMN user_id INTEGER")
            )
    order_columns = {column["name"] for column in inspect(engine).get_columns("orders")}
    if "status_updated_at" not in order_columns:
        if engine.dialect.name == "sqlite":
            column_type = "TIMESTAMP NOT NULL DEFAULT '1970-01-01 00:00:00'"
        elif engine.dialect.name == "postgresql":
            column_type = "TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP"
        else:
            column_type = "TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP"
        with engine.begin() as connection:
            connection.execute(
                text(f"ALTER TABLE orders ADD COLUMN status_updated_at {column_type}")
            )
            if engine.dialect.name == "sqlite":
                connection.execute(
                    text("UPDATE orders SET status_updated_at = CURRENT_TIMESTAMP")
                )
    # Demo catalogue makes a fresh installation usable; admin can edit/deactivate these items.
    from session.database_session import SessionLocal

    db = SessionLocal()
    try: # TODO: Hapus sample data ini, ganti langsung yang konek ke database
        if db.query(Product).count() == 0:
            samples = [
                (
                    "AeroRun Pro",
                    "Sepatu ringan untuk lari dan latihan.",
                    "sport",
                    899000,
                    25,
                    "/static/images/products/aerorun%20pro.jpg",
                ),
                (
                    "CourtFlex One",
                    "Stabil untuk aktivitas olahraga indoor.",
                    "sport",
                    749000,
                    18,
                    "/static/images/products/court%20flex%20one.jpg",
                ),
                (
                    "TrailMotion",
                    "Grip kuat untuk aktivitas luar ruang.",
                    "sport",
                    1099000,
                    12,
                    "/static/images/products/trail%20motion.jpg",
                ),
                (
                    "Daily Canvas",
                    "Sepatu casual untuk penggunaan harian.",
                    "casual",
                    429000,
                    30,
                    "/static/images/products/daily%20canvas.jpg",
                ),
                (
                    "Urban Low",
                    "Siluet minimalis dengan bantalan nyaman.",
                    "casual",
                    599000,
                    20,
                    "/static/images/products/urban%20low.jpg",
                ),
                (
                    "Street Classic",
                    "Gaya kasual untuk aktivitas sehari-hari.",
                    "casual",
                    529000,
                    22,
                    "/static/images/products/street%20classic.jpg",
                ),
            ]
            for name, desc, cat, price, stock, image_url in samples:
                db.add(
                    Product(
                        name=name,
                        description=desc,
                        category=cat,
                        price=price,
                        stock=stock,
                        image_url=image_url,
                    )
                )
            db.commit()
        else:
            default_images = {
                "sport": "/static/images/products/aerorun%20pro.jpg",
                "casual": "/static/images/products/daily%20canvas.jpg",
            }
            product_images = {
                "AeroRun Pro": "/static/images/products/aerorun%20pro.jpg",
                "CourtFlex One": "/static/images/products/court%20flex%20one.jpg",
                "TrailMotion": "/static/images/products/trail%20motion.jpg",
                "Daily Canvas": "/static/images/products/daily%20canvas.jpg",
                "Urban Low": "/static/images/products/urban%20low.jpg",
                "Street Classic": "/static/images/products/street%20classic.jpg",
            }
            previous_default_images = {
                "",
                "/static/images/products/pelari.jpg",
                "/static/images/products/sepatu-olahraga.jpg",
                "/static/images/products/sepatu-kasual.jpg",
                "/static/images/products/court%20flex%20one.webp",
                "/static/images/products/aerorun%20pro.png",
                "/static/images/products/court%20flex%20one.png",
                "/static/images/products/trail%20motion.png",
                "/static/images/products/daily%20canvas.png",
                "/static/images/products/urban%20low.png",
                "/static/images/products/street%20classic.png",
            }
            images_updated = False
            for product in db.query(Product).all():
                if product.image_url in previous_default_images:
                    product.image_url = product_images.get(
                        product.name,
                        default_images.get(product.category, default_images["sport"]),
                    )
                    images_updated = True
            if images_updated:
                db.commit()
    finally:
        db.close()
    _order_status_stop.clear()
    if _order_status_thread is None or not _order_status_thread.is_alive():
        _order_status_thread = Thread(
            target=_run_order_status_worker,
            name="solemate-order-status",
            daemon=True,
        )
        _order_status_thread.start()


def _run_order_status_worker():
    from session.database_session import SessionLocal

    while not _order_status_stop.wait(1):
        try:
            with SessionLocal() as db:
                advance_due_order_statuses(db)
        except SQLAlchemyError:
            logger.exception("Gagal memperbarui status pesanan otomatis")


@app.on_event("shutdown")
def shutdown():
    _order_status_stop.set()
    if _order_status_thread is not None:
        _order_status_thread.join(timeout=3)


@app.get("/health")
def health():
    return {"status": "ok", "environment": settings.environment}


for r in (
    pages.router,
    auth.router,
    products.router,
    orders.router,
    reviews.router,
    admin.router,
    recommendations.router,
    predictions.router,
):
    app.include_router(r)
