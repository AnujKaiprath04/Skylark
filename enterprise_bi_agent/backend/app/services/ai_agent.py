import json
import os
import pandas as pd
import numpy as np
from openai import OpenAI
from groq import Groq
from typing import Dict, Any, Tuple

def get_llm_client() -> Tuple[Any, str]:
    """Returns an active LLM client (Groq first, then OpenAI) and its provider name."""
    groq_api_key = os.getenv("GROQ_API_KEY", "")
    openai_api_key = os.getenv("OPENAI_API_KEY", "")

    if groq_api_key:
        return Groq(api_key=groq_api_key), "groq"
    elif openai_api_key:
        return OpenAI(api_key=openai_api_key), "openai"
    return None, "none"

def generate_query_plan(user_query: str, metadata: Dict[str, Any]) -> Dict[str, Any]:
    """Uses LLM to generate a structured JSON query plan based on the metadata and user query."""
    client, provider = get_llm_client()
    if provider == "none":
        # Return fallback heuristic plan if no LLM key is configured
        return {
            "explanation": "No LLM configuration detected. Running fallback default visualization.",
            "group_by_column": metadata["columns"][0]["name"] if metadata["columns"] else None,
            "agg_column": metadata["columns"][1]["name"] if len(metadata["columns"]) > 1 else None,
            "agg_function": "count",
            "chart_type": "bar",
            "x_axis": metadata["columns"][0]["name"] if metadata["columns"] else None,
            "y_axis": metadata["columns"][1]["name"] if len(metadata["columns"]) > 1 else None
        }

    schema_str = json.dumps(metadata, indent=2)
    prompt = f"""
    You are an AI Data Analyst for an Enterprise BI Platform.
    Given a user query and the schema of the dataset (columns, types, missing counts, etc.), generate a structured query plan in JSON format.
    
    Dataset Schema:
    {schema_str}
    
    User Query: "{user_query}"
    
    JSON Schema:
    {{
      "explanation": "Brief explanation of what the query is doing",
      "group_by_column": "col_name or null",
      "agg_column": "col_name or null",
      "agg_function": "mean | sum | count | min | max or null",
      "filter_column": "col_name or null",
      "filter_op": "eq | gt | lt | contains or null",
      "filter_value": "value or null",
      "chart_type": "bar | line | pie | scatter | heatmap or null",
      "x_axis": "col_name or null",
      "y_axis": "col_name or null"
    }}
    
    Return ONLY a valid JSON object. Do not include markdown wraps or block indicators.
    """

    try:
        if provider == "groq":
            chat_completion = client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model="llama3-70b-8192",
                temperature=0.0
            )
        else: # openai
            chat_completion = client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model="gpt-4o",
                temperature=0.0
            )
        
        raw_res = chat_completion.choices[0].message.content.strip()
        # Clean potential markdown wrapping
        if raw_res.startswith("```json"):
            raw_res = raw_res.split("```json")[1].split("```")[0].strip()
        elif raw_res.startswith("```"):
            raw_res = raw_res.split("```")[1].split("```")[0].strip()
            
        return json.loads(raw_res)
    except Exception as e:
        # Fallback in case of parsing or api error
        return {
            "explanation": f"LLM parsing failed: {str(e)}. Defaulting to schema visualization.",
            "group_by_column": metadata["columns"][0]["name"] if metadata["columns"] else None,
            "agg_column": metadata["columns"][1]["name"] if len(metadata["columns"]) > 1 else None,
            "agg_function": "count",
            "chart_type": "bar",
            "x_axis": metadata["columns"][0]["name"] if metadata["columns"] else None,
            "y_axis": metadata["columns"][1]["name"] if len(metadata["columns"]) > 1 else None
        }

def execute_query_plan(df: pd.DataFrame, plan: Dict[str, Any]) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Executes the query plan on the dataframe using pandas operations."""
    res_df = df.copy()
    
    # 1. Apply Filter
    filter_col = plan.get("filter_column")
    filter_op = plan.get("filter_op")
    filter_val = plan.get("filter_value")
    
    if filter_col and filter_col in res_df.columns:
        try:
            if filter_op == "eq":
                res_df = res_df[res_df[filter_col] == filter_val]
            elif filter_op == "gt":
                res_df = res_df[res_df[filter_col] > float(filter_val)]
            elif filter_op == "lt":
                res_df = res_df[res_df[filter_col] < float(filter_val)]
            elif filter_op == "contains":
                res_df = res_df[res_df[filter_col].astype(str).str.contains(str(filter_val), case=False)]
        except Exception:
            pass # Keep dataset unfiltered if operations fail
            
    # 2. Apply Group-by / Aggregation
    grp_col = plan.get("group_by_column")
    agg_col = plan.get("agg_column")
    agg_fun = plan.get("agg_function")
    
    if grp_col and grp_col in res_df.columns and agg_col and agg_col in res_df.columns and agg_fun:
        try:
            res_df = res_df.groupby(grp_col)[agg_col].agg(agg_fun).reset_index()
        except Exception:
            pass
            
    # Cap size of response data to prevent massive payloads
    res_df = res_df.head(100)
    
    # Replace NaN with None
    res_df = res_df.replace({pd.NA: None, np.nan: None})
    
    chart_config = {
      "x_axis": plan.get("x_axis") or grp_col,
      "y_axis": plan.get("y_axis") or agg_col,
      "title": plan.get("explanation")
    }
    
    return res_df, chart_config

def generate_narrative_explanation(user_query: str, plan: Dict[str, Any], data_summary: str) -> str:
    """Uses LLM to summarize findings and generate business recommendations based on resulting data."""
    client, provider = get_llm_client()
    if provider == "none":
        return f"Query executed successfully: {plan.get('explanation')}. No LLM key is configured to generate the business narrative."

    prompt = f"""
    You are a Senior BI Architect and AI Business Consultant.
    The user asked: "{user_query}"
    
    A structured plan was executed:
    {json.dumps(plan, indent=2)}
    
    Here is a summary of the resulting data:
    {data_summary}
    
    Please provide:
    1. A concise, professional executive summary explaining the findings (2-3 sentences).
    2. Exactly 3 actionable business recommendations based directly on this data.
    
    Format your response in beautiful markdown (using headers and bullet points).
    """

    try:
        if provider == "groq":
            chat_completion = client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model="llama3-70b-8192",
                temperature=0.3
            )
        else: # openai
            chat_completion = client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model="gpt-4o",
                temperature=0.3
            )
        return chat_completion.choices[0].message.content.strip()
    except Exception as e:
        return f"Query executed successfully, but failed to compile narrative: {str(e)}"
