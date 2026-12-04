from types import SimpleNamespace
from unittest.mock import Mock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.routers.auth import router
from authorization.auth import get_current_user, hash_password, verify_password
from session.database_session import get_db


def _password_change_client(user, db):
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app), app


def test_password_change_rejects_mismatched_confirmation():
    user = SimpleNamespace(password_hash=hash_password("OriginalPassword123!"))
    db = Mock()
    client, app = _password_change_client(user, db)

    try:
        response = client.patch(
            "/api/auth/me/password",
            json={
                "password": "NewPassword123!",
                "confirm_password": "OtherPassword123!",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422
    db.commit.assert_not_called()


def test_password_change_hashes_the_confirmed_password():
    user = SimpleNamespace(password_hash=hash_password("OriginalPassword123!"))
    db = Mock()
    client, app = _password_change_client(user, db)

    try:
        response = client.patch(
            "/api/auth/me/password",
            json={
                "password": "NewPassword123!",
                "confirm_password": "NewPassword123!",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {"message": "Kata sandi berhasil diubah"}
    assert verify_password("NewPassword123!", user.password_hash)
    db.commit.assert_called_once()
