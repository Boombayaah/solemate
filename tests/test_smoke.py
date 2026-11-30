from fastapi.testclient import TestClient
from app.main import app


def test_health():
    with TestClient(app) as c:
        assert c.get("/health").status_code == 200


def test_public_pages():
    with TestClient(app) as c:
        assert c.get("/").status_code == 200
        assert c.get("/katalog").status_code == 200
        assert c.get("/prediksi", follow_redirects=False).status_code == 302
        assert c.get("/contact-us").status_code == 200


def test_prediction_api_requires_authentication():
    with TestClient(app) as c:
        assert c.get("/api/prediksi").status_code == 401


def test_product_photo_assets_are_served():
    image_paths = [
        "aerorun%20pro.jpg",
        "court%20flex%20one.jpg",
        "trail%20motion.jpg",
        "daily%20canvas.jpg",
        "urban%20low.jpg",
        "street%20classic.jpg",
        "pelari.jpg",
    ]
    with TestClient(app) as c:
        for image_path in image_paths:
            response = c.get(f"/static/images/products/{image_path}")
            assert response.status_code == 200
            assert response.headers["content-type"].startswith("image/")
