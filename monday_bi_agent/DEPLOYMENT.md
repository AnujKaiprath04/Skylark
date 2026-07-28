# 🐳 Monday.com BI Executive Agent - Docker & Deployment Guide

This project has been transformed into a full custom Web Application featuring:
- **Frontend:** Glassmorphic HTML5 / CSS3 / JavaScript (with Chart.js & Marked.js)
- **Backend:** FastAPI (Python) with Uvicorn
- **AI Agent Engine:** Dual-LLM (Groq Llama-3.3-70b & OpenAI GPT-4o) + Monday.com GraphQL API

---

## ⚡ Option 1: Run Locally via Python (FastAPI)

1. Make sure Python 3.9+ is installed.
2. Install requirements:
   ```bash
   pip install -r requirements.txt
   ```
3. Start the application:
   ```bash
   python server.py
   # OR: uvicorn server:app --reload --port 8000
   ```
4. Open [http://localhost:8000](http://localhost:8000) in your browser.

---

## 🐳 Option 2: Run using Docker

### 1. Build the Docker Image
```bash
docker build -t monday-bi-agent .
```

### 2. Run the Container
```bash
docker run -d -p 8000:8000 --env-file .env --name monday_bi_agent monday-bi-agent
```
The application will be live at `http://localhost:8000`.

---

## 🐙 Option 3: Run using Docker Compose (Recommended)

Simply execute:
```bash
docker-compose up -d --build
```

To stop the container:
```bash
docker-compose down
```

---

## ☁️ Deployment to Cloud Hosts (Render / Railway / AWS / DigitalOcean)

### Deploy to Render / Railway
1. Push this repository to GitHub.
2. Create a new **Web Service** on [Render](https://render.com) or [Railway](https://railway.app).
3. Select **Docker** as the Environment.
4. Add your `.env` variables (`MONDAY_API_KEY`, `GROQ_API_KEY`, `DEALS_BOARD_ID`, `WORK_ORDERS_BOARD_ID`) in the Environment Variables dashboard.
5. Click **Deploy**!
