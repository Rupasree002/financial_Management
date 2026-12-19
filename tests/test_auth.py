from backend.main import password_hash, password_ok

import pytest
from fastapi import HTTPException

import backend.main as api


@pytest.fixture
def auth_database(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "DB", tmp_path / "auth-test.db")
    api.init_db()
    return api


def test_password_hash_roundtrip():
    stored = api.password_hash('StrongPass123')
    assert stored != 'StrongPass123'
    assert api.password_ok('StrongPass123', stored)
    assert not api.password_ok('wrong', stored)


def test_registration_and_login_roundtrip(auth_database):
    payload = {
        "name": "Auth Test User",
        "email": "auth.test@example.com",
        "password": "StrongPass123",
    }

    registered = api.register(payload)

    assert registered == {
        "id": 1,
        "email": "auth.test@example.com",
        "name": "Auth Test User",
        "role": "analyst",
    }
    with api.db() as connection:
        stored_hash = connection.execute(
            "SELECT password_hash FROM users WHERE email = ?",
            ("auth.test@example.com",),
        ).fetchone()["password_hash"]
    assert stored_hash != payload["password"]
    assert api.password_ok(payload["password"], stored_hash)

    logged_in = api.login(
        {"email": " AUTH.TEST@EXAMPLE.COM ", "password": payload["password"]}
    )
    assert logged_in == registered


def test_registration_rejects_invalid_email(auth_database):
    with pytest.raises(HTTPException) as error:
        api.register(
            {"name": "Auth Test User", "email": "not-an-email", "password": "StrongPass123"}
        )

    assert error.value.status_code == 400
    assert error.value.detail == "Enter a valid email address"


def test_duplicate_registration_and_wrong_password_are_rejected(auth_database):
    payload = {
        "name": "Auth Test User",
        "email": "auth.test@example.com",
        "password": "StrongPass123",
    }
    api.register(payload)

    with pytest.raises(HTTPException) as duplicate_error:
        api.register(payload)
    assert duplicate_error.value.status_code == 409

    with pytest.raises(HTTPException) as login_error:
        api.login({"email": payload["email"], "password": "WrongPassword"})
    assert login_error.value.status_code == 401
