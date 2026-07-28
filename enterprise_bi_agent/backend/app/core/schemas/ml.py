from pydantic import BaseModel
from typing import Optional, List, Any
from uuid import UUID
from datetime import datetime

# ML Model schemas
class MLModelBase(BaseModel):
    name: str
    dataset_id: UUID
    model_type: str  # "regression" | "classification" | "forecast"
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

# Prediction Schemas
class PredictRequest(BaseModel):
    model_id: UUID
    inputs: Any  # Dict of input features or number of periods to forecast

class PredictResponse(BaseModel):
    predictions: List[Any]
    forecast_dates: Optional[List[str]] = None
