import os
import io
import json
import datetime
import pandas as pd
from typing import Dict, Any, List, Optional
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from dotenv import load_dotenv

# ReportLab for PDF generation
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable

# Load local modules
from monday_api import fetch_board_data, fetch_local_board_data
from data_cleaning import process_deals_board, process_work_orders_board
from analytics_engine import (
    generate_leadership_update,
    get_revenue_metrics,
    get_pipeline_health,
    get_sector_performance,
    get_operational_metrics,
    get_predictive_forecasting,
    detect_deal_risks,
    calculate_predictive_forecasting
)
from agent import process_query_with_agent

load_dotenv()

app = FastAPI(title="Monday.com BI Executive Agent API")

# Global Application State for cached dataframes
class AppState:
    data_loaded: bool = False
    active_source: str = "None"
    deals_df: Optional[pd.DataFrame] = None
    work_orders_df: Optional[pd.DataFrame] = None
    deals_meta: dict = {}
    work_meta: dict = {}

state = AppState()

# Automatically load data on startup
def initialize_data():
    monday_api_key = os.getenv("MONDAY_API_KEY", "")
    deals_board_id = os.getenv("DEALS_BOARD_ID", "")
    work_orders_board_id = os.getenv("WORK_ORDERS_BOARD_ID", "")
    
    if monday_api_key and deals_board_id and work_orders_board_id:
        try:
            print("Syncing data from Monday.com API...")
            raw_deals = fetch_board_data(deals_board_id)
            raw_work = fetch_board_data(work_orders_board_id)
            deals_df, deals_meta = process_deals_board(raw_deals)
            work_df, work_meta = process_work_orders_board(raw_work)
            
            state.deals_df = deals_df
            state.work_orders_df = work_df
            state.deals_meta = deals_meta
            state.work_meta = work_meta
            state.data_loaded = True
            state.active_source = "Monday.com API"
            print("Successfully synced from Monday.com API")
            return
        except Exception as e:
            print(f"Monday API Sync Failed: {e}. Falling back to CSV...")

    # Fallback to local CSV
    try:
        raw_deals = fetch_local_board_data("deals")
        raw_work = fetch_local_board_data("work_orders")
        deals_df, deals_meta = process_deals_board(raw_deals)
        work_df, work_meta = process_work_orders_board(raw_work)
        
        state.deals_df = deals_df
        state.work_orders_df = work_df
        state.deals_meta = deals_meta
        state.work_meta = work_meta
        state.data_loaded = True
        state.active_source = "Local Demo Data (CSV)"
        print("Loaded local CSV demo data successfully")
    except Exception as err:
        print(f"Failed to load local demo data: {err}")

initialize_data()

# Request Pydantic Schemas
class QueryRequest(BaseModel):
    query: str
    provider: Optional[str] = "Groq"  # "Groq" or "OpenAI"
    chat_history: Optional[List[Dict[str, str]]] = []

class SyncRequest(BaseModel):
    source: str  # "monday" or "local"

# API Endpoints
@app.get("/api/status")
def get_status():
    return {
        "data_loaded": state.data_loaded,
        "active_source": state.active_source,
        "deals_count": len(state.deals_df) if state.deals_df is not None else 0,
        "work_orders_count": len(state.work_orders_df) if state.work_orders_df is not None else 0,
        "has_groq_key": bool(os.getenv("GROQ_API_KEY")),
        "has_openai_key": bool(os.getenv("OPENAI_API_KEY"))
    }

@app.post("/api/sync")
def sync_data(req: SyncRequest):
    if req.source == "monday":
        monday_api_key = os.getenv("MONDAY_API_KEY", "")
        deals_board_id = os.getenv("DEALS_BOARD_ID", "")
        work_orders_board_id = os.getenv("WORK_ORDERS_BOARD_ID", "")
        if not monday_api_key or not deals_board_id or not work_orders_board_id:
            raise HTTPException(status_code=400, detail="Monday.com API key and Board IDs must be set in environment.")
        try:
            raw_deals = fetch_board_data(deals_board_id)
            raw_work = fetch_board_data(work_orders_board_id)
            deals_df, deals_meta = process_deals_board(raw_deals)
            work_df, work_meta = process_work_orders_board(raw_work)
            
            state.deals_df = deals_df
            state.work_orders_df = work_df
            state.deals_meta = deals_meta
            state.work_meta = work_meta
            state.data_loaded = True
            state.active_source = "Monday.com API"
            return {"status": "success", "source": state.active_source}
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Monday API Sync error: {str(e)}")
    else:
        try:
            raw_deals = fetch_local_board_data("deals")
            raw_work = fetch_local_board_data("work_orders")
            deals_df, deals_meta = process_deals_board(raw_deals)
            work_df, work_meta = process_work_orders_board(raw_work)
            
            state.deals_df = deals_df
            state.work_orders_df = work_df
            state.deals_meta = deals_meta
            state.work_meta = work_meta
            state.data_loaded = True
            state.active_source = "Local Demo Data (CSV)"
            return {"status": "success", "source": state.active_source}
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"CSV sync error: {str(e)}")

