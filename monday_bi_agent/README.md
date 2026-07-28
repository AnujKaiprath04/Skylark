# 💼 Monday.com Business Intelligence Agent

An AI-powered Business Intelligence agent that connects directly to Monday.com. It pulls messy data from your "Work Orders" and "Deals" boards, cleans it automatically, and lets you ask natural language questions to generate instant, data-backed executive insights.

---

## ✨ Academic & Project Highlights

*   **Modern Web Architecture:** Built on a lightning-fast **FastAPI** backend with a custom **HTML5/JS** glassmorphic frontend. Fully containerized with **Docker**.
*   **Zero-Shot Analytics:** Ask questions like *"What revenue did we close this month?"* and the AI will route the query to deterministic math functions using tool-calling.
*   **Dual-LLM Engine:** Run the agent using **OpenAI (GPT-4o)** or use **Groq (Llama-3.3-70b)** for ultra-low latency, free inference.
*   **Auto Data-Cleaning Pipeline:** A resilient Pandas pipeline silently handles missing values, inconsistent text, and varying date formats before rendering them in Chart.js.

---

## 🚀 Quick Setup Guide

Get the complete environment running locally in 2 minutes using Docker.

### 1. Configure Environment Variables
Create a file named `.env` in the root folder of the project.

```env
# Monday.com API Token (Required)
MONDAY_API_KEY="your_monday_v2_api_token"

# Board IDs (Required)
DEALS_BOARD_ID="1234567890"        
WORK_ORDERS_BOARD_ID="0987654321" 

# Choose ONE (or both) AI Providers:
GROQ_API_KEY="gsk_your_groq_key"   
OPENAI_API_KEY="sk-your_openai_key"  
```

### 2. Run with Docker Compose
Make sure you have Docker Desktop installed.
```bash
docker-compose up -d --build
```
The dashboard will open automatically in your browser at `http://localhost:8000`.

*(Alternatively, to run without Docker, you can run `pip install -r requirements.txt` followed by `python server.py`)*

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

## ☁️ Deployment (Cloud Ready)

Because this project is containerized, it can be deployed anywhere:
1. Upload this folder to a GitHub repository.
2. Deploy as a Docker Web Service on **Render, Railway, or AWS App Runner**.
3. Add your `.env` variables in the cloud console.
