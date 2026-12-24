"""Pytest fixtures for Twiggy Genie backend tests."""

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Use a dedicated test SQLite DB
TEST_DB_PATH = BACKEND_DIR / "test_twiggy_genie.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"
os.environ["ENABLE_ORDER_SIMULATOR"] = "false"
os.environ["ENVIRONMENT"] = "test"
os.environ["ALLOW_EVAL_TOKEN"] = "true"

from app.config import get_settings

get_settings.cache_clear()

from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.main import create_app
from scripts.seed_database import seed_database


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_database(db)
    yield
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


@pytest.fixture()
def client():
    app = create_app()
    with TestClient(app) as c:
        yield c