def parse_uploaded_file(file: UploadFile, board_type: str) -> list:
    contents = file.file.read()
    filename = file.filename.lower()
    if filename.endswith(".csv"):
        try:
            df = pd.read_csv(io.BytesIO(contents))
        except Exception:
            df = pd.read_csv(io.BytesIO(contents), skiprows=1)
    elif filename.endswith((".xlsx", ".xls")):
        df = pd.read_excel(io.BytesIO(contents))
    else:
        raise ValueError(f"Unsupported file type: '{file.filename}'. Please upload a CSV (.csv) or Excel (.xlsx) file.")

    if "Deal Name" in df.columns:
        df.rename(columns={"Deal Name": "name"}, inplace=True)
    elif "Deal name masked" in df.columns:
        df.rename(columns={"Deal name masked": "name"}, inplace=True)

    if "name" in df.columns:
        df.rename(columns={"name": "item_name"}, inplace=True)
    elif "item_name" not in df.columns and len(df.columns) > 0:
        df["item_name"] = df.iloc[:, 0]

    if "id" not in df.columns:
        df["id"] = [f"upload_{board_type}_{i}" for i in range(len(df))]

    df = df.where(df.notnull(), None)
    return df.to_dict(orient="records")

@app.post("/api/upload")
async def upload_data(
    deals_file: Optional[UploadFile] = File(None),
    work_orders_file: Optional[UploadFile] = File(None)
):
    if not deals_file and not work_orders_file:
        raise HTTPException(status_code=400, detail="Please select at least one file (Deals or Work Orders) to upload.")

    uploaded_sources = []

    if deals_file and deals_file.filename:
        try:
            raw_deals = parse_uploaded_file(deals_file, "deals")
            deals_df, deals_meta = process_deals_board(raw_deals)
            state.deals_df = deals_df
            state.deals_meta = deals_meta
            uploaded_sources.append(f"Deals: {deals_file.filename}")
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Error parsing Deals file '{deals_file.filename}': {str(e)}")

    if work_orders_file and work_orders_file.filename:
        try:
            raw_work = parse_uploaded_file(work_orders_file, "work_orders")
            work_df, work_meta = process_work_orders_board(raw_work)
            state.work_orders_df = work_df
            state.work_meta = work_meta
            uploaded_sources.append(f"Work Orders: {work_orders_file.filename}")
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Error parsing Work Orders file '{work_orders_file.filename}': {str(e)}")

    state.data_loaded = True
    source_label = ", ".join(uploaded_sources)
    state.active_source = f"Uploaded ({source_label})"
    return {
        "status": "success",
        "source": state.active_source,
        "deals_count": len(state.deals_df) if state.deals_df is not None else 0,
        "work_orders_count": len(state.work_orders_df) if state.work_orders_df is not None else 0
    }

@app.get("/api/summary")
def get_summary():
    if not state.data_loaded:
        raise HTTPException(status_code=400, detail="Data not loaded yet.")
    summary = generate_leadership_update(state.deals_df, state.work_orders_df)
    return summary

@app.get("/api/charts")
def get_charts():
    if not state.data_loaded:
        raise HTTPException(status_code=400, detail="Data not loaded yet.")
    
    pipeline_by_sector = []
    pipeline_by_stage = []
    work_by_status = []
    work_by_sector = []
    
    deals_df = state.deals_df
    work_df = state.work_orders_df
    
    if deals_df is not None and not deals_df.empty:
        if 'Sector' in deals_df.columns and 'Value' in deals_df.columns:
            s_df = deals_df.groupby('Sector')['Value'].sum().reset_index()
            s_df = s_df.sort_values(by='Value', ascending=False)
            pipeline_by_sector = s_df.to_dict(orient="records")
            
        if 'Stage' in deals_df.columns and 'Value' in deals_df.columns:
            st_df = deals_df.groupby('Stage')['Value'].sum().reset_index()
            st_df = st_df.sort_values(by='Value', ascending=False)
            pipeline_by_stage = st_df.to_dict(orient="records")
            
    if work_df is not None and not work_df.empty:
        if 'Status' in work_df.columns:
            w_st = work_df.groupby('Status').size().reset_index(name='count')
            work_by_status = w_st.to_dict(orient="records")
            
        if 'Sector' in work_df.columns and 'Value' in work_df.columns:
            w_sec = work_df.groupby('Sector')['Value'].sum().reset_index()
            w_sec = w_sec.sort_values(by='Value', ascending=False)
            work_by_sector = w_sec.to_dict(orient="records")
            
    return {
        "pipeline_by_sector": pipeline_by_sector,
        "pipeline_by_stage": pipeline_by_stage,
        "work_by_status": work_by_status,
        "work_by_sector": work_by_sector
    }

