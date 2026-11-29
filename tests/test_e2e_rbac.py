import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import requests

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
        env["DATABASE_URL"] = f"sqlite:///{cls.db_path.as_posix()}" # TODO: Sesuaikan dengan database yang benar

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
        self.assertEqual(requests.get(f"{self.base}/signup").status_code, 200)

        # Protected HTML pages redirect to /login
        protected_pages = [
            "/",
            "/dashboard",
            "/products",
            "/products/1",
            "/cart",
            "/checkout",
            "/orders",
            "/profile",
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
        # Attempt to pass role='admin' in registration payload: must be ignored and set to 'user'
        r = requests.post(
            f"{self.base}/api/auth/register",
            json={
                "name": "Budi Santoso",
                "email": "budi@example.com",
                "password": "UserPassword123!",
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

        # All user pages accessible
        for path in [
            "/dashboard",
            "/products",
            "/products/1",
            "/cart",
            "/checkout",
            "/orders",
            "/profile",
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
        self.assertTrue(any(o["order_code"] == order_code for o in my_orders))

        # Siti does NOT see Budi's order
        s_siti = requests.Session()
        s_siti.post(
            f"{self.base}/api/auth/login",
            json={"email": "siti@example.com", "password": "UserPassword123!"},
        )
        siti_orders = s_siti.get(f"{self.base}/api/orders").json()
        self.assertFalse(any(o["order_code"] == order_code for o in siti_orders))

        # Review creation & listing
        rev = s_budi.post(
            f"{self.base}/api/products/{prod_id}/reviews",
            json={"rating": 5, "comment": "Sepatu sangat nyaman dipakai lari pagi!"},
        )
        self.assertEqual(rev.status_code, 201)
        self.assertEqual(rev.json()["sentiment"], "positive")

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

        # All admin HTML pages accessible
        for path in [
            "/admin/dashboard",
            "/admin/products",
            "/admin/orders",
            "/admin/shipping",
            "/admin/reports",
            "/admin/customers",
            "/admin/sentiment",
        ]:
            pr = s_admin.get(f"{self.base}{path}", allow_redirects=False)
            self.assertEqual(pr.status_code, 200, f"Admin should access {path}")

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

        dp = s_admin.delete(f"{self.base}/api/products/{pid}")
        self.assertEqual(dp.status_code, 200)
        ap = s_admin.patch(f"{self.base}/api/admin/products/{pid}/activate")
        self.assertEqual(ap.status_code, 200)
        self.assertTrue(ap.json()["is_active"])

        # Admin order status & tracking update
        orders = s_admin.get(f"{self.base}/api/orders").json()
        self.assertGreaterEqual(len(orders), 1)
        oid = orders[0]["id"]
        uo = s_admin.patch(
            f"{self.base}/api/orders/{oid}/status",
            json={"status": "shipped", "tracking_number": "JNE123456789"},
        )
        self.assertEqual(uo.status_code, 200)
        self.assertEqual(uo.json()["status"], "shipped")


if __name__ == "__main__":
    unittest.main()
