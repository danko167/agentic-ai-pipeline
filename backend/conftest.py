import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# Add the backend directory to sys.path so app module can be imported
backend_dir = Path(__file__).parent
sys.path.insert(0, str(backend_dir))

# Avoid Azure queue init failures in tests.
os.environ.setdefault(
	"AZURE_QUEUE_CONN",
	"DefaultEndpointsProtocol=https;AccountName=fake;AccountKey=fake;EndpointSuffix=core.windows.net",
)


@pytest.fixture()
def engine(monkeypatch):
	from app.db.base import Base
	import app.db.models  # ensure models are registered
	import app.db.session as session_module

	engine = create_engine(
		"sqlite+pysqlite:///:memory:",
		connect_args={"check_same_thread": False},
		poolclass=StaticPool,
	)
	TestingSessionLocal = sessionmaker(
		bind=engine,
		class_=Session,
		autoflush=False,
		autocommit=False,
		expire_on_commit=False,
	)

	monkeypatch.setattr(session_module, "engine", engine)
	monkeypatch.setattr(session_module, "SessionLocal", TestingSessionLocal)

	Base.metadata.create_all(bind=engine)
	yield engine
	Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def db_session(engine):
	import app.db.session as session_module

	db = session_module.SessionLocal()
	try:
		yield db
	finally:
		db.close()


@pytest.fixture()
def client(engine):
	import app.db.session as session_module
	from app.db.session import get_db
	from app.main import create_app

	app = create_app()

	def override_get_db():
		db = session_module.SessionLocal()
		try:
			yield db
		finally:
			db.close()

	app.dependency_overrides[get_db] = override_get_db

	return TestClient(app)