# ─────────────────────────────────────────────────────────────────────────────
# NEW FEATURE 1: Predictive Analytics Endpoint
# ─────────────────────────────────────────────────────────────────────────────
@app.get("/api/analytics/predictive")
def get_predictive_analytics():
    """Returns comprehensive predictive forecasting and deal risk intelligence."""
    if not state.data_loaded:
        raise HTTPException(status_code=400, detail="Data not loaded yet.")
    
    forecast = calculate_predictive_forecasting(state.deals_df, state.work_orders_df)
    risks = detect_deal_risks(state.deals_df, state.work_orders_df)
    
    return {
        "forecast": forecast,
        "risks": risks,
        "generated_at": datetime.datetime.utcnow().isoformat()
    }

# ─────────────────────────────────────────────────────────────────────────────
# NEW FEATURE 2: Records Grid Endpoint
# ─────────────────────────────────────────────────────────────────────────────
@app.get("/api/records")
def get_records():
    """Returns consolidated, clean record lists for the interactive data grid."""
    if not state.data_loaded:
        raise HTTPException(status_code=400, detail="Data not loaded yet.")
    
    records = []
    
    if state.deals_df is not None and not state.deals_df.empty:
        for _, row in state.deals_df.iterrows():
            record = {
                "id": str(row.get("id", "")),
                "type": "Deal",
                "item_name": str(row.get("item_name", "Unnamed Deal")),
                "Sector": str(row.get("Sector", "Unknown")),
                "Value": float(row.get("Value", 0.0)) if pd.notna(row.get("Value")) else 0.0,
                "Stage_Status": str(row.get("Stage", "Unknown")),
                "Probability": round(float(row.get("Probability", 0.0)) * 100, 1) if pd.notna(row.get("Probability")) else 0.0,
                "Date": str(row.get("Expected Close Date", ""))[:10] if pd.notna(row.get("Expected Close Date", None)) else ""
            }
            records.append(record)
    
    if state.work_orders_df is not None and not state.work_orders_df.empty:
        for _, row in state.work_orders_df.iterrows():
            record = {
                "id": str(row.get("id", "")),
                "type": "Work Order",
                "item_name": str(row.get("item_name", "Unnamed Project")),
                "Sector": str(row.get("Sector", "Unknown")),
                "Value": float(row.get("Value", 0.0)) if pd.notna(row.get("Value")) else 0.0,
                "Stage_Status": str(row.get("Status", "Unknown")),
                "Probability": None,
                "Date": str(row.get("End Date", ""))[:10] if pd.notna(row.get("End Date", None)) else ""
            }
            records.append(record)
    
    return {"records": records, "total": len(records)}

