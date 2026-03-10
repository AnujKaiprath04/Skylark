# 💼 Monday.com Business Intelligence Agent

An AI-powered Business Intelligence agent that connects directly to Monday.com. It pulls messy data from your "Work Orders" and "Deals" boards, cleans it automatically, and lets you ask natural language questions to generate instant, data-backed executive insights.

---

## ✨ Key Features

*   **Zero-Shot Analytics:** Ask questions like *"What revenue did we close this month?"* and the AI will route the query to deterministic math functions.
*   **Dual-LLM Engine:** Run the agent using **OpenAI (GPT-4o)** or use **Groq (Llama-3.3-70b)** for lightning-fast, 100% free inference.
*   **Conversational Memory:** The agent remembers the last 10 messages, allowing you to ask natural follow-up questions seamlessly.
*   **Auto Data-Cleaning:** A resilient Pandas pipeline silently handles missing values, inconsistent text, and varying date formats.

---

## 🚀 Quick Setup Guide

Get the agent running locally in 3 minutes.

### 1. Install Requirements
Make sure you have Python 3.9+ installed.
```bash
pip install -r requirements.txt
```

### 2. Configure Environment Variables
Create a file named `.env` in the root folder of the project. You only need to provide an API key for the AI provider you want to use (Groq is free and recommended).

```env
# Monday.com API Token (Required)
MONDAY_API_KEY="your_monday_v2_api_token"

# Board IDs (Required)
DEALS_BOARD_ID="1234567890"        # Replace with your Deals board ID
WORK_ORDERS_BOARD_ID="0987654321" # Replace with your Work Orders board ID

# Choose ONE (or both) AI Providers:
GROQ_API_KEY="gsk_your_groq_key"   # Get for free at console.groq.com
OPENAI_API_KEY="sk-your_openai_key"  
```

### 3. Run the App
```bash
streamlit run app.py
```
The dashboard will open automatically in your browser at `http://localhost:8501`.

---

## 📊 Board Data Structure

To ensure the analytics math works perfectly, your Monday.com boards should follow this general structure:

### 1. Deals Board (Sales Pipeline)
*   **Name:** Deal Name 
*   **Sector** (Dropdown/Text): e.g., "Energy", "Tech"
*   **Value** (Numbers): Deal Size in dollars
*   **Stage** (Status): e.g., "Lead", "Negotiation", "Closed Won"

### 2. Work Orders Board (Project Execution)
*   **Name:** Project Name
*   **Sector** (Dropdown/Text)
*   **Value** (Numbers): Project Budget
*   **Status** (Status): e.g., "In Progress", "Done", "Delayed"

*(Note: The `BOARD_ID` is the string of numbers at the very end of your board's URL).*

---

## 🌐 Deploy to Streamlit Cloud (Optional)

Want to share this with others? You can host it for free!
1. Upload this folder to a GitHub repository.
2. Go to [share.streamlit.io](https://share.streamlit.io/) and click **New App**.
3. Select your repository and set the main file to `app.py`.
4. Click **Advanced Settings** and paste your `.env` variables into the **Secrets** box using TOML format:
   ```toml
   MONDAY_API_KEY="your_monday_v2_api_token"
   GROQ_API_KEY="gsk_your_groq_key"
   DEALS_BOARD_ID="1234567890"
   WORK_ORDERS_BOARD_ID="0987654321"
   ```
5. Click **Deploy!**
