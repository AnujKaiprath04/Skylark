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

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_analytics.db"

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
        json={"email": "analyst@example.com", "full_name": "Data Analyst", "password": "password123"}
    )
    login_response = client.post(
        "/api/v1/auth/login",
        data={"username": "analyst@example.com", "password": "password123"}
    )
    return login_response.json()["access_token"]

@pytest.fixture(scope="function")
def dataset(client, auth_token):
    # Upload dummy CSV
    csv_data = "category,value\nA,10\nA,20\nB,30\nB,40"
    file = io.BytesIO(csv_data.encode("utf-8"))
    
    response = client.post(
        "/api/v1/datasets/upload",
        headers={"Authorization": f"Bearer {auth_token}"},
        files={"file": ("analytics_test.csv", file, "text/csv")}
    )
    data = response.json()
    yield data
    
    # Cleanup
    file_path = data["file_path"]
    if os.path.exists(file_path):
        os.remove(file_path)

def test_describe_dataset(client, auth_token, dataset):
    response = client.post(
        f"/api/v1/analytics/datasets/{dataset['id']}/describe",
        headers={"Authorization": f"Bearer {auth_token}"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "value" in data
    assert data["value"]["count"] == 4.0

def test_correlation_matrix(client, auth_token, dataset):
    response = client.post(
        f"/api/v1/analytics/datasets/{dataset['id']}/correlation",
        headers={"Authorization": f"Bearer {auth_token}"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "columns" in data
    assert "matrix" in data

def test_group_by_aggregation(client, auth_token, dataset):
    response = client.post(
        f"/api/v1/analytics/datasets/{dataset['id']}/group-by",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={
            "group_by_column": "category",
            "agg_column": "value",
            "agg_function": "mean"
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    # A should be mean of 10 and 20 = 15
    # B should be mean of 30 and 40 = 35
    assert data[0]["category"] == "A"
    assert data[0]["value"] == 15.0
    assert data[1]["category"] == "B"
    assert data[1]["value"] == 35.0

def test_create_and_update_dashboard(client, auth_token):
    # Create
    response = client.post(
        "/api/v1/dashboards/dashboards",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={"name": "Sales Ops", "layout_json": []}
    )
    assert response.status_code == 201
    dash_id = response.json()["id"]
    
    # Update layout
    update_response = client.put(
        f"/api/v1/dashboards/dashboards/{dash_id}",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={
            "name": "Sales Ops Updated",
            "layout_json": [{"widget_id": "w1", "type": "bar"}]
        }
    )
    assert update_response.status_code == 200
    assert update_response.json()["name"] == "Sales Ops Updated"
    assert len(update_response.json()["layout_json"]) == 1