# ─────────────────────────────────────────────────────────────────────────────
# NEW FEATURE 3: PDF Executive Report Export
# ─────────────────────────────────────────────────────────────────────────────
@app.get("/api/export-pdf")
def export_pdf():
    """Generates and streams a styled executive PDF summary report."""
    if not state.data_loaded:
        raise HTTPException(status_code=400, detail="Data not loaded yet.")
    
    try:
        summary = generate_leadership_update(state.deals_df, state.work_orders_df)
        forecast = calculate_predictive_forecasting(state.deals_df, state.work_orders_df)
        risks = detect_deal_risks(state.deals_df, state.work_orders_df)
        
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            rightMargin=0.75 * inch,
            leftMargin=0.75 * inch,
            topMargin=0.75 * inch,
            bottomMargin=0.75 * inch
        )
        
        styles = getSampleStyleSheet()
        
        # Custom Styles
        title_style = ParagraphStyle('Title', parent=styles['Title'],
            fontSize=22, textColor=colors.HexColor('#6366f1'),
            spaceAfter=4, fontName='Helvetica-Bold')
        
        subtitle_style = ParagraphStyle('Subtitle', parent=styles['Normal'],
            fontSize=10, textColor=colors.HexColor('#94a3b8'),
            spaceAfter=20)
        
        section_style = ParagraphStyle('Section', parent=styles['Heading2'],
            fontSize=13, textColor=colors.HexColor('#f8fafc'),
            spaceBefore=16, spaceAfter=8, fontName='Helvetica-Bold',
            borderPad=4)
        
        body_style = ParagraphStyle('Body', parent=styles['Normal'],
            fontSize=9.5, textColor=colors.HexColor('#cbd5e1'),
            spaceAfter=4, leading=14)
        
        alert_style = ParagraphStyle('Alert', parent=styles['Normal'],
            fontSize=9, textColor=colors.HexColor('#fca5a5'),
            spaceAfter=4, leading=13, leftIndent=10)

        elements = []
        
        def fmt_currency(n):
            if not n: return "₹0.00"
            n = float(n)
            abs_n = abs(n)
            if abs_n >= 1e7: return f"₹{n/1e7:.2f} Cr"
            if abs_n >= 1e5: return f"₹{n/1e5:.2f} L"
            if abs_n >= 1e3: return f"₹{n/1e3:.2f} K"
            return f"₹{n:.2f}"
        
        now = datetime.datetime.now().strftime("%B %d, %Y %I:%M %p")
        
        # ── Title Block ──
        elements.append(Paragraph("Monday.com Executive BI Report", title_style))
        elements.append(Paragraph(f"AI-Powered Business Intelligence Summary  •  Generated {now}  •  Source: {state.active_source}", subtitle_style))
        elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#1e293b'), spaceAfter=12))
        
        # ── KPI Summary ──
        elements.append(Paragraph("📊 Executive KPI Snapshot", section_style))
        
        pipe = summary.get('pipeline_snapshot', {})
        rev = summary.get('revenue_snapshot', {})
        ops = summary.get('operational_snapshot', {})
        
        kpi_data = [
            ['Metric', 'Value', 'Detail'],
            ['Total Pipeline Value', fmt_currency(pipe.get('total_pipeline_value', 0)), f"{pipe.get('total_deals', 0)} active deals"],
            ['Weighted Forecast', fmt_currency(forecast.get('weighted_pipeline_value', 0)), f"Avg Prob: {forecast.get('avg_probability', 0):.1f}%"],
            ['Closed Deals Revenue', fmt_currency(rev.get('closed_deals_revenue', 0)), f"{rev.get('closed_deals_count', 0)} won"],
            ['Ongoing Work Value', fmt_currency(rev.get('ongoing_work_value', 0)), f"{ops.get('total_projects', 0)} projects"],
            ['Delayed Projects', str(ops.get('delayed_projects_count', 0)), fmt_currency(ops.get('delayed_projects_value', 0)) + ' at risk'],
        ]
        
        kpi_table = Table(kpi_data, colWidths=[2.5*inch, 2*inch, 2.5*inch])
        kpi_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1e293b')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.HexColor('#6366f1')),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE', (0,0), (-1,0), 10),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.HexColor('#0f172a'), colors.HexColor('#111827')]),
            ('TEXTCOLOR', (0,1), (-1,-1), colors.HexColor('#cbd5e1')),
            ('FONTNAME', (0,1), (-1,-1), 'Helvetica'),
            ('FONTSIZE', (0,1), (-1,-1), 9),
            ('ALIGN', (1,0), (-1,-1), 'CENTER'),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#1e293b')),
            ('TOPPADDING', (0,0), (-1,-1), 7),
            ('BOTTOMPADDING', (0,0), (-1,-1), 7),
            ('LEFTPADDING', (0,0), (-1,-1), 10),
            ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ]))
        elements.append(kpi_table)
        elements.append(Spacer(1, 14))
        
        # ── Revenue Forecast ──
        elements.append(Paragraph("🔮 Predictive Revenue Forecast", section_style))
        
        forecast_data = [
            ['Horizon', 'Weighted Forecast'],
            ['30-Day Forecast', fmt_currency(forecast.get('forecast_30_days', 0))],
            ['60-Day Forecast', fmt_currency(forecast.get('forecast_60_days', 0))],
            ['90-Day Forecast', fmt_currency(forecast.get('forecast_90_days', 0))],
        ]
        q = forecast.get('quarterly_forecast', {})
        for quarter, val in q.items():
            forecast_data.append([f'{quarter} Forecast', fmt_currency(val)])
        
        forecast_table = Table(forecast_data, colWidths=[3*inch, 3*inch])
        forecast_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1e293b')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.HexColor('#06b6d4')),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.HexColor('#0f172a'), colors.HexColor('#111827')]),
            ('TEXTCOLOR', (0,1), (-1,-1), colors.HexColor('#cbd5e1')),
            ('FONTNAME', (0,1), (-1,-1), 'Helvetica'),
            ('FONTSIZE', (0,0), (-1,-1), 9.5),
            ('ALIGN', (1,0), (-1,-1), 'CENTER'),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#1e293b')),
            ('TOPPADDING', (0,0), (-1,-1), 7),
            ('BOTTOMPADDING', (0,0), (-1,-1), 7),
            ('LEFTPADDING', (0,0), (-1,-1), 10),
        ]))
        elements.append(forecast_table)
        elements.append(Spacer(1, 14))
        
        # ── Sector Performance ──
        elements.append(Paragraph("🏢 Sector Performance Breakdown", section_style))
        sector_snap = summary.get('sector_snapshot', {})
        top_sectors = sector_snap.get('top_sectors_pipeline', {})
        
        if top_sectors:
            sector_data = [['Sector', 'Pipeline Value', 'Deal Count']]
            counts = sector_snap.get('top_sectors_pipeline_counts', {})
            for sector, val in list(top_sectors.items())[:8]:
                sector_data.append([sector, fmt_currency(val), str(counts.get(sector, '-'))])
            
            sector_table = Table(sector_data, colWidths=[2.5*inch, 2.5*inch, 2*inch])
            sector_table.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1e293b')),
                ('TEXTCOLOR', (0,0), (-1,0), colors.HexColor('#f59e0b')),
                ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.HexColor('#0f172a'), colors.HexColor('#111827')]),
                ('TEXTCOLOR', (0,1), (-1,-1), colors.HexColor('#cbd5e1')),
                ('FONTNAME', (0,1), (-1,-1), 'Helvetica'),
                ('FONTSIZE', (0,0), (-1,-1), 9),
                ('ALIGN', (1,0), (-1,-1), 'CENTER'),
                ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#1e293b')),
                ('TOPPADDING', (0,0), (-1,-1), 7),
                ('BOTTOMPADDING', (0,0), (-1,-1), 7),
                ('LEFTPADDING', (0,0), (-1,-1), 10),
            ]))
            elements.append(sector_table)
            elements.append(Spacer(1, 14))
        
        # ── Risk Alerts ──
        risk_items = risks.get('risk_items', [])
        if risk_items:
            elements.append(Paragraph("⚠️ Active Risk Alerts", section_style))
            for r in risk_items[:10]:
                sev_color = {'CRITICAL': '#ef4444', 'HIGH': '#f59e0b', 'MEDIUM': '#06b6d4'}.get(r.get('severity', ''), '#94a3b8')
                sev_style = ParagraphStyle('RiskAlert', parent=body_style,
                    textColor=colors.HexColor(sev_color), fontName='Helvetica-Bold', fontSize=9.5)
                elements.append(Paragraph(f"[{r.get('severity','?')}] {r.get('title','')}", sev_style))
                elements.append(Paragraph(r.get('description',''), body_style))
                elements.append(Spacer(1, 4))
        
        # ── Footer ──
        elements.append(Spacer(1, 20))
        elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#1e293b'), spaceAfter=8))
        elements.append(Paragraph(
            f"Confidential Executive Report  •  Monday.com BI Agent  •  {now}",
            ParagraphStyle('Footer', parent=body_style, alignment=1, fontSize=8, textColor=colors.HexColor('#475569'))
        ))
        
        doc.build(elements)
        buffer.seek(0)
        
        filename = f"executive_bi_report_{datetime.datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
        return StreamingResponse(
            buffer,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'}
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {str(e)}")

@app.post("/api/query")
def process_query(req: QueryRequest):
    if not state.data_loaded:
        raise HTTPException(status_code=400, detail="Data not loaded yet.")
        
    provider = req.provider if req.provider in ["Groq", "OpenAI"] else "Groq"
    response_text, context_used = process_query_with_agent(
        user_query=req.query,
        deals_df=state.deals_df,
        work_orders_df=state.work_orders_df,
        deals_metadata=state.deals_meta,
        work_orders_metadata=state.work_meta,
        llm_provider=provider,
        chat_history=req.chat_history or []
    )
    
    return {
        "response": response_text,
        "context_used": context_used,
        "provider": provider
    }

# Static file serving
static_dir = os.path.join(os.path.dirname(__file__), "static")
os.makedirs(static_dir, exist_ok=True)
app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/")
def read_root():
    index_path = os.path.join(static_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "Monday BI Executive Agent API is running. UI index.html not found."}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
