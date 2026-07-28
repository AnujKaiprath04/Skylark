import pytest
import os
import io
import uuid
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base, get_db
from app.main import app
from app.models import models

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_ai.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(scope="function")
def db():
    Base.metadata.create_all(bind=engine)
    connection = engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)
    
    # Seed default role
    viewer_role = models.Role(name="Viewer", description="Read-only access")
    session.add(viewer_role)
    session.commit()

    yield session
    
    session.close()
    transaction.rollback()
    connection.close()
    Base.metadata.drop_all(bind=engine)

@pytest.fixture(scope="function")
def client(db):
    def override_get_db():
        try:
            yield db
        finally:
            pass
    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    del app.dependency_overrides[get_db]

@pytest.fixture(scope="function")
def auth_token(client):
    client.post(
        "/api/v1/auth/register",
        json={"email": "ai_user@example.com", "full_name": "AI Explorer", "password": "password123"}
    )
    login_response = client.post(
        "/api/v1/auth/login",
        data={"username": "ai_user@example.com", "password": "password123"}
    )
    return login_response.json()["access_token"]

@pytest.fixture(scope="function")
def dataset(client, auth_token):
    # Upload dummy CSV
    csv_data = "month,revenue\nJan,100\nFeb,150\nMar,200"
    file = io.BytesIO(csv_data.encode("utf-8"))
    
    response = client.post(
        "/api/v1/datasets/upload",
        headers={"Authorization": f"Bearer {auth_token}"},
        files={"file": ("ai_test.csv", file, "text/csv")}
    )
    data = response.json()
    yield data
    
    # Cleanup
    file_path = data["file_path"]
    if os.path.exists(file_path):
        os.remove(file_path)

def test_create_and_list_conversations(client, auth_token):
    # Create
    response = client.post(
        "/api/v1/ai/conversations",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={"title": "Q1 Revenue Analysis"}
    )
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "Q1 Revenue Analysis"
    conv_id = data["id"]
    
    # List
    list_response = client.get(
        "/api/v1/ai/conversations",
        headers={"Authorization": f"Bearer {auth_token}"}
    )
    assert list_response.status_code == 200
    assert len(list_response.json()) == 1
    assert list_response.json()[0]["id"] == conv_id

def test_send_message_without_dataset(client, auth_token):
    # Create chat
    conv_res = client.post(
        "/api/v1/ai/conversations",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={"title": "General Query"}
    )
    conv_id = conv_res.json()["id"]
    
    # Send message
    response = client.post(
        f"/api/v1/ai/conversations/{conv_id}/messages",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={"content": "Hello!"}
    )
    assert response.status_code == 201
    data = response.json()
    assert data["role"] == "assistant"
    assert "Please select a dataset" in data["content"]

def test_send_message_with_dataset(client, auth_token, dataset):
    # Create chat
    conv_res = client.post(
        "/api/v1/ai/conversations",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={"title": "Data Query"}
    )
    conv_id = conv_res.json()["id"]
    
    # Send message referencing dataset
    response = client.post(
        f"/api/v1/ai/conversations/{conv_id}/messages",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={"content": "Show me revenue grouped by month", "dataset_id": dataset["id"]}
    )
    assert response.status_code == 201
    data = response.json()
    assert data["role"] == "assistant"
    assert data["chart_data"] is not None
    # Verify the structure has our custom config
    assert data["chart_config"]["title"] is not None
