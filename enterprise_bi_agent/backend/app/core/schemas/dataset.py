from pydantic import BaseModel
from typing import Optional, List, Any
from uuid import UUID
from datetime import datetime

# Dataset schemas
class DatasetBase(BaseModel):
    name: str

class DatasetCreate(DatasetBase):
    pass

class DatasetResponse(DatasetBase):
    id: UUID
    owner_id: UUID
    storage_type: str
    file_path: str
    metadata_json: Optional[Any] = None
    created_at: datetime

    class Config:
        from_attributes = True

# AnalyticsJob schemas
class AnalyticsJobBase(BaseModel):
    job_type: str
    parameters: Optional[Any] = None

class AnalyticsJobCreate(AnalyticsJobBase):
    dataset_id: UUID

class AnalyticsJobResponse(AnalyticsJobBase):
    id: UUID
    dataset_id: UUID
    status: str
    results: Optional[Any] = None
    error_message: Optional[str] = None
    started_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True

# ETL Clean Configuration Schema
class CleanConfig(BaseModel):
    remove_duplicates: bool = True
    handle_missing: str = "drop"  # "drop" | "mean" | "median" | "mode"
    detect_outliers: bool = False
    outlier_method: str = "z_score"  # "z_score" | "iqr"
