import os
import shutil
import uuid
import pandas as pd
import numpy as np
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status, BackgroundTasks
from sqlalchemy.orm import Session
from datetime import datetime
from typing import List

from app.database import get_db
from app.models import models
from app.schemas import dataset as dataset_schema
from app.api.v1.auth import get_current_user
from app.services.etl import get_df_profile, clean_dataframe

router = APIRouter()

STORAGE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../storage"))
os.makedirs(STORAGE_DIR, exist_ok=True)

@router.post("/upload", response_model=dataset_schema.DatasetResponse, status_code=status.HTTP_201_CREATED)
def upload_dataset(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    # Validate file extension
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in [".csv", ".xlsx", ".xls", ".json"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file format. Please upload CSV, Excel, or JSON."
        )

    # Generate unique filename
    file_id = str(uuid.uuid4())
    filename = f"{file_id}{ext}"
    dest_path = os.path.join(STORAGE_DIR, filename)

    # Save file
    try:
        with open(dest_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save file: {str(e)}"
        )

    # Profile the data
    try:
        if ext == ".csv":
            df = pd.read_csv(dest_path)
        elif ext in [".xlsx", ".xls"]:
            df = pd.read_excel(dest_path)
        else:  # .json
            df = pd.read_json(dest_path)

        profile = get_df_profile(df)
    except Exception as e:
        # Clean up file on error
        if os.path.exists(dest_path):
            os.remove(dest_path)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse data: {str(e)}"
        )

    # Save to Database
    db_dataset = models.Dataset(
        owner_id=current_user.id,
        name=file.filename,
        storage_type="local",
        file_path=dest_path,
        metadata_json=profile
    )
    db.add(db_dataset)
    db.commit()
    db.refresh(db_dataset)

    # Audit log
    audit = models.AuditLog(
        user_id=current_user.id,
        action="UPLOAD_DATASET",
        details={"dataset_id": str(db_dataset.id), "name": db_dataset.name}
    )
    db.add(audit)
    db.commit()

    return db_dataset

@router.get("/", response_model=List[dataset_schema.DatasetResponse])
def list_datasets(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    return db.query(models.Dataset).filter(models.Dataset.owner_id == current_user.id).all()

@router.get("/{dataset_id}", response_model=dataset_schema.DatasetResponse)
def get_dataset(
    dataset_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    dataset = db.query(models.Dataset).filter(
        models.Dataset.id == dataset_id,
        models.Dataset.owner_id == current_user.id
    ).first()
    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found"
        )
    return dataset

@router.get("/{dataset_id}/preview")
def get_dataset_preview(
    dataset_id: uuid.UUID,
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    dataset = db.query(models.Dataset).filter(
        models.Dataset.id == dataset_id,
        models.Dataset.owner_id == current_user.id
    ).first()
    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found"
        )

    # Load data
    try:
        ext = os.path.splitext(dataset.file_path)[1].lower()
        if ext == ".csv":
            df = pd.read_csv(dataset.file_path, nrows=limit)
        elif ext in [".xlsx", ".xls"]:
            df = pd.read_excel(dataset.file_path, nrows=limit)
        else:  # .json
            df = pd.read_json(dataset.file_path).head(limit)
            
        # Replace NaN with None for valid JSON output
        df = df.replace({pd.NA: None, np.nan: None})
        return df.to_dict(orient="records")
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to read dataset preview: {str(e)}"
        )

@router.post("/{dataset_id}/clean", response_model=dataset_schema.AnalyticsJobResponse)
def clean_dataset_endpoint(
    dataset_id: uuid.UUID,
    config: dataset_schema.CleanConfig,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    dataset = db.query(models.Dataset).filter(
        models.Dataset.id == dataset_id,
        models.Dataset.owner_id == current_user.id
    ).first()
    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found"
        )

    # Create background job log
    job = models.AnalyticsJob(
        dataset_id=dataset.id,
        status="running",
        job_type="etl",
        parameters=config.dict()
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    try:
        ext = os.path.splitext(dataset.file_path)[1].lower()
        if ext == ".csv":
            df = pd.read_csv(dataset.file_path)
        elif ext in [".xlsx", ".xls"]:
            df = pd.read_excel(dataset.file_path)
        else:  # .json
            df = pd.read_json(dataset.file_path)

        # Execute cleaning
        cleaned_df, audit_log = clean_dataframe(
            df,
            remove_duplicates=config.remove_duplicates,
            handle_missing=config.handle_missing,
            detect_outliers=config.detect_outliers,
            outlier_method=config.outlier_method
        )

        # Overwrite file
        if ext == ".csv":
            cleaned_df.to_csv(dataset.file_path, index=False)
        elif ext in [".xlsx", ".xls"]:
            cleaned_df.to_excel(dataset.file_path, index=False)
        else:  # .json
            cleaned_df.to_json(dataset.file_path, orient="records", date_format="iso")

        # Re-profile dataset
        new_profile = get_df_profile(cleaned_df)
        dataset.metadata_json = new_profile
        
        # Update job
        job.status = "completed"
        job.results = audit_log
        job.completed_at = datetime.utcnow()
        
        db.commit()
    except Exception as e:
        job.status = "failed"
        job.error_message = str(e)
        job.completed_at = datetime.utcnow()
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Cleaning job failed: {str(e)}"
        )

    # Audit log
    audit = models.AuditLog(
        user_id=current_user.id,
        action="CLEAN_DATASET",
        details={"dataset_id": str(dataset.id), "job_id": str(job.id)}
    )
    db.add(audit)
    db.commit()

    return job

@router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dataset(
    dataset_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    dataset = db.query(models.Dataset).filter(
        models.Dataset.id == dataset_id,
        models.Dataset.owner_id == current_user.id
    ).first()
    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found"
        )

    # Delete physical file
    if os.path.exists(dataset.file_path):
        try:
            os.remove(dataset.file_path)
        except Exception:
            pass # Continue database deletion even if file removal fails

    # Delete from DB
    db.delete(dataset)
    db.commit()

    # Audit log
    audit = models.AuditLog(
        user_id=current_user.id,
        action="DELETE_DATASET",
        details={"dataset_id": str(dataset_id)}
    )
    db.add(audit)
    db.commit()
