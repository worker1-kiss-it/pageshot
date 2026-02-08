import pytest
import os
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ["DATABASE_URL"] = "sqlite:///./test.db"
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["STRIPE_SECRET_KEY"] = ""
os.environ["STRIPE_WEBHOOK_SECRET"] = ""

from app.models import Base, User, ApiKey
from app.auth import hash_password, create_access_token
from app.config import get_settings

get_settings.cache_clear()


@pytest.fixture(scope="function")
def db_engine():
    engine = create_engine("sqlite:///./test.db", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    if os.path.exists("./test.db"):
        os.remove("./test.db")


@pytest.fixture(scope="function")
def db_session(db_engine):
    Session = sessionmaker(bind=db_engine)
    session = Session()
    yield session
    session.close()


def _setup_app(db_engine):
    from app.main import app, get_db
    Session = sessionmaker(bind=db_engine)
    def override():
        db = Session()
        try:
            yield db
        finally:
            db.close()
    app.dependency_overrides[get_db] = override
    return app


@pytest.fixture(scope="function")
def client(db_engine):
    app = _setup_app(db_engine)
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def test_user(db_session):
    user = User(email="test@example.com", hashed_password=hash_password("password123"))
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def test_api_key(db_session, test_user):
    key = ApiKey(key="ps_test_key_123456789012345678901234", user_id=test_user.id)
    db_session.add(key)
    db_session.commit()
    return key


@pytest.fixture
def auth_client(client, test_user):
    """Client authenticated via login."""
    # Login to get the cookie set
    resp = client.post("/auth/login", data={"email": "test@example.com", "password": "password123"})
    # follow_redirects=True by default, so cookie should be set
    return client
