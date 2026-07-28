# Decision Log

## Interpretation of "Leadership Updates"
**Requirement:** *"The agent should help prepare data for leadership updates."*

**My Interpretation:** Foundational leaders and execs don't just ask one-off questions; they need weekly comprehensive summaries tying operational delivery to sales pipelines. 
**Implementation:** I built a "Leadership Update" generator that runs asynchronously alongside the chat interface. In the Streamlit app's sidebar/expander, clicking "Generate Executive Summary" pulls holistic BI metrics from the `analytics_engine.py`. It provides an instant global snapshot—Total Pipeline, Closed Revenue, Ongoing Work Value, and Delayed Projects—acting as an automated dashboard that replaces the manual effort of creating weekly slide decks. In the agent context, a `generate_leadership_update` tool was added so a user can just type "Give me my weekly leadership update."

## Tradeoffs & Assumptions

### 1. Technology Stack Choices
- **Streamlit vs. Next.js/FastAPI**: Chosen **Streamlit** for speed to market and out-of-the-box data visualization capabilities. It manages state effectively for chat interfaces (`st.session_state`) and is perfectly tailored for BI dashboarding in Python without splitting the stack between frontend (React) and backend (FastAPI).
- **Pandas Dataframes vs Vector DB or SQL**: Since Monday boards usually contain thousands of records (not millions), doing operations in-memory using **Pandas** is faster, cheaper, and avoids the complexity of spinning up Postgres or an external Vector DB. Pandas gives highly deterministic math, ensuring precision (LLMs hallucinate math, Pandas does not).
- **OpenAI Function Calling vs LangChain/LlamaIndex**: Skipped heavy frameworks like Langchain to reduce overhead, latency, and abstraction bloat. The official OpenAI SDK provides native, explicit function calling APIs which are deeply reliable and simpler to debug.

### 2. Design Choices
- **Decoupling Data Cleaning from Analytics**: Separated `data_cleaning.py` and `analytics_engine.py`. Cleaning handles the messy inconsistencies of human input, translating chaos into standardized tables. The Analytics Engine operates under the assumption that the data is clean. This separation of concerns mimics production ETL pipelines.
- **Deduplication strategy**: Assuming that `monday.com` row IDs are unique across syncs. We deduplicate using the `.drop_duplicates(subset=['id'], keep='last')` logic.

### 3. Handling Messy Data
- **Soft Mappings**: Instead of strict column name requirements, `data_cleaning.py` uses substring matching (e.g., mapping "amount", "deal size", or "revenue" securely to a standardized "Value" column).
- **Confidence Warnings**: The cleaning step returns metadata about imputed metrics or missing columns. The AI agent System Prompt pushes this context to the LLM, prompting it to say things like "Note: 12 deals lacked sector labels, so this analysis may be slightly incomplete" ensuring executives don't make fully blind multi-million dollar decisions based on bad data.

### 4. What I'd Do Differently With More Time
- Implement **Webhooks**: Rather than hitting a "Sync Data" button, I'd set up Monday.com native webhooks to push row-level mutations to a Postgres database, allowing the AI to query real-time data immediately.
- **RAG for Qualitative Context**: Currently, the agent analyzes quantitative fields (Value, Stage, Date). With more time, I'd index the "updates" or "comments" section of Monday.com items using Embeddings, allowing founders to ask: "Why is the Delta project delayed?", to which the AI could summarize the PM's latest written update.
- **Granular Auth**: Implement OAuth 2.0 flows for Monday.com and tie data access strictly to the logged-in user's RBAC (Role-Based Access Control) permissions.
