import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.database import get_db
from app.models import models
from app.schemas import dashboard as schema
from app.api.v1.auth import get_current_user

router = APIRouter()

# --- Saved Charts ---

@router.post("/charts", response_model=schema.ChartResponse, status_code=status.HTTP_201_CREATED)
def create_chart(
    chart_in: schema.ChartCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    # Verify dataset ownership
    dataset = db.query(models.Dataset).filter(
        models.Dataset.id == chart_in.dataset_id,
        models.Dataset.owner_id == current_user.id
    ).first()
    if not dataset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    db_chart = models.Chart(
        owner_id=current_user.id,
        dataset_id=chart_in.dataset_id,
        name=chart_in.name,
        type=chart_in.type,
        config=chart_in.config
    )
    db.add(db_chart)
    db.commit()
    db.refresh(db_chart)
    return db_chart

@router.get("/charts", response_model=List[schema.ChartResponse])
def list_charts(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    return db.query(models.Chart).filter(models.Chart.owner_id == current_user.id).all()

@router.delete("/charts/{chart_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_chart(
    chart_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    chart = db.query(models.Chart).filter(
        models.Chart.id == chart_id,
        models.Chart.owner_id == current_user.id
    ).first()
    if not chart:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chart not found")
    db.delete(chart)
    db.commit()

# --- Dashboards ---

@router.post("/dashboards", response_model=schema.DashboardResponse, status_code=status.HTTP_201_CREATED)
def create_dashboard(
    dash_in: schema.DashboardCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    db_dash = models.Dashboard(
        owner_id=current_user.id,
        name=dash_in.name,
        layout_json=dash_in.layout_json
    )
    db.add(db_dash)
    db.commit()
    db.refresh(db_dash)
    return db_dash

@router.get("/dashboards", response_model=List[schema.DashboardResponse])
def list_dashboards(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    return db.query(models.Dashboard).filter(models.Dashboard.owner_id == current_user.id).all()

@router.get("/dashboards/{dashboard_id}", response_model=schema.DashboardResponse)
def get_dashboard(
    dashboard_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    dash = db.query(models.Dashboard).filter(
        models.Dashboard.id == dashboard_id,
        models.Dashboard.owner_id == current_user.id
    ).first()
    if not dash:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dashboard not found")
    return dash

@router.put("/dashboards/{dashboard_id}", response_model=schema.DashboardResponse)
def update_dashboard(
    dashboard_id: uuid.UUID,
    dash_in: schema.DashboardCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    dash = db.query(models.Dashboard).filter(
        models.Dashboard.id == dashboard_id,
        models.Dashboard.owner_id == current_user.id
    ).first()
    if not dash:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dashboard not found")
    
    dash.name = dash_in.name
    dash.layout_json = dash_in.layout_json
    db.commit()
    db.refresh(dash)
    return dash

@router.delete("/dashboards/{dashboard_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dashboard(
    dashboard_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    dash = db.query(models.Dashboard).filter(
        models.Dashboard.id == dashboard_id,
        models.Dashboard.owner_id == current_user.id
    ).first()
    if not dash:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dashboard not found")
    db.delete(dash)
    db.commit()
