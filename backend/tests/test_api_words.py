"""Tests for Words API endpoints."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from database import Base
from models import Word


# In-memory SQLite with StaticPool to share the same connection across threads
test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestSession()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def setup_db():
    """Create tables before each test and drop after."""
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def client(setup_db):
    """TestClient with dependency override and lifespan disabled."""
    from main import app
    from dependencies import get_db
    app.dependency_overrides[get_db] = override_get_db

    from contextlib import asynccontextmanager

    @asynccontextmanager
    async def test_lifespan(app):
        yield

    original_lifespan = app.router.lifespan_context
    app.router.lifespan_context = test_lifespan

    from fastapi.testclient import TestClient
    with TestClient(app) as c:
        yield c

    app.router.lifespan_context = original_lifespan
    app.dependency_overrides.clear()


@pytest.fixture
def seed_words(setup_db):
    """Insert sample words into test database."""
    db = TestSession()
    words = [
        Word(word="ubiquitous", pos="adjective", cefr_level="C1", korean_meaning="어디에나 있는",
             language="en", source_document="test.pdf", mastery_level=0, ease_factor=250, interval=0, review_count=0, priority=1),
        Word(word="paradigm", pos="noun", cefr_level="C1", korean_meaning="패러다임",
             language="en", source_document="test.pdf", mastery_level=2, ease_factor=260, interval=6, review_count=3, priority=2),
        Word(word="good", pos="adjective", cefr_level="A1", korean_meaning="좋은",
             language="en", source_document="other.pdf", mastery_level=5, ease_factor=300, interval=30, review_count=15, priority=0),
        Word(word="勉強", pos="noun", cefr_level="N4", korean_meaning="공부",
             language="ja", source_document="jp.pdf", mastery_level=0, ease_factor=250, interval=0, review_count=0, priority=0),
    ]
    for w in words:
        db.add(w)
    db.commit()
    db.close()
    return words


class TestGetWords:

    def test_get_words_empty(self, client):
        """Empty database should return empty list."""
        response = client.get("/api/words")
        assert response.status_code == 200
        data = response.json()
        assert data["words"] == []
        assert data["total"] == 0

    def test_get_words_with_data(self, client, seed_words):
        """Should return paginated word list with total count."""
        response = client.get("/api/words")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 4
        assert len(data["words"]) == 4

    def test_pagination_limit(self, client, seed_words):
        """Should respect limit parameter."""
        response = client.get("/api/words?limit=2")
        data = response.json()
        assert len(data["words"]) == 2
        assert data["total"] == 4

    def test_pagination_skip(self, client, seed_words):
        """Should respect skip parameter."""
        response = client.get("/api/words?skip=2&limit=2")
        data = response.json()
        assert len(data["words"]) == 2
        assert data["total"] == 4

    def test_filter_by_level(self, client, seed_words):
        """Should filter by CEFR level."""
        response = client.get("/api/words?level=C1")
        data = response.json()
        assert data["total"] == 2
        for w in data["words"]:
            assert w["cefr_level"] == "C1"

    def test_filter_by_language(self, client, seed_words):
        """Should filter by language using SQL WHERE."""
        response = client.get("/api/words?language=ja")
        data = response.json()
        assert data["total"] == 1
        assert data["words"][0]["word"] == "勉強"

    def test_filter_by_source(self, client, seed_words):
        """Should filter by source document."""
        response = client.get("/api/words?source=test.pdf")
        data = response.json()
        assert data["total"] == 2

    def test_search(self, client, seed_words):
        """Should search by word text."""
        response = client.get("/api/words?search=ubiq")
        data = response.json()
        assert data["total"] == 1
        assert data["words"][0]["word"] == "ubiquitous"

    def test_search_by_meaning(self, client, seed_words):
        """Should search by Korean meaning."""
        response = client.get("/api/words?search=패러다임")
        data = response.json()
        assert data["total"] == 1

    def test_filter_by_priority(self, client, seed_words):
        """Should filter by priority."""
        response = client.get("/api/words?priority=1")
        data = response.json()
        assert data["total"] == 1
        assert data["words"][0]["word"] == "ubiquitous"


class TestCreateWord:

    def test_create_word(self, client):
        """Should create a new word."""
        response = client.post("/api/words", json={
            "word": "test_word",
            "cefr_level": "B2",
            "language": "en"
        })
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "Word created"
        assert "word_id" in data

    def test_create_duplicate_word(self, client, seed_words):
        """Should reject duplicate words."""
        response = client.post("/api/words", json={
            "word": "ubiquitous",
            "cefr_level": "C1"
        })
        assert response.status_code == 400


class TestDeleteWord:

    def test_delete_word(self, client, seed_words):
        """Should delete an existing word."""
        response = client.get("/api/words?search=ubiquitous")
        word_id = response.json()["words"][0]["id"]

        response = client.delete(f"/api/words/{word_id}")
        assert response.status_code == 200

        response = client.get("/api/words?search=ubiquitous")
        assert response.json()["total"] == 0

    def test_delete_nonexistent_word(self, client):
        """Should return 404 for nonexistent word."""
        response = client.delete("/api/words/99999")
        assert response.status_code == 404


class TestHealthCheck:

    def test_health(self, client):
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"

    def test_root(self, client):
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "version" in data
