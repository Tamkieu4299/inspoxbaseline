"""Shared fixtures: in-memory SQLite + tenant admin for API tests."""

from __future__ import annotations

import os

# Must run before app imports read settings / engine.
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("ENVIRONMENT", "development")
os.environ.setdefault("JWT_SECRET", "pytest-jwt-secret")
os.environ.setdefault("TRUSTED_HOSTS", "*")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Category, Tenant, User
from app.security import hash_password


@pytest.fixture()
def db_session() -> Session:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = factory()
    try:
        tenant = Tenant(slug="baseline", name="Baseline Test")
        session.add(tenant)
        session.flush()
        user = User(
            tenant_id=tenant.id,
            username="testadmin",
            password_hash=hash_password("test-pass-123"),
            is_active=True,
            is_super_admin=True,
        )
        session.add(user)
        cat = Category(
            tenant_id=tenant.id,
            slug="rackets",
            name="RACKETS",
            name_vi="VỢT",
        )
        session.add(cat)
        session.commit()
        session._test_tenant = tenant  # type: ignore[attr-defined]
        session._test_category_id = cat.id  # type: ignore[attr-defined]
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def api_client(db_session: Session) -> TestClient:
    def _override_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture()
def admin_headers(api_client: TestClient) -> dict[str, str]:
    login = api_client.post(
        "/api/admin/auth/login",
        json={"username": "testadmin", "password": "test-pass-123"},
    )
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    return {
        "Authorization": f"Bearer {token}",
        "X-Tenant": "baseline",
    }


@pytest.fixture()
def category_id(db_session: Session) -> int:
    return int(db_session._test_category_id)  # type: ignore[attr-defined]


def minimal_product_payload(category_id: int, **overrides) -> dict:
    base = {
        "slug": "test-product",
        "name": "Test Product",
        "name_vi": "Sản phẩm test",
        "price": 100_000,
        "retail_price_exact": False,
        "category_id": category_id,
        "category_ids": [category_id],
        "collection_id": None,
        "badge": None,
        "brand": "head",
        "gallery_layout": "slideshow",
        "colors": [],
        "sizes": [{"name": "L", "available": True}],
        "tech_specs": [],
        "features": [],
        "is_active": True,
        "is_featured": False,
        "is_bestseller": False,
        "list_order": 0,
        "images": [
            {
                "url": "https://example.com/img.jpg",
                "alt": "test",
                "position": 0,
                "enabled": True,
            }
        ],
        "finder_profile": None,
        "complements": [],
    }
    base.update(overrides)
    return base