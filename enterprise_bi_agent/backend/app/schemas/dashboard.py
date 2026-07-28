from pydantic import BaseModel
from typing import Optional, List, Any
from uuid import UUID
from datetime import datetime

class ChartBase(BaseModel):
    name: str
    type: str
    config: Any

class ChartCreate(ChartBase):
    dataset_id: UUID

class ChartResponse(ChartBase):
    id: UUID
    owner_id: UUID
    dataset_id: UUID
    created_at: datetime

    class Config:
        from_attributes = True

class DashboardBase(BaseModel):
    name: str
    layout_json: Optional[Any] = None

class DashboardCreate(DashboardBase):
    pass

class DashboardResponse(DashboardBase):
    id: UUID
    owner_id: UUID
    created_at: datetime

    class Config:
        from_attributes = True

class GroupByRequest(BaseModel):
    group_by_column: str
    agg_column: str
    agg_function: str = "mean"
