import pytest
from pydantic import ValidationError

from app.schemas.auth import RegisterIn


def _registration_data(**overrides):
    data = {
        "name": "Budi Santoso",
        "email": "budi@example.com",
        "password": "UserPassword123!",
        "confirm_password": "UserPassword123!",
        "age": 28,
        "gender": "man",
        "city": "Jakarta",
    }
    data.update(overrides)
    return data


def test_registration_requires_matching_password_confirmation():
    with pytest.raises(ValidationError):
        RegisterIn(**_registration_data(confirm_password="DifferentPassword123!"))


def test_registration_accepts_matching_password_confirmation():
    registration = RegisterIn(**_registration_data())

    assert registration.password == registration.confirm_password
