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

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_datasets.db"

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
    # Register & Login to get token
    client.post(
        "/api/v1/auth/register",
        json={"email": "user@example.com", "full_name": "Data User", "password": "password123"}
    )
    login_response = client.post(
        "/api/v1/auth/login",
        data={"username": "user@example.com", "password": "password123"}
    )
    return login_response.json()["access_token"]

def test_upload_dataset(client, auth_token):
    # Create mock CSV
    csv_data = "col1,col2\n1,foo\n2,bar\n2,bar\n,"
    file = io.BytesIO(csv_data.encode("utf-8"))
    
    response = client.post(
        "/api/v1/datasets/upload",
        headers={"Authorization": f"Bearer {auth_token}"},
        files={"file": ("test.csv", file, "text/csv")}
    )
    
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "test.csv"
    assert data["metadata_json"]["row_count"] == 4
    assert data["metadata_json"]["col_count"] == 2
    
    # Clean up created file
    file_path = data["file_path"]
    if os.path.exists(file_path):
        os.remove(file_path)

def test_list_datasets(client, auth_token):
    # Empty list
    response = client.get(
        "/api/v1/datasets/",
        headers={"Authorization": f"Bearer {auth_token}"}
    )
    assert response.status_code == 200
    assert len(response.json()) == 0

def test_clean_dataset(client, auth_token):
    # 1. Upload file with duplicates and missing values
    csv_data = "col1,col2\n1,foo\n1,foo\n,bar\n2,baz"
    file = io.BytesIO(csv_data.encode("utf-8"))
    
    upload_response = client.post(
        "/api/v1/datasets/upload",
        headers={"Authorization": f"Bearer {auth_token}"},
        files={"file": ("dirty.csv", file, "text/csv")}
    )
    dataset_id = upload_response.json()["id"]
    file_path = upload_response.json()["file_path"]
    
    # 2. Run Clean ETL Job
    clean_response = client.post(
        f"/api/v1/datasets/{dataset_id}/clean",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={
            "remove_duplicates": True,
            "handle_missing": "drop",
            "detect_outliers": False
        }
    )
    
    assert clean_response.status_code == 200
    job_data = clean_response.json()
    assert job_data["status"] == "completed"
    assert job_data["results"]["removed_duplicates"] == 1
    assert job_data["results"]["removed_missing_rows"] == 1
    assert job_data["results"]["final_rows"] == 2
    
    # 3. Check new preview
    preview_response = client.get(
        f"/api/v1/datasets/{dataset_id}/preview",
        headers={"Authorization": f"Bearer {auth_token}"}
    )
    assert len(preview_response.json()) == 2
    
    # Clean up created file
    if os.path.exists(file_path):
        os.remove(file_path)
