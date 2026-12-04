import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from io import BytesIO
from pathlib import Path

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class TestSoleMateRBACAndFlows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.TemporaryDirectory()
        cls.db_path = Path(cls.tmpdir.name) / "test_solemate.db"
        cls.port = _free_port()
        cls.base = f"http://127.0.0.1:{cls.port}"

        env = os.environ.copy()
        env["DEBUG"] = "false"
        env["ENVIRONMENT"] = "development"
        env["SECRET_KEY"] = "test-secret-key-for-rbac-verification-only"
        env["DATABASE_URL"] = f"sqlite:///{cls.db_path.as_posix()}"
        cls.env = env

        cls.proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(cls.port),
            ],
            cwd=str(ROOT),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        # Wait for server readiness
        deadline = time.time() + 25
        while time.time() < deadline:
            try:
                r = requests.get(f"{cls.base}/health", timeout=1)
                if r.status_code == 200:
                    break
            except Exception:
                time.sleep(0.3)
        else:
            cls.tearDownClass()
            raise RuntimeError("Test server failed to start")

        # Create an admin user directly in the test DB
        script = (
            "from session.database_session import SessionLocal; "
            "from app.models.user import User; "
            "from authorization.auth import hash_password; "
            "db = SessionLocal(); "
            "db.add(User(name='Admin Test', email='admin@example.com', "
            "password_hash=hash_password('AdminPass123!'), role='admin')); "
            "db.commit(); db.close()"
        )
        res = subprocess.run(
            [sys.executable, "-c", script],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            cls.tearDownClass()
            raise RuntimeError(f"Failed to seed admin: {res.stderr}")

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "proc") and cls.proc.poll() is None:
            cls.proc.terminate()
            try:
                cls.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                cls.proc.kill()
        if hasattr(cls, "tmpdir"):
            cls.tmpdir.cleanup()

    def test_01_unauthenticated_redirects_and_401(self):
        # Health & auth pages
        self.assertEqual(requests.get(f"{self.base}/health").status_code, 200)
        self.assertEqual(requests.get(f"{self.base}/login").status_code, 200)
        signup_page = requests.get(f"{self.base}/signup")
        self.assertEqual(signup_page.status_code, 200)
        self.assertIn(
            'id="signup-age" name="age" type="number" min="15" max="100" required',
            signup_page.text,
        )
        self.assertIn(
            '<option value="" selected disabled>Pilih jenis kelamin</option>',
            signup_page.text,
        )

        # Protected HTML pages redirect to /login
        protected_pages = [
            "/dashboard",
            "/products",
            "/products/1",
            "/cart",
            "/checkout",
            "/orders",
            "/profile",
            "/prediksi",
            "/admin/dashboard",
            "/admin/products",
            "/admin/orders",
            "/admin/shipping",
            "/admin/reports",
            "/admin/customers",
            "/admin/sentiment",
        ]
        for path in protected_pages:
            r = requests.get(f"{self.base}{path}", allow_redirects=False)
            self.assertEqual(
                r.status_code, 302, f"{path} should redirect when unauthenticated"
            )
            self.assertTrue(
                r.headers["location"].endswith("/login"),
                f"{path} redirected to {r.headers['location']}",
            )

        # Protected APIs return 401
        protected_apis = [
            ("GET", "/api/auth/me"),
            ("GET", "/api/products"),
            ("GET", "/api/orders"),
            ("GET", "/api/prediksi"),
            ("GET", "/api/recommendations/me"),
            ("GET", "/api/admin/dashboard"),
            ("GET", "/api/admin/products"),
            ("GET", "/api/admin/clusters"),
            ("GET", "/api/admin/report.pdf"),
        ]
        for method, path in protected_apis:
            r = requests.request(method, f"{self.base}{path}")
            self.assertEqual(r.status_code, 401, f"{method} {path} should return 401")

        # Invalid token returns 401
        r = requests.get(
            f"{self.base}/api/auth/me",
            headers={"Authorization": "Bearer invalid.jwt.token"},
        )
        self.assertEqual(r.status_code, 401)

    def test_02_registration_role_lock_and_user_rbac(self):
        incomplete_registration = requests.post(
            f"{self.base}/api/auth/register",
            json={
                "name": "Budi Santoso",
                "email": "budi@example.com",
                "password": "UserPassword123!",
            },
        )
        self.assertEqual(incomplete_registration.status_code, 422)

        # Attempt to pass role='admin' in registration payload: must be ignored and set to 'user'
        r = requests.post(
            f"{self.base}/api/auth/register",
            json={
                "name": "Budi Santoso",
                "email": "budi@example.com",
                "password": "UserPassword123!",
                "confirm_password": "UserPassword123!",
                "age": 28,
                "gender": "man",
                "city": "Jakarta",
                "role": "admin",
            },
        )
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["role"], "user")

        # Register second user for ownership isolation test
        r2 = requests.post(
            f"{self.base}/api/auth/register",
            json={
                "name": "Siti Aminah",
                "email": "siti@example.com",
                "password": "UserPassword123!",
                "confirm_password": "UserPassword123!",
                "age": 24,
                "gender": "woman",
                "city": "Bandung",
            },
        )
        self.assertEqual(r2.status_code, 201)

        # Login as Budi using session (cookies)
        s_budi = requests.Session()
        login_r = s_budi.post(
            f"{self.base}/api/auth/login",
            json={"email": "budi@example.com", "password": "UserPassword123!"},
        )
        self.assertEqual(login_r.status_code, 200)
        self.assertIn("solemate_access_token", s_budi.cookies)

        for path, active_link in [
            ("/", 'href="/"'),
            ("/katalog", 'href="/katalog"'),
            ("/prediksi", 'href="/prediksi"'),
        ]:
            page = s_budi.get(f"{self.base}{path}", allow_redirects=False)
            self.assertEqual(page.status_code, 200, f"Authenticated user should access {path}")
            self.assertIn("Budi Santoso", page.text)
            self.assertIn("Keluar", page.text)
            self.assertIn(active_link, page.text)

        catalog_page = s_budi.get(f"{self.base}/katalog")
        self.assertIn('id="search-input"', catalog_page.text)
        self.assertIn('id="category-filter"', catalog_page.text)
        self.assertIn('id="price-filter"', catalog_page.text)
        self.assertIn('id="recommended-products-grid"', catalog_page.text)
        self.assertIn('id="products-grid"', catalog_page.text)
        self.assertLess(
            catalog_page.text.index('id="recommended-products-grid"'),
            catalog_page.text.index("Seluruh Produk"),
        )
        self.assertLess(
            catalog_page.text.index("Seluruh Produk"),
            catalog_page.text.index('id="search-input"'),
        )
        self.assertLess(
            catalog_page.text.index('id="search-input"'),
            catalog_page.text.index('id="products-grid"'),
        )
        self.assertIn('href="/profile">Budi Santoso</a>', catalog_page.text)
        self.assertIn('class="nav-dropdown"', catalog_page.text)
        self.assertNotIn(">Dasbor</a>", catalog_page.text)
        self.assertIn('href="/cart"', catalog_page.text)
        self.assertIn('href="/orders"', catalog_page.text)

        dashboard_page = s_budi.get(
            f"{self.base}/dashboard", allow_redirects=False
        )
        self.assertEqual(dashboard_page.status_code, 302)
        self.assertTrue(dashboard_page.headers["location"].endswith("/katalog"))

        prediction_page = s_budi.get(f"{self.base}/prediksi")
        self.assertIn(
            'id="umur" name="umur" type="number" min="15" max="100" required',
            prediction_page.text,
        )
        self.assertIn(
            'id="panjang_kaki" name="panjang_kaki" type="number" min="20" max="32" step="0.1" required',
            prediction_page.text,
        )
        self.assertIn(
            'id="anggaran" name="anggaran" type="number" min="100000" max="10000000" step="10000" required',
            prediction_page.text,
        )
        self.assertIn(
            '<option value="" selected disabled>Pilih jenis kelamin</option>',
            prediction_page.text,
        )
        self.assertIn(
            '<option value="" selected disabled>Pilih aktivitas</option>',
            prediction_page.text,
        )

        contact_page = s_budi.get(f"{self.base}/contact-us")
        for value in ["Fernando", "32240137", "Jap Cong Ho", "32240142", "5PIF3"]:
            self.assertIn(value, contact_page.text)

        product_images = {
            product["name"]: product["image_url"]
            for product in s_budi.get(f"{self.base}/api/products").json()
        }
        self.assertEqual(
            product_images,
            {
                "AeroRun Pro": "/static/images/products/aerorun%20pro.jpg",
                "CourtFlex One": "/static/images/products/court%20flex%20one.jpg",
                "TrailMotion": "/static/images/products/trail%20motion.jpg",
                "Daily Canvas": "/static/images/products/daily%20canvas.jpg",
                "Urban Low": "/static/images/products/urban%20low.jpg",
                "Street Classic": "/static/images/products/street%20classic.jpg",
            },
        )

        # All user pages accessible
        for path in [
            "/products",
            "/products/1",
            "/cart",
            "/checkout",
            "/orders",
            "/profile",
            "/prediksi",
        ]:
            pr = s_budi.get(f"{self.base}{path}", allow_redirects=False)
            self.assertEqual(pr.status_code, 200, f"User should access {path}")

        # All admin pages MUST return 403 for regular user
        for path in [
            "/admin/dashboard",
            "/admin/products",
            "/admin/orders",
            "/admin/shipping",
            "/admin/reports",
            "/admin/customers",
            "/admin/sentiment",
        ]:
            ar = s_budi.get(f"{self.base}{path}", allow_redirects=False)
            self.assertEqual(
                ar.status_code, 403, f"Regular user must get 403 on {path}"
            )

        # All admin APIs MUST return 403 for regular user
        for method, path in [
            ("GET", "/api/admin/dashboard"),
            ("GET", "/api/admin/products"),
            ("GET", "/api/admin/clusters"),
            ("GET", "/api/admin/report.pdf"),
            ("GET", "/api/products/1/sentiment"),
            ("DELETE", "/api/products/1"),
        ]:
            ar = s_budi.request(method, f"{self.base}{path}")
            self.assertEqual(
                ar.status_code, 403, f"Regular user must get 403 on {method} {path}"
            )

        # Profile update works and cannot escalate role
        up = s_budi.patch(
            f"{self.base}/api/auth/me",
            json={
                "name": "Budi Updated",
                "age": 29,
                "gender": "man",
                "city": "Surabaya",
                "role": "admin",
            },
        )
        self.assertEqual(up.status_code, 200)
        self.assertEqual(up.json()["role"], "user")
        self.assertEqual(up.json()["city"], "Surabaya")

        # Recommendation + checkout + review flow
        rec = s_budi.get(f"{self.base}/api/recommendations/me")
        self.assertEqual(rec.status_code, 200)
        self.assertIn(rec.json()["recommended_category"], ("sport", "casual"))
        prod_id = rec.json()["products"][0]["id"]
        stock_before = next(
            product["stock"]
            for product in s_budi.get(f"{self.base}/api/products").json()
            if product["id"] == prod_id
        )

        co = s_budi.post(
            f"{self.base}/api/orders/checkout",
            json={
                "items": [{"product_id": prod_id, "quantity": 2}],
                "shipping_address": "Jl. Merdeka No. 10, Jakarta",
            },
        )
        self.assertEqual(co.status_code, 201)
        order_code = co.json()["order_code"]

        # Budi sees his order
        my_orders = s_budi.get(f"{self.base}/api/orders").json()
        cancelled_order = next(o for o in my_orders if o["order_code"] == order_code)
        self.assertEqual(
            s_budi.post(
                f"{self.base}/api/orders/{cancelled_order['id']}/verify-payment"
            ).status_code,
            403,
        )

        # Siti does NOT see Budi's order
        s_siti = requests.Session()
        s_siti.post(
            f"{self.base}/api/auth/login",
            json={"email": "siti@example.com", "password": "UserPassword123!"},
        )
        siti_orders = s_siti.get(f"{self.base}/api/orders").json()
        self.assertFalse(any(o["order_code"] == order_code for o in siti_orders))
        self.assertEqual(
            s_siti.post(
                f"{self.base}/api/orders/{cancelled_order['id']}/cancel"
            ).status_code,
            404,
        )
        self.assertEqual(
            s_budi.post(
                f"{self.base}/api/orders/{cancelled_order['id']}/cancel"
            ).status_code,
            200,
        )
        self.assertEqual(
            s_budi.post(
                f"{self.base}/api/orders/{cancelled_order['id']}/cancel"
            ).status_code,
            409,
        )
        stock_after_cancel = next(
            product["stock"]
            for product in s_budi.get(f"{self.base}/api/products").json()
            if product["id"] == prod_id
        )
        self.assertEqual(stock_after_cancel, stock_before)

        # A separate unpaid order remains available for payment verification.
        payment_order = s_budi.post(
            f"{self.base}/api/orders/checkout",
            json={
                "items": [{"product_id": prod_id, "quantity": 2}],
                "shipping_address": "Jl. Merdeka No. 10, Jakarta",
            },
        )
        self.assertEqual(payment_order.status_code, 201)
        payment_order_code = payment_order.json()["order_code"]
        payment_order_data = next(
            o
            for o in s_budi.get(f"{self.base}/api/orders").json()
            if o["order_code"] == payment_order_code
        )
        self.__class__.payment_order_id = payment_order_data["id"]

        # Review creation & listing
        rev = s_budi.post(
            f"{self.base}/api/products/{prod_id}/reviews",
            json={"rating": 5, "comment": "Sepatu sangat nyaman dipakai lari pagi!"},
        )
        self.assertEqual(rev.status_code, 201)
        self.assertEqual(rev.json(), {"message": "Ulasan tersimpan"})

        # AI prediction history supports create, read, and delete.
        prediction = s_budi.post(
            f"{self.base}/api/prediksi",
            json={
                "umur": 28,
                "jenis_kelamin": "Laki-laki",
                "panjang_kaki": 26,
                "aktivitas": "Lari",
                "anggaran": 800000,
            },
        )
        self.assertEqual(prediction.status_code, 201)
        prediction_id = prediction.json()["id"]
        history = s_budi.get(f"{self.base}/api/prediksi")
        self.assertTrue(any(row["id"] == prediction_id for row in history.json()))
        siti_history = s_siti.get(f"{self.base}/api/prediksi")
        self.assertFalse(any(row["id"] == prediction_id for row in siti_history.json()))
        self.assertEqual(
            s_siti.delete(f"{self.base}/api/prediksi/{prediction_id}").status_code,
            404,
        )
        self.assertEqual(
            s_siti.get(
                f"{self.base}/api/prediksi/rekomendasi/{prediction_id}"
            ).status_code,
            404,
        )
        self.assertEqual(
            s_budi.delete(f"{self.base}/api/prediksi/{prediction_id}").status_code,
            200,
        )
        admin_visible_prediction = s_budi.post(
            f"{self.base}/api/prediksi",
            json={
                "umur": 28,
                "jenis_kelamin": "Laki-laki",
                "panjang_kaki": 26,
                "aktivitas": "Lari",
                "anggaran": 800000,
            },
        )
        self.assertEqual(admin_visible_prediction.status_code, 201)
        self.__class__.admin_visible_prediction_id = admin_visible_prediction.json()[
            "id"
        ]

        # Logout clears session
        lo = s_budi.post(f"{self.base}/api/auth/logout")
        self.assertEqual(lo.status_code, 200)
        after_lo = s_budi.get(f"{self.base}/dashboard", allow_redirects=False)
        self.assertEqual(after_lo.status_code, 302)

    def test_03_admin_access_and_operations(self):
        s_admin = requests.Session()
        r = s_admin.post(
            f"{self.base}/api/auth/login",
            json={"email": "admin@example.com", "password": "AdminPass123!"},
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["user"]["role"], "admin")
        prediction_history = s_admin.get(f"{self.base}/api/prediksi")
        self.assertTrue(
            any(
                row["id"] == self.admin_visible_prediction_id
                for row in prediction_history.json()
            )
        )
        self.assertEqual(
            s_admin.delete(
                f"{self.base}/api/prediksi/{self.admin_visible_prediction_id}"
            ).status_code,
            200,
        )

        # All admin HTML pages accessible
        for path in [
            "/admin/dashboard",
            "/admin/products",
            "/admin/orders",
            "/admin/reports",
            "/admin/customers",
            "/admin/sentiment",
        ]:
            pr = s_admin.get(f"{self.base}{path}", allow_redirects=False)
            self.assertEqual(pr.status_code, 200, f"Admin should access {path}")
        shipping_redirect = s_admin.get(
            f"{self.base}/admin/shipping", allow_redirects=False
        )
        self.assertEqual(shipping_redirect.status_code, 302)
        self.assertTrue(
            shipping_redirect.headers["location"].endswith("/admin/orders")
        )

        orders_page = s_admin.get(f"{self.base}/admin/orders")
        self.assertIn('class="brand admin-brand"', orders_page.text)
        self.assertIn('class="admin-brand-label">admin</span>', orders_page.text)
        self.assertIn('href="/admin/reports">Laporan</a>', orders_page.text)
        self.assertIn(
            'href="/admin/customers">Segmentasi Pelanggan</a>', orders_page.text
        )
        self.assertIn("Menunggu Pembayaran", orders_page.text)
        self.assertIn("Pembayaran Terverifikasi", orders_page.text)
        self.assertNotIn(">awaiting_payment<", orders_page.text)

        s_budi = requests.Session()
        s_budi.post(
            f"{self.base}/api/auth/login",
            json={"email": "budi@example.com", "password": "UserPassword123!"},
        )
        available_product = s_budi.get(f"{self.base}/api/products").json()[0]
        stock_before_admin_cancel = available_product["stock"]
        admin_cancel_checkout = s_budi.post(
            f"{self.base}/api/orders/checkout",
            json={
                "items": [{"product_id": available_product["id"], "quantity": 1}],
                "shipping_address": "Jl. Merdeka No. 10, Jakarta",
            },
        )
        self.assertEqual(admin_cancel_checkout.status_code, 201)
        admin_cancel_code = admin_cancel_checkout.json()["order_code"]
        admin_cancel_order = next(
            order
            for order in s_budi.get(f"{self.base}/api/orders").json()
            if order["order_code"] == admin_cancel_code
        )
        self.assertEqual(
            s_admin.post(
                f"{self.base}/api/orders/{admin_cancel_order['id']}/cancel"
            ).status_code,
            200,
        )
        stock_after_admin_cancel = next(
            product["stock"]
            for product in s_budi.get(f"{self.base}/api/products").json()
            if product["id"] == available_product["id"]
        )
        self.assertEqual(stock_after_admin_cancel, stock_before_admin_cancel)

        # Admin dashboard, clusters, PDF report, sentiment
        self.assertEqual(
            s_admin.get(f"{self.base}/api/admin/dashboard").status_code, 200
        )
        self.assertEqual(
            s_admin.get(f"{self.base}/api/admin/clusters").status_code, 200
        )
        pdf = s_admin.get(f"{self.base}/api/admin/report.pdf")
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf.headers["content-type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF"))

        # Admin product create -> update -> deactivate -> activate
        cp = s_admin.post(
            f"{self.base}/api/products",
            json={
                "name": "Admin Runner",
                "description": "Test shoe",
                "category": "sport",
                "price": 650000,
                "stock": 10,
            },
        )
        self.assertEqual(cp.status_code, 201)
        pid = cp.json()["id"]

        image_buffer = BytesIO()
        Image.new("RGB", (4, 4), "green").save(image_buffer, format="PNG")
        image_bytes = image_buffer.getvalue()
        upload = s_admin.post(
            f"{self.base}/api/products/upload-image",
            files={"file": ("shoe.png", image_bytes, "image/png")},
        )
        self.assertEqual(upload.status_code, 201)
        uploaded_url = upload.json()["image_url"]
        uploaded_file = (
            ROOT
            / "app"
            / "static"
            / "images"
            / "products"
            / "uploads"
            / uploaded_url.rsplit("/", 1)[-1]
        )
        try:
            self.assertTrue(uploaded_file.is_file())
            self.assertEqual(
                requests.get(f"{self.base}{uploaded_url}").status_code, 200
            )
            self.assertEqual(
                s_budi.post(
                    f"{self.base}/api/products/upload-image",
                    files={"file": ("shoe.png", image_bytes, "image/png")},
                ).status_code,
                403,
            )
            self.assertEqual(
                s_admin.post(
                    f"{self.base}/api/products/upload-image",
                    files={"file": ("shoe.gif", image_bytes, "image/gif")},
                ).status_code,
                415,
            )
            self.assertEqual(
                s_admin.post(
                    f"{self.base}/api/products/upload-image",
                    files={"file": ("shoe.png", image_bytes, "image/jpeg")},
                ).status_code,
                415,
            )
            self.assertEqual(
                s_admin.post(
                    f"{self.base}/api/products/upload-image",
                    files={
                        "file": (
                            "large.png",
                            b"x" * (5 * 1024 * 1024 + 1),
                            "image/png",
                        )
                    },
                ).status_code,
                413,
            )
        finally:
            if uploaded_file.exists():
                uploaded_file.unlink()

        dp = s_admin.delete(f"{self.base}/api/products/{pid}")
        self.assertEqual(dp.status_code, 200)
        ap = s_admin.patch(f"{self.base}/api/admin/products/{pid}/activate")
        self.assertEqual(ap.status_code, 200)
        self.assertTrue(ap.json()["is_active"])
        self.assertEqual(
            s_budi.delete(f"{self.base}/api/admin/products/{pid}").status_code,
            403,
        )
        self.assertEqual(
            s_admin.delete(
                f"{self.base}/api/admin/products/{available_product['id']}"
            ).status_code,
            409,
        )
        self.assertEqual(
            s_admin.delete(f"{self.base}/api/admin/products/{pid}").status_code,
            200,
        )
        self.assertFalse(
            any(
                product["id"] == pid
                for product in s_admin.get(f"{self.base}/api/admin/products").json()
            )
        )

        # Admin can verify payment once, but cannot manually advance or cancel afterward.
        verify = s_admin.post(
            f"{self.base}/api/orders/{self.payment_order_id}/verify-payment"
        )
        self.assertEqual(verify.status_code, 200)
        self.assertEqual(verify.json()["status"], "paid")
        self.assertEqual(
            s_admin.post(
                f"{self.base}/api/orders/{self.payment_order_id}/verify-payment"
            ).status_code,
            409,
        )
        self.assertEqual(
            s_admin.post(
                f"{self.base}/api/orders/{self.payment_order_id}/cancel"
            ).status_code,
            409,
        )
        self.assertEqual(
            s_budi.post(
                f"{self.base}/api/orders/{self.payment_order_id}/cancel"
            ).status_code,
            409,
        )
        self.assertNotEqual(
            s_admin.patch(
                f"{self.base}/api/orders/{self.payment_order_id}/status",
                json={"status": "shipped", "tracking_number": "JNE123456789"},
            ).status_code,
            200,
        )

        # Simulate each 15-second interval while keeping the end-to-end test fast.
        for expected_status in ("processing", "shipped", "completed"):
            script = (
                "from datetime import datetime, timedelta, timezone; "
                "from session.database_session import SessionLocal; "
                "from app.models.order import Order; "
                "db = SessionLocal(); "
                f"order = db.get(Order, {self.payment_order_id}); "
                "order.status_updated_at = datetime.now(timezone.utc) - timedelta(seconds=16); "
                "db.commit(); db.close()"
            )
            result = subprocess.run(
                [sys.executable, "-c", script],
                cwd=str(ROOT),
                env=self.env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            current_orders = s_admin.get(f"{self.base}/api/orders").json()
            current_order = next(
                order
                for order in current_orders
                if order["id"] == self.payment_order_id
            )
            self.assertEqual(current_order["status"], expected_status)


if __name__ == "__main__":
    unittest.main()
