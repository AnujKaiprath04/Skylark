import pandas as pd
import numpy as np
import os
from typing import Dict, Any, Tuple

def get_df_profile(df: pd.DataFrame) -> Dict[str, Any]:
    """Generates a summary profile of the dataframe."""
    profile = {
        "row_count": len(df),
        "col_count": len(df.columns),
        "columns": []
    }
    
    for col in df.columns:
        dtype = str(df[col].dtype)
        missing_count = int(df[col].isnull().sum())
        missing_pct = float(missing_count / len(df)) if len(df) > 0 else 0.0
        
        col_info = {
            "name": col,
            "type": dtype,
            "missing_count": missing_count,
            "missing_pct": missing_pct
        }
        
        # Add numeric stats
        if np.issubdtype(df[col].dtype, np.number):
            col_info["min"] = float(df[col].min()) if not df[col].empty else None
            col_info["max"] = float(df[col].max()) if not df[col].empty else None
            col_info["mean"] = float(df[col].mean()) if not df[col].empty else None
            col_info["median"] = float(df[col].median()) if not df[col].empty else None
            
        profile["columns"].append(col_info)
        
    return profile

def clean_dataframe(
    df: pd.DataFrame, 
    remove_duplicates: bool = True, 
    handle_missing: str = "drop", 
    detect_outliers: bool = False,
    outlier_method: str = "z_score"
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Performs data cleaning operations and returns cleaned DataFrame and audit details."""
    initial_rows = len(df)
    cleaning_audit = {}
    
    # 1. Remove duplicates
    if remove_duplicates:
        df = df.drop_duplicates()
        removed_dupes = initial_rows - len(df)
        cleaning_audit["removed_duplicates"] = removed_dupes
    else:
        cleaning_audit["removed_duplicates"] = 0
        
    # 2. Handle missing values
    rows_before_missing = len(df)
    if handle_missing == "drop":
        df = df.dropna()
        cleaning_audit["removed_missing_rows"] = rows_before_missing - len(df)
    elif handle_missing in ["mean", "median", "mode"]:
        fill_count = 0
        for col in df.columns:
            if np.issubdtype(df[col].dtype, np.number) and df[col].isnull().any():
                if handle_missing == "mean":
                    val = df[col].mean()
                elif handle_missing == "median":
                    val = df[col].median()
                else:  # mode
                    val = df[col].mode().iloc[0] if not df[col].mode().empty else 0
                
                fill_count += int(df[col].isnull().sum())
                df[col] = df[col].fillna(val)
        cleaning_audit["filled_missing_values"] = fill_count
        cleaning_audit["removed_missing_rows"] = 0
        
    # 3. Outlier detection (basic Z-score or IQR)
    # For simplicity in Phase 2, we flag outliers by capping or dropping
    if detect_outliers:
        outliers_count = 0
        for col in df.columns:
            if np.issubdtype(df[col].dtype, np.number):
                if outlier_method == "z_score":
                    mean = df[col].mean()
                    std = df[col].std()
                    if std > 0:
                        z_scores = (df[col] - mean) / std
                        outliers = np.abs(z_scores) > 3
                        outliers_count += int(outliers.sum())
                        # Cap outliers
                        df.loc[outliers, col] = np.clip(df.loc[outliers, col], mean - 3*std, mean + 3*std)
                elif outlier_method == "iqr":
                    q1 = df[col].quantile(0.25)
                    q3 = df[col].quantile(0.75)
                    iqr = q3 - q1
                    lower_bound = q1 - 1.5 * iqr
                    upper_bound = q3 + 1.5 * iqr
                    outliers = (df[col] < lower_bound) | (df[col] > upper_bound)
                    outliers_count += int(outliers.sum())
                    # Cap outliers
                    df.loc[outliers, col] = np.clip(df.loc[outliers, col], lower_bound, upper_bound)
        cleaning_audit["capped_outliers"] = outliers_count
    else:
        cleaning_audit["capped_outliers"] = 0
        
    cleaning_audit["final_rows"] = len(df)
    return df, cleaning_audit
