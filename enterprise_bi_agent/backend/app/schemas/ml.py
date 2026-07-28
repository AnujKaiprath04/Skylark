from pydantic import BaseModel
from typing import Optional, List, Any
from uuid import UUID
from datetime import datetime

class MLModelBase(BaseModel):
    name: str
    dataset_id: UUID
    model_type: str
    features: List[str]
    target: str

class MLModelCreate(MLModelBase):
    pass

class MLModelResponse(MLModelBase):
    id: UUID
    metrics: Optional[Any] = None
    file_path: str
    created_at: datetime

    class Config:
        from_attributes = True

class PredictRequest(BaseModel):
    model_id: UUID
    inputs: Any

class PredictResponse(BaseModel):
    predictions: List[Any]
    forecast_dates: Optional[List[str]] = None
