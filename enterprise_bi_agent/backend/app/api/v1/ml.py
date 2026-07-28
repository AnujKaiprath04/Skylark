import os
import shutil
import uuid
import pickle
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.models import models
from app.schemas import ml as schema
from app.api.v1.auth import get_current_user
from app.services.ml import train_regression, train_classification, generate_forecast

router = APIRouter()

STORAGE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../storage"))
os.makedirs(STORAGE_DIR, exist_ok=True)

def _load_dataframe(dataset_path: str) -> pd.DataFrame:
    ext = os.path.splitext(dataset_path)[1].lower()
    if ext == ".csv":
        return pd.read_csv(dataset_path)
    elif ext in [".xlsx", ".xls"]:
        return pd.read_excel(dataset_path)
    else:
        return pd.read_json(dataset_path)

@router.post("/train", response_model=schema.MLModelResponse, status_code=status.HTTP_201_CREATED)
def train_model(
    model_in: schema.MLModelCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    # Verify dataset ownership
    dataset = db.query(models.Dataset).filter(
        models.Dataset.id == model_in.dataset_id,
        models.Dataset.owner_id == current_user.id
    ).first()
    if not dataset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    try:
        df = _load_dataframe(dataset.file_path)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Failed to read dataset: {str(e)}")

    model = None
    metrics = None
    model_id = uuid.uuid4()
    model_filename = f"{model_id}.pkl"
    model_path = os.path.join(STORAGE_DIR, model_filename)

    # Train model based on type
    try:
        if model_in.model_type == "regression":
            model, metrics = train_regression(df, model_in.features, model_in.target)
        elif model_in.model_type == "classification":
            model, metrics = train_classification(df, model_in.features, model_in.target)
        elif model_in.model_type == "forecast":
            # For Holt-Winters we don't pickling a complex model, we save a mock/placeholder to track forecast metadata
            model = "HOLT_WINTERS_FORECAST_MODEL"
            # Get default 12 period forecast just to create baseline metrics
            _, _ = generate_forecast(df, model_in.features[0], model_in.target, 12)
            metrics = {"status": "Active", "features_inferred": len(model_in.features)}
        else:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported model type")

        # Save model pickle
        with open(model_path, "wb") as f:
            pickle.dump(model, f)
            
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Model training failed: {str(e)}")

    # Save to Database
    db_model = models.MLModel(
        id=model_id,
        name=model_in.name,
        dataset_id=model_in.dataset_id,
        model_type=model_in.model_type,
        features=model_in.features,
        target=model_in.target,
        metrics=metrics,
        file_path=model_path
    )
    db.add(db_model)
    db.commit()
    db.refresh(db_model)

    # Audit log
    audit = models.AuditLog(
        user_id=current_user.id,
        action="TRAIN_MODEL",
        details={"model_id": str(db_model.id), "name": db_model.name}
    )
    db.add(audit)
    db.commit()

    return db_model

@router.get("/", response_model=List[schema.MLModelResponse])
def list_models(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    return db.query(models.MLModel).join(models.Dataset).filter(models.Dataset.owner_id == current_user.id).all()

@router.post("/predict", response_model=schema.PredictResponse)
def predict(
    req: schema.PredictRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    # Verify model ownership
    ml_model = db.query(models.MLModel).join(models.Dataset).filter(
        models.MLModel.id == req.model_id,
        models.Dataset.owner_id == current_user.id
    ).first()
    if not ml_model:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")

    try:
        # Load dataset to run predictions or forecast
        dataset = db.query(models.Dataset).filter(models.Dataset.id == ml_model.dataset_id).first()
        df = _load_dataframe(dataset.file_path)

        if ml_model.model_type == "forecast":
            # For forecast, inputs is the number of periods
            periods = int(req.inputs)
            forecast, dates = generate_forecast(df, ml_model.features[0], ml_model.target, periods)
            return {
                "predictions": forecast,
                "forecast_dates": dates
            }
        else:
            # Load pickled model
            if not os.path.exists(ml_model.file_path):
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model weights file not found")
                
            with open(ml_model.file_path, "rb") as f:
                model = pickle.load(f)
            
            # Format inputs (expecting a dictionary matching feature names)
            input_dict = dict(req.inputs)
            # Create a 1-row DataFrame with features in correct order
            input_df = pd.DataFrame([input_dict])[ml_model.features]
            
            preds = model.predict(input_df)
            return {
                "predictions": preds.tolist()
            }
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Prediction failed: {str(e)}")

@router.delete("/{model_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_model(
    model_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    ml_model = db.query(models.MLModel).join(models.Dataset).filter(
        models.MLModel.id == model_id,
        models.Dataset.owner_id == current_user.id
    ).first()
    if not ml_model:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")

    # Delete physical pkl file
    if os.path.exists(ml_model.file_path):
        try:
            os.remove(ml_model.file_path)
        except Exception:
            pass

    # Delete from DB
    db.delete(ml_model)
    db.commit()
