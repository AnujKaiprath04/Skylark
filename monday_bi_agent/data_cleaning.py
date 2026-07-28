import pandas as pd
import numpy as np
import re
from typing import Tuple, Dict, Any

def extract_numeric_value(val):
    """
    Robust numeric extraction from messy strings like '$2.4M', ' 5,000 ', '100k', etc.
    Returns float or NaN.
    """
    if pd.isna(val) or val is None or val == '':
        return np.nan
        
    if isinstance(val, (int, float)):
        return float(val)
        
    val_str = str(val).lower().strip()
    
    # Handle multipliers
    multiplier = 1
    if 'm' in val_str or 'mil' in val_str:
        multiplier = 1_000_000
    elif 'k' in val_str:
        multiplier = 1_000
    elif 'b' in val_str or 'bil' in val_str:
        multiplier = 1_000_000_000
        
    # Extract all digits, decimal points, and negative signs
    numeric_chars = re.sub(r'[^\d\.-]', '', val_str)
    
    try:
        if numeric_chars:
            return float(numeric_chars) * multiplier
        else:
            return np.nan
    except ValueError:
        return np.nan

def standardize_sector(val):
    """
    Normalizes messy sector names.
    E.g. 'eng', 'energy', 'Energy Sect.' -> 'Energy'
    """
    if pd.isna(val) or not val:
        return "Unknown"
        
    v = str(val).lower().strip()
    
    if 'eng' in v or 'energy' in v:
        return 'Energy'
    elif 'tech' in v or 'it' in v or 'software' in v:
        return 'Technology'
    elif 'health' in v or 'med' in v:
        return 'Healthcare'
    elif 'fin' in v or 'bank' in v:
        return 'Finance'
    elif 'gov' in v or 'public' in v:
        return 'Government'
    elif 'retail' in v or 'commerce' in v:
        return 'Retail'
    elif 'mfg' in v or 'manufact' in v:
        return 'Manufacturing'
        
    # Capitalize first letter if no specific map found
    return val.strip().title()

def _clean_dataframe(df: pd.DataFrame, mappings: dict) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Generic cleaning function that returns df and metadata about data quality"""
    df = df.copy()
    metadata = {
        "total_records_initial": len(df),
        "total_records_final": 0,
        "missing_values_imputed": 0,
        "anomalous_records_dropped": 0,
        "confidence_warnings": []
    }
    
    if df.empty:
        return df, metadata
        
    # Rename columns based on mappings (fuzzy match or exact match)
    # The keys in mappings are the standard names we want, values are lists of possible messy names
    rename_dict = {}
    for standard_col, messy_options in mappings.items():
        for col in df.columns:
            if any(opt.lower() in col.lower() for opt in messy_options):
                rename_dict[col] = standard_col
                break # break to only map to one column
                
    df.rename(columns=rename_dict, inplace=True)
    
    # Ensure standard columns exist, even if missing in original data (prevent key errors)
    for standard_col in mappings.keys():
        if standard_col not in df.columns:
            df[standard_col] = np.nan
            metadata["confidence_warnings"].append(f"Expected column '{standard_col}' was completely missing from the board.")

    # 1. Clean Sector
    if 'Sector' in df.columns:
        empty_sectors = df['Sector'].isna().sum() + (df['Sector'] == '').sum()
        if empty_sectors > 0:
             metadata["confidence_warnings"].append(f"{empty_sectors} records were missing sector labels. Categorized as 'Unknown'.")
        df['Sector'] = df['Sector'].apply(standardize_sector)
        metadata["missing_values_imputed"] += empty_sectors
        
    # 2. Clean Value (Revenue/Project Value)
    if 'Value' in df.columns:
        invalid_vals = df['Value'].isna().sum()
        df['Value'] = df['Value'].apply(extract_numeric_value)
        # Fill missing values with 0 or drop them based on business logic. 
        # For pipeline/revenue, NaN usually means $0 or not yet estimated.
        df['Value'] = df['Value'].fillna(0)
        metadata["missing_values_imputed"] += invalid_vals

    # 3. Clean Dates
    date_cols = ['Expected Close Date', 'Start Date', 'End Date']
    for date_col in date_cols:
        if date_col in df.columns:
            # coerce invalid formats to NaT (Not a Time)
            df[date_col] = pd.to_datetime(df[date_col], errors='coerce')
            
    # 4. Clean probabilities
    if 'Probability' in df.columns:
        # e.g., '80%', '0.8', '80'
        df['Probability'] = df['Probability'].apply(extract_numeric_value)
        # Normalize to 0-1 scale if they are 1-100
        df.loc[df['Probability'] > 1, 'Probability'] = df['Probability'] / 100
        df['Probability'] = df['Probability'].fillna(0)
        
    # Deduplicate based on common ID. Since monday gives unique item ids, we check 'id' column
    if 'id' in df.columns:
        initial_len = len(df)
        df.drop_duplicates(subset=['id'], keep='last', inplace=True)
        if initial_len > len(df):
            metadata["confidence_warnings"].append(f"Removed {initial_len - len(df)} duplicate records based on Monday ID.")
            
    metadata["total_records_final"] = len(df)
    return df, metadata

def process_deals_board(raw_data: list) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    df = pd.DataFrame(raw_data)
    
    mappings = {
        'Sector': ['sector', 'industry', 'vertical', 'business unit', 'domain', 'category'],
        'Value': ['value', 'amount', 'deal size', 'revenue', 'contract value', 'arr', 'tcv', 'opp size', 'est. value'],
        'Stage': ['stage', 'pipeline stage', 'deal stage', 'phase', 'sales stage', 'status'],
        'Expected Close Date': ['close date', 'expected close', 'closing', 'target close', 'target date', 'est close', 'due date'],
        'Probability': ['probability', 'chance', 'prob', 'confidence', 'win rate', 'likelihood', 'win %']
    }
    
    return _clean_dataframe(df, mappings)

def process_work_orders_board(raw_data: list) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    df = pd.DataFrame(raw_data)
    
    mappings = {
        'Sector': ['sector', 'industry', 'vertical', 'business unit', 'domain', 'category'],
        'Value': ['value', 'amount', 'project value', 'budget', 'cost', 'contract value', 'total value'],
        'Status': ['status', 'completion status', 'state', 'progress status', 'order status', 'phase', 'stage'],
        'Start Date': ['start date', 'kickoff', 'commence', 'started date'],
        'End Date': ['end date', 'completion date', 'delivery date', 'target completion', 'deadline', 'due date']
    }
    
    return _clean_dataframe(df, mappings)

