import pytest
import os
import io
import uuid
import pickle
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base, get_db
from app.main import app
from app.models import models

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_ml.db"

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
        json={"email": "ml_user@example.com", "full_name": "ML Explorer", "password": "password123"}
    )
    login_response = client.post(
        "/api/v1/auth/login",
        data={"username": "ml_user@example.com", "password": "password123"}
    )
    return login_response.json()["access_token"]

@pytest.fixture(scope="function")
def dataset(client, auth_token):
    # Upload dummy CSV with dates, numeric features, and binary classifier target
    csv_data = "date,feature1,feature2,target_reg,target_cls\n" \
               "2026-01-01,10.0,20.0,100.0,1\n" \
               "2026-02-01,15.0,22.0,150.0,1\n" \
               "2026-03-01,20.0,25.0,180.0,0\n" \
               "2026-04-01,25.0,28.0,220.0,0\n" \
               "2026-05-01,30.0,30.0,250.0,1\n" \
               "2026-06-01,35.0,32.0,290.0,0"
               
    file = io.BytesIO(csv_data.encode("utf-8"))
    
    response = client.post(
        "/api/v1/datasets/upload",
        headers={"Authorization": f"Bearer {auth_token}"},
        files={"file": ("ml_test.csv", file, "text/csv")}
    )
    data = response.json()
    yield data
    
    # Cleanup
    file_path = data["file_path"]
    if os.path.exists(file_path):
        os.remove(file_path)

def test_train_regression_model(client, auth_token, dataset):
    response = client.post(
        "/api/v1/ml/train",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={
            "name": "Revenue Regressor",
            "dataset_id": dataset["id"],
            "model_type": "regression",
            "features": ["feature1", "feature2"],
            "target": "target_reg"
        }
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Revenue Regressor"
    assert "r2_score" in data["metrics"]
    
    # Clean up model file
    pkl_file = data["file_path"]
    if os.path.exists(pkl_file):
        os.remove(pkl_file)

def test_train_classification_model(client, auth_token, dataset):
    response = client.post(
        "/api/v1/ml/train",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={
            "name": "Churn Classifier",
            "dataset_id": dataset["id"],
            "model_type": "classification",
            "features": ["feature1", "feature2"],
            "target": "target_cls"
        }
    )
    assert response.status_code == 201
    data = response.json()
    assert "accuracy" in data["metrics"]
    
    # Clean up model file
    pkl_file = data["file_path"]
    if os.path.exists(pkl_file):
        os.remove(pkl_file)

def test_predict_and_forecast(client, auth_token, dataset):
    # 1. Train Regression model
    reg_res = client.post(
        "/api/v1/ml/train",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={
            "name": "Reg Model",
            "dataset_id": dataset["id"],
            "model_type": "regression",
            "features": ["feature1", "feature2"],
            "target": "target_reg"
        }
    )
    reg_model_id = reg_res.json()["id"]
    reg_pkl = reg_res.json()["file_path"]

    # 2. Run prediction
    pred_res = client.post(
        "/api/v1/ml/predict",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={
            "model_id": reg_model_id,
            "inputs": {"feature1": 18.5, "feature2": 24.0}
        }
    )
    assert pred_res.status_code == 200
    assert len(pred_res.json()["predictions"]) == 1
    
    # 3. Train Forecast model
    fc_res = client.post(
        "/api/v1/ml/train",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={
            "name": "Forecast Model",
            "dataset_id": dataset["id"],
            "model_type": "forecast",
            "features": ["date"],
            "target": "target_reg"
        }
    )
    fc_model_id = fc_res.json()["id"]
    fc_pkl = fc_res.json()["file_path"]
    
    # 4. Run forecast
    fc_pred_res = client.post(
        "/api/v1/ml/predict",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={
            "model_id": fc_model_id,
            "inputs": 3  # 3 periods ahead
        }
    )
    assert fc_pred_res.status_code == 200
    assert len(fc_pred_res.json()["predictions"]) == 3
    assert len(fc_pred_res.json()["forecast_dates"]) == 3

    # Clean up model files
    if os.path.exists(reg_pkl):
        os.remove(reg_pkl)
    if os.path.exists(fc_pkl):
        os.remove(fc_pkl)
