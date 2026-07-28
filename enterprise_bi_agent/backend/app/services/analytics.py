import pandas as pd
import numpy as np
from typing import Dict, Any, List

def get_descriptive_stats(df: pd.DataFrame) -> Dict[str, Any]:
    """Calculates descriptive statistics for numerical columns."""
    desc = df.describe(include=[np.number])
    # Replace NaN with None for JSON compliance
    desc = desc.replace({pd.NA: None, np.nan: None})
    return desc.to_dict()

def get_correlation_matrix(df: pd.DataFrame) -> Dict[str, Any]:
    """Calculates Pearson correlation matrix for numerical columns."""
    numeric_df = df.select_dtypes(include=[np.number])
    if numeric_df.empty:
        return {"columns": [], "matrix": []}
    
    corr = numeric_df.corr().replace({pd.NA: None, np.nan: None})
    return {
        "columns": list(numeric_df.columns),
        "matrix": corr.values.tolist()
    }

def get_grouped_data(
    df: pd.DataFrame, 
    group_by_col: str, 
    agg_col: str, 
    agg_func: str = "mean"
) -> List[Dict[str, Any]]:
    """Performs group-by and aggregation on the dataframe."""
    if group_by_col not in df.columns or agg_col not in df.columns:
        raise ValueError("Invalid columns selected for grouping/aggregation.")
        
    # Perform aggregation
    grouped = df.groupby(group_by_col)[agg_col].agg(agg_func).reset_index()
    
    # Replace NaN with None
    grouped = grouped.replace({pd.NA: None, np.nan: None})
    
    return grouped.to_dict(orient="records")
