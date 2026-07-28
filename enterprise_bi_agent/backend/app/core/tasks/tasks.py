import os
import shutil
import pickle
import pandas as pd
from app.tasks.celery_app import celery_app
from app.database import SessionLocal
from app.models import models
from app.services.etl import clean_dataframe, get_df_profile
from app.services.ml import train_regression, train_classification

@celery_app.task(name="tasks.run_etl_cleaning_job")
def run_etl_cleaning_job(dataset_id: str, job_id: str, config_dict: dict):
    """Asynchronous Celery task for cleaning large datasets."""
    db = SessionLocal()
    try:
        dataset = db.query(models.Dataset).filter(models.Dataset.id == dataset_id).first()
        job = db.query(models.AnalyticsJob).filter(models.AnalyticsJob.id == job_id).first()
        if not dataset or not job:
            return "Dataset or Job not found"

        # Update Job Status
        job.status = "running"
        db.commit()

        # Load df
        ext = os.path.splitext(dataset.file_path)[1].lower()
        if ext == ".csv":
            df = pd.read_csv(dataset.file_path)
        else:
            df = pd.read_excel(dataset.file_path)

        # Run cleaning
        cleaned_df, audit_log = clean_dataframe(
            df,
            remove_duplicates=config_dict.get("remove_duplicates", True),
            handle_missing=config_dict.get("handle_missing", "drop"),
            detect_outliers=config_dict.get("detect_outliers", False),
            outlier_method=config_dict.get("outlier_method", "z_score")
        )

        # Save back
        if ext == ".csv":
            cleaned_df.to_csv(dataset.file_path, index=False)
        else:
            cleaned_df.to_excel(dataset.file_path, index=False)

        # Re-profile
        new_profile = get_df_profile(cleaned_df)
        dataset.metadata_json = new_profile

        # Update job
        job.status = "completed"
        job.results = audit_log
        db.commit()
    except Exception as e:
        if job:
            job.status = "failed"
            job.error_message = str(e)
            db.commit()
    finally:
        db.close()

@celery_app.task(name="tasks.run_ml_training_job")
def run_ml_training_job(model_id: str, dataset_id: str, features: list, target: str, model_type: str):
    """Asynchronous Celery task for training heavy machine learning models."""
    db = SessionLocal()
    try:
        ml_model = db.query(models.MLModel).filter(models.MLModel.id == model_id).first()
        dataset = db.query(models.Dataset).filter(models.Dataset.id == dataset_id).first()
        if not ml_model or not dataset:
            return "Model or Dataset not found"

        ext = os.path.splitext(dataset.file_path)[1].lower()
        if ext == ".csv":
            df = pd.read_csv(dataset.file_path)
        else:
            df = pd.read_excel(dataset.file_path)

        if model_type == "regression":
            model, metrics = train_regression(df, features, target)
        else:
            model, metrics = train_classification(df, features, target)

        # Save model pickle
        with open(ml_model.file_path, "wb") as f:
            pickle.dump(model, f)

        # Update model metrics
        ml_model.metrics = metrics
        db.commit()
    except Exception as e:
        # Log failure logic could be placed here
        pass
    finally:
        db.close()
