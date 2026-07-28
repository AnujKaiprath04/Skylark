import os
import pickle
import pandas as pd
import numpy as np
from typing import Dict, Any, Tuple, List
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier
from sklearn.metrics import r2_score, mean_squared_error, accuracy_score, classification_report
from statsmodels.tsa.holtwinters import ExponentialSmoothing

def train_regression(df: pd.DataFrame, features: List[str], target: str) -> Tuple[Any, Dict[str, Any]]:
    """Trains a Random Forest Regressor and returns the model and performance metrics."""
    # Clean data (drop missing values in features/target)
    clean_df = df[features + [target]].dropna()
    if clean_df.empty:
        raise ValueError("No valid data remaining after removing missing values.")

    X = clean_df[features]
    y = clean_df[target]

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    model = RandomForestRegressor(n_estimators=100, random_state=42)
    model.fit(X_train, y_train)

    preds = model.predict(X_test)
    r2 = float(r2_score(y_test, preds))
    rmse = float(np.sqrt(mean_squared_error(y_test, preds)))
    mae = float(np.mean(np.abs(y_test - preds)))

    metrics = {
        "r2_score": r2,
        "rmse": rmse,
        "mae": mae,
        "sample_size": len(clean_df)
    }

    return model, metrics

def train_classification(df: pd.DataFrame, features: List[str], target: str) -> Tuple[Any, Dict[str, Any]]:
    """Trains a Random Forest Classifier and returns the model and performance metrics."""
    clean_df = df[features + [target]].dropna()
    if clean_df.empty:
        raise ValueError("No valid data remaining after removing missing values.")

    X = clean_df[features]
    y = clean_df[target]

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    model = RandomForestClassifier(n_estimators=100, random_state=42)
    model.fit(X_train, y_train)

    preds = model.predict(X_test)
    acc = float(accuracy_score(y_test, preds))
    
    # Calculate simple precision/recall manually for simplicity & safety
    metrics = {
        "accuracy": acc,
        "sample_size": len(clean_df)
    }

    return model, metrics

def generate_forecast(df: pd.DataFrame, date_col: str, value_col: str, periods: int) -> Tuple[List[float], List[str]]:
    """Generates a Holt-Winters Exponential Smoothing forecast."""
    # Ensure date column is datetime and sorted
    df = df.copy()
    df[date_col] = pd.to_datetime(df[date_col])
    df = df.sort_values(date_col).dropna(subset=[date_col, value_col])
    
    if len(df) < 5:
        raise ValueError("At least 5 historical data points are required for time-series forecasting.")

    series = df.set_index(date_col)[value_col]
    
    try:
        # Fit Holt-Winters Exponential Smoothing
        model = ExponentialSmoothing(series, trend='add', seasonal=None, initialization_method="estimated")
        fit_model = model.fit()
        forecast = fit_model.forecast(periods)
    except Exception:
        # Fallback: Simple Linear Regression over numeric time index if Holt-Winters fails
        x_idx = np.arange(len(series)).reshape(-1, 1)
        y_val = series.values
        from sklearn.linear_model import LinearRegression
        lr = LinearRegression()
        lr.fit(x_idx, y_val)
        
        future_idx = np.arange(len(series), len(series) + periods).reshape(-1, 1)
        forecast_vals = lr.predict(future_idx)
        forecast = pd.Series(forecast_vals)
        
    # Generate future dates
    last_date = series.index[-1]
    # Check frequency of historical dates to infer period (default to Days)
    freq = pd.infer_freq(series.index) or 'D'
    future_dates = pd.date_range(start=last_date, periods=periods + 1, freq=freq)[1:]
    
    # Replace NaN with None
    forecast_list = [float(x) if not np.isnan(x) else None for x in forecast]
    dates_list = [d.strftime('%Y-%m-%d') for d in future_dates]
    
    return forecast_list, dates_list
