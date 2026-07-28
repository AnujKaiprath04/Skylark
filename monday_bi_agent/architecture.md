# System Architecture Design

## System Diagram

```mermaid
graph TD
    User([Founder / Exec]) -- Natural Language Query --> UI[Custom HTML5/JS Dashboard]
    UI -- Sync Data REST API --> Backend[FastAPI Backend]
    
    subgraph Data Pipeline
        Backend -- GraphQL Query --> Monday[Monday.com API]
        Monday -- JSON Response --> Backend
        Backend -- Raw Data --> Clean[Pandas Data Cleaning]
        Clean -- Clean Dataframes + Metadata --> InMemCache[(In-Memory Cache)]
    end
    
    UI -- "1. Context + Query" --> Agent[AI Agent Controller]
    
    subgraph AI & Analytics Engine
        Agent -- "2. Function Calls API" --> LLM[Groq Llama-3.3 / GPT-4o-mini]
        LLM -- "3. Tool Call Directive" --> Agent
        Agent -- "4. Execute Function" --> Analytics[Local Analytics Engine]
        Analytics -- "5. JSON Metrics" --> Agent
        Agent -- "6. Final Synthesis" --> LLM_reason[GPT-4o / Llama-3.3]
        LLM_reason -- "7. Explanatory Insight" --> Agent
    end
    
    Agent -- Insight + Data Caveats --> Backend
    Backend -- Markdown Response --> UI
    UI -- Renders Response & Updates Charts --> User
```

## Data Flow

1. **Extraction**: The Frontend triggers the `/api/sync` endpoint in `server.py` (FastAPI). The backend uses `monday_api.py` to query the configured `DEALS_BOARD_ID` and `WORK_ORDERS_BOARD_ID` via GraphQL.
2. **Cleaning & Transformation**: The raw list of dicts is passed to `data_cleaning.py`. This pipeline:
    - Normalizes fuzzy column names (e.g., 'Deal Size' -> 'Value').
    - Cleans numerical strings (e.g., '$2.4M' -> `2400000.0`).
    - Standardizes sectoral texts (e.g., 'eng' -> 'Energy').
    - Emits a "metadata" dictionary containing data quality warnings.
3. **Session Cache**: The clean Pandas DataFrames are cached in global memory within the FastAPI application state, allowing near-instantaneous chart rendering and agent queries.

## Query Flow

1. **Intent Understanding**: A user asks a question in the Chat UI. The prompt is sent to `/api/query`, handled by `agent.py`.
2. **Tool Selection**: The LLM evaluates the query against predefined analytics tools (e.g., `get_revenue_metrics`) and returns a JSON function call directive.
3. **Analytics Execution**: `agent.py` intercepts the tool call and executes pure Python functions in `analytics_engine.py`, which use vectorized Pandas operations for maximum speed.
4. **Insight Generation**: The calculated numerical results are injected into the LLM context for a final synthesis pass, producing a natural-language executive summary.
5. **Display**: The final markdown string is returned to the UI and rendered using `Marked.js`.

## Error Handling & Resiliency

- **API Failures**: Caught and propagated via HTTP 500/400 exceptions. The UI displays elegant toast notifications or overlays without breaking the application.
- **Malformed Data**: Handled defensively in `data_cleaning.py`. Missing columns default to safe values (`np.nan` or `0.0`) to ensure mathematical operations do not trigger `KeyError`s.
- **LLM Rate Limits**: Caught via overarching `try/except` blocks, returning friendly fallbacks indicating API congestion.
