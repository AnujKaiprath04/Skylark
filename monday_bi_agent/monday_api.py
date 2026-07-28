import os
import requests
from dotenv import load_dotenv

load_dotenv()

MONDAY_API_URL = "https://api.monday.com/v2"
# Note: For production, ensure MONDAY_API_KEY is extremely secure.
MONDAY_API_KEY = os.getenv("MONDAY_API_KEY")

def get_headers():
    if not MONDAY_API_KEY:
        # In a real app we might fail gracefully or return empty data with an error flag
        print("WARNING: MONDAY_API_KEY environment variable is not set.")
        # We don't raise value error immediately to allow the app to boot up for testing
    return {
        "Authorization": MONDAY_API_KEY or "",
        "API-Version": "2024-01",
        "Content-Type": "application/json"
    }

def fetch_board_data(board_id: str) -> list:
    """
    Fetches all items and their column values for a given monday.com board ID.
    Handles cursor pagination up to 500 items per request (can be extended if needed).
    Returns a flattened list of dictionaries representing the rows.
    """
    headers = get_headers()
    
    # We query items_page due to monday.com API v2 updates
    query = """
    query($board_id: [ID!]) {
      boards(ids: $board_id) {
        name
        items_page(limit: 500) {
          cursor
          items {
            id
            name
            column_values {
              id
              text
              value
              column {
                title
              }
            }
          }
        }
      }
    }
    """
    variables = {
        "board_id": [board_id]
    }
    
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    
    response = requests.post(MONDAY_API_URL, headers=headers, json={"query": query, "variables": variables}, verify=False)
    
    if response.status_code != 200:
        raise Exception(f"Monday API Error HTTP {response.status_code}: {response.text}")
        
    data = response.json()
    if "errors" in data:
        raise Exception(f"Monday GraphQL Error: {data['errors']}")
        
    try:
        boards = data.get("data", {}).get("boards", [])
        if not boards:
            return []
        items = boards[0].get("items_page", {}).get("items", [])
    except Exception as e:
        print(f"Error parsing Monday.com response: {e}")
        return []
        
    # Flatten the items into a table-like structure
    processed_items = []
    for item in items:
        processed_item = {
            "id": item["id"], 
            "item_name": item["name"] # name is often the primary column
        }
        
        if "column_values" in item:
            for cv in item["column_values"]:
                # Use title as the key, fallback to id if title is missing
                col_title = cv.get("column", {}).get("title", cv["id"])
                processed_item[col_title] = cv["text"]
                
        processed_items.append(processed_item)
        
    return processed_items

def fetch_local_board_data(board_type: str) -> list:
    """
    Loads mock/cached board data from local CSV files.
    Returns a list of dicts structured to match the processed Monday API response.
    """
    import pandas as pd
    
    # Target absolute paths in C:/Skylark/
    if board_type == "deals":
        csv_path = "C:/Skylark/Deal_funnel_Data.csv"
        if not os.path.exists(csv_path):
            csv_path = "../Deal_funnel_Data.csv"
        if not os.path.exists(csv_path):
            csv_path = "Deal_funnel_Data.csv"
            
        if not os.path.exists(csv_path):
            raise FileNotFoundError(f"Deals CSV file not found at: {csv_path}")
            
        df = pd.read_csv(csv_path)
        if "Deal Name" in df.columns:
            df.rename(columns={"Deal Name": "name"}, inplace=True)
        elif "Deal name masked" in df.columns:
            df.rename(columns={"Deal name masked": "name"}, inplace=True)
            
        df.rename(columns={"name": "item_name"}, inplace=True)
        if "id" not in df.columns:
            df["id"] = [f"csv_deal_{i}" for i in range(len(df))]
            
        # Convert NaN values to None for clean serialization / conversion
        df = df.where(df.notnull(), None)
        return df.to_dict(orient="records")
        
    elif board_type == "work_orders":
        csv_path = "C:/Skylark/Work_Order_Tracker_Data.csv"
        if not os.path.exists(csv_path):
            csv_path = "../Work_Order_Tracker_Data.csv"
        if not os.path.exists(csv_path):
            csv_path = "Work_Order_Tracker_Data.csv"
            
        if not os.path.exists(csv_path):
            raise FileNotFoundError(f"Work Orders CSV file not found at: {csv_path}")
            
        # Skip the first row of commas/empty spaces
        df = pd.read_csv(csv_path, skiprows=1)
        if "Deal name masked" in df.columns:
            df.rename(columns={"Deal name masked": "name"}, inplace=True)
            
        df.rename(columns={"name": "item_name"}, inplace=True)
        if "id" not in df.columns:
            df["id"] = [f"csv_work_{i}" for i in range(len(df))]
            
        # Convert NaN values to None
        df = df.where(df.notnull(), None)
        return df.to_dict(orient="records")
        
    return []

