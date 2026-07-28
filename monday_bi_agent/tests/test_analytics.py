import pytest
import pandas as pd
from analytics_engine import get_revenue_metrics, get_pipeline_health

@pytest.fixture
def mock_deals_df():
    data = {
        'id': [1, 2, 3],
        'item_name': ['Deal A', 'Deal B', 'Deal C'],
        'Value': [1000.0, 5000.0, 2500.0],
        'Stage': ['Lead', 'Closed Won', 'Negotiation'],
        'Probability': [0.1, 1.0, 0.8]
    }
    return pd.DataFrame(data)

@pytest.fixture
def mock_work_orders_df():
    data = {
        'id': [1, 2],
        'item_name': ['Project X', 'Project Y'],
        'Value': [2000.0, 3000.0],
        'Status': ['In Progress', 'Done']
    }
    return pd.DataFrame(data)

def test_get_revenue_metrics(mock_deals_df, mock_work_orders_df):
    metrics = get_revenue_metrics(mock_deals_df, mock_work_orders_df)
    
    # Check closed deals revenue (Deal B is 5000.0)
    assert metrics['closed_deals_revenue'] == 5000.0
    assert metrics['closed_deals_count'] == 1
    
    # Check completed work (Project Y is 3000.0)
    assert metrics['completed_work_value'] == 3000.0
    
    # Check ongoing work (Project X is 2000.0)
    assert metrics['ongoing_work_value'] == 2000.0

def test_get_pipeline_health(mock_deals_df):
    metrics = get_pipeline_health(mock_deals_df)
    
    # Total pipeline is 1000 + 5000 + 2500 = 8500
    assert metrics['total_pipeline_value'] == 8500.0
    assert metrics['total_deals'] == 3
    
    # High probability deals (>= 0.7) -> Deal B (1.0), Deal C (0.8)
    # Late stage value = 5000 + 2500 = 7500
    assert metrics['late_stage_value'] == 7500.0
    assert metrics['late_stage_count'] == 2
    
    # Average deal size = 8500 / 3 = 2833.333...
    assert round(metrics['average_deal_size'], 2) == 2833.33

def test_empty_dataframes():
    empty_df = pd.DataFrame()
    rev_metrics = get_revenue_metrics(empty_df, empty_df)
    assert rev_metrics['closed_deals_revenue'] == 0.0
    assert rev_metrics['ongoing_work_value'] == 0.0
    
    pipe_metrics = get_pipeline_health(empty_df)
    assert pipe_metrics['total_pipeline_value'] == 0.0
