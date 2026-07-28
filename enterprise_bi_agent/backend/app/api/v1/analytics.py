import uuid
import os
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import models
from app.schemas import dashboard as schema
from app.api.v1.auth import get_current_user
from app.services.analytics import get_descriptive_stats, get_correlation_matrix, get_grouped_data

router = APIRouter()

def _load_dataframe(dataset_path: str) -> pd.DataFrame:
    ext = os.path.splitext(dataset_path)[1].lower()
    if ext == ".csv":
        return pd.read_csv(dataset_path)
    elif ext in [".xlsx", ".xls"]:
        return pd.read_excel(dataset_path)
    else:
        return pd.read_json(dataset_path)

@router.post("/datasets/{dataset_id}/describe")
def describe_dataset(
    dataset_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    dataset = db.query(models.Dataset).filter(
        models.Dataset.id == dataset_id,
        models.Dataset.owner_id == current_user.id
    ).first()
    if not dataset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")
        
    try:
        df = _load_dataframe(dataset.file_path)
        return get_descriptive_stats(df)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@router.post("/datasets/{dataset_id}/correlation")
def correlation_matrix(
    dataset_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    dataset = db.query(models.Dataset).filter(
        models.Dataset.id == dataset_id,
        models.Dataset.owner_id == current_user.id
    ).first()
    if not dataset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")
        
    try:
        df = _load_dataframe(dataset.file_path)
        return get_correlation_matrix(df)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@router.post("/datasets/{dataset_id}/group-by")
def group_by_aggregation(
    dataset_id: uuid.UUID,
    req: schema.GroupByRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    dataset = db.query(models.Dataset).filter(
        models.Dataset.id == dataset_id,
        models.Dataset.owner_id == current_user.id
    ).first()
    if not dataset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")
        
    try:
        df = _load_dataframe(dataset.file_path)
        return get_grouped_data(df, req.group_by_column, req.agg_column, req.agg_function)
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))
