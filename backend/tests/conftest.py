"""Fixture pytest bersama untuk seluruh tes backend."""

from __future__ import annotations

import pytest

from backend.app import create_app
from backend.config import TestConfig
from backend.core.rate_limiter import generate_rate_limiter
from backend.seeds.seed_db import seed_all
from backend.services.llm.gemini_client import gemini_cooldown_manager


@pytest.fixture()
def app(tmp_path):
    generate_rate_limiter.reset()
    gemini_cooldown_manager.reset()

    class LocalTestConfig(TestConfig):
        FILE_ADMIN_DATA_DIR = str(tmp_path / "admin_files")
        GENERATED_IMAGES_DIR = str(tmp_path / "generated_images")

    application = create_app(LocalTestConfig, auto_seed=False)
    seed_all(application)
    yield application
    generate_rate_limiter.reset()
    gemini_cooldown_manager.reset()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def auth_headers(client, app):
    resp = client.post(
        "/api/auth/login",
        json={
            "username": app.config["ADMIN_USERNAME"],
            "password": app.config["ADMIN_PASSWORD"],
        },
    )
    assert resp.status_code == 200
    token = resp.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
