from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from session.database_session import Base, engine
import app.models
from app.routers import auth, products, orders, reviews, admin, recommendations, pages
from app.models.product import Product
from authorization.settings import settings

BASE = Path(__file__).resolve().parent
app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="SoleMate shoe store and ML API",
)
app.mount("/static", StaticFiles(directory=str(BASE / "static")), name="static")


@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    # Demo catalogue makes a fresh installation usable; admin can edit/deactivate these items.
    from session.database_session import SessionLocal

    db = SessionLocal()
    try:
        if db.query(Product).count() == 0:
            samples = [
                (
                    "AeroRun Pro",
                    "Sepatu ringan untuk lari dan latihan.",
                    "sport",
                    899000,
                    25,
                ),
                (
                    "CourtFlex One",
                    "Stabil untuk aktivitas olahraga indoor.",
                    "sport",
                    749000,
                    18,
                ),
                (
                    "TrailMotion",
                    "Grip kuat untuk aktivitas luar ruang.",
                    "sport",
                    1099000,
                    12,
                ),
                (
                    "Daily Canvas",
                    "Sepatu casual untuk penggunaan harian.",
                    "casual",
                    429000,
                    30,
                ),
                (
                    "Urban Low",
                    "Siluet minimalis dengan bantalan nyaman.",
                    "casual",
                    599000,
                    20,
                ),
                (
                    "Street Classic",
                    "Gaya kasual untuk aktivitas sehari-hari.",
                    "casual",
                    529000,
                    22,
                ),
            ]
            for name, desc, cat, price, stock in samples:
                db.add(
                    Product(
                        name=name,
                        description=desc,
                        category=cat,
                        price=price,
                        stock=stock,
                    )
                )
            db.commit()
    finally:
        db.close()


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
):
    app.include_router(r)
