import streamlit as st
import pandas as pd
import os
from dotenv import load_dotenv

# Load local modules
from monday_api import fetch_board_data, fetch_local_board_data
from data_cleaning import process_deals_board, process_work_orders_board
from analytics_engine import generate_leadership_update
from agent import process_query_with_agent

# Initialize environment
load_dotenv()

st.set_page_config(
    page_title="Monday.com BI Executive Agent",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for premium Glassmorphic dark theme and Outfit font
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700;800&display=swap');

    /* Global Typography Override */
    html, body, [class*="css"], .stMarkdown {
        font-family: 'Outfit', sans-serif !important;
    }

    /* Slick Title & Gradient Header styling */
    h1 {
        background: linear-gradient(90deg, #5a6eff, #00f2fe);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-weight: 800 !important;
        margin-bottom: 5px !important;
    }

    /* Custom Metric Card styling */
    div[data-testid="metric-container"] {
        background: linear-gradient(135deg, rgba(30, 41, 59, 0.7), rgba(15, 23, 42, 0.85)) !important;
        border: 1px solid rgba(255, 255, 255, 0.08) !important;
        border-radius: 16px !important;
        padding: 20px 22px !important;
        box-shadow: 0 4px 30px rgba(0, 0, 0, 0.2) !important;
        backdrop-filter: blur(10px) !important;
        transition: transform 0.3s cubic-bezier(0.175, 0.885, 0.32, 1.275), box-shadow 0.3s ease, border-color 0.3s ease !important;
    }
    
    div[data-testid="metric-container"]:hover {
        transform: translateY(-4px) !important;
        box-shadow: 0 10px 25px rgba(90, 110, 255, 0.2) !important;
        border-color: rgba(90, 110, 255, 0.4) !important;
    }
    
    /* Metric Label */
    div[data-testid="metric-container"] label {
        color: #94a3b8 !important;
        font-weight: 600 !important;
        font-size: 13px !important;
        text-transform: uppercase !important;
        letter-spacing: 0.8px !important;
    }
    
    /* Metric Value */
    div[data-testid="metric-container"] div[data-testid="stMetricValue"] {
        font-size: 30px !important;
        font-weight: 800 !important;
        color: #f8fafc !important;
        background: linear-gradient(120deg, #ffffff, #cbd5e1) !important;
        -webkit-background-clip: text !important;
        -webkit-text-fill-color: transparent !important;
    }
    
    /* Chat Bubble Enhancements */
    div[data-testid="stChatMessage"] {
        border-radius: 16px !important;
        padding: 16px !important;
        margin-bottom: 12px !important;
        box-shadow: 0 4px 15px rgba(0,0,0,0.1) !important;
        border: 1px solid rgba(255,255,255,0.04) !important;
    }
    
    div[data-testid="stChatMessage"][data-testid="stChatMessage-user"] {
        background-color: rgba(90, 110, 255, 0.12) !important;
        border-left: 5px solid #5a6eff !important;
    }
    
    div[data-testid="stChatMessage"][data-testid="stChatMessage-assistant"] {
        background-color: rgba(30, 41, 59, 0.45) !important;
        border-left: 5px solid #00f2fe !important;
    }

    /* Sidebar Background styling */
    [data-testid="stSidebar"] {
        background-color: #0f172a !important;
        border-right: 1px solid rgba(255,255,255,0.05) !important;
    }
    
    /* Buttons styles override */
    .stButton>button {
        border-radius: 20px !important;
        font-weight: 600 !important;
        transition: all 0.2s ease !important;
    }
    
    /* Primary buttons */
    .stButton>button[kind="secondaryFormSubmit"], .stButton>button[kind="primary"] {
        background: linear-gradient(135deg, #5a6eff, #00f2fe) !important;
        color: white !important;
        border: none !important;
        box-shadow: 0 4px 15px rgba(90, 110, 255, 0.25) !important;
    }
</style>
""", unsafe_allow_html=True)

# App Title & Header
st.title("Monday.com BI Executive Agent")
st.markdown("Ask strategic business questions about your pipeline and operational work orders.")

# Helper to format numbers compactly
def format_large_number(num):
    if pd.isna(num) or num is None:
        return "$0.00"
    abs_num = abs(num)
    if abs_num >= 1_000_000_000:
        return f"${num / 1_000_000_000:.2f}B"
    elif abs_num >= 1_000_000:
        return f"${num / 1_000_000:.2f}M"
    elif abs_num >= 1_000:
        return f"${num / 1_000:.2f}K"
    else:
        return f"${num:.2f}"

# Session State for caching data and chat history
if "messages" not in st.session_state:
    st.session_state.messages = []
if "data_loaded" not in st.session_state:
    st.session_state.data_loaded = False
if "deals_df" not in st.session_state:
    st.session_state.deals_df = None
if "work_orders_df" not in st.session_state:
    st.session_state.work_orders_df = None
if "active_source" not in st.session_state:
    st.session_state.active_source = None

# Sidebar Configuration
with st.sidebar:
    st.header("Configuration")
    
    # Environment variables are loaded automatically from .env
    monday_api_key = os.getenv("MONDAY_API_KEY", "")
    openai_api_key = os.getenv("OPENAI_API_KEY", "")
    groq_api_key = os.getenv("GROQ_API_KEY", "")
    work_orders_board_id = os.getenv("WORK_ORDERS_BOARD_ID", "")
    deals_board_id = os.getenv("DEALS_BOARD_ID", "")
    
    st.divider()
    
    # Data Source Toggle (Defaulting to Monday API but fallbacks are automated)
    data_source = st.radio(
        "📊 Select Data Source",
        ("Monday.com API", "Local Demo Data (CSV fallback)"),
        index=0,
        help="Connect to active boards on Monday.com or load cached local CSV data."
    )
    
    st.divider()
    
    # LLM Provider Selection (Groq is default since OpenAI is out of quota)
    llm_provider = st.selectbox(
        "🧠 Select AI Provider",
        ("Groq (Free & Fast)", "OpenAI"),
        help="Groq uses Llama-3.3-70b (Free & fast). OpenAI uses GPT-4o."
    )
    
    # Clean up the string for the backend agent
    selected_provider = "OpenAI" if "OpenAI" in llm_provider else "Groq"
    
    st.divider()
    
    # Auto-Sync & Loading Logic
    if not st.session_state.data_loaded:
        if data_source == "Monday.com API":
            if not monday_api_key or not work_orders_board_id or not deals_board_id:
                st.error("Please configure API Keys and Board IDs in the .env file to sync data.")
                st.info("💡 Tip: Switch to 'Local Demo Data (CSV fallback)' below to test offline.")
            else:
                with st.spinner("Syncing data from Monday.com API..."):
                    try:
                        raw_deals = fetch_board_data(deals_board_id)
                        raw_work = fetch_board_data(work_orders_board_id)
                        
                        deals_df, deals_meta = process_deals_board(raw_deals)
                        work_df, work_meta = process_work_orders_board(raw_work)
                        
                        st.session_state.deals_df = deals_df
                        st.session_state.work_orders_df = work_df
                        st.session_state.deals_meta = deals_meta
                        st.session_state.work_meta = work_meta
                        st.session_state.data_loaded = True
                        st.session_state.active_source = "Monday.com API"
                        st.success("Synced successfully from Monday.com!")
                    except Exception as e:
                        st.error(f"Monday API Sync Failed: {e}")
                        st.warning("⚠️ Automatically falling back to local CSV files...")
                        try:
                            raw_deals = fetch_local_board_data("deals")
                            raw_work = fetch_local_board_data("work_orders")
                            
                            deals_df, deals_meta = process_deals_board(raw_deals)
                            work_df, work_meta = process_work_orders_board(raw_work)
                            
                            st.session_state.deals_df = deals_df
                            st.session_state.work_orders_df = work_df
                            st.session_state.deals_meta = deals_meta
                            st.session_state.work_meta = work_meta
                            st.session_state.data_loaded = True
                            st.session_state.active_source = "Local Demo Data (Auto-Fallback)"
                            st.success("Loaded local CSV data successfully!")
                        except Exception as csv_err:
                            st.error(f"Local fallback also failed: {csv_err}")
        else: # Local Demo Data
            with st.spinner("Loading local CSV files..."):
                try:
                    raw_deals = fetch_local_board_data("deals")
                    raw_work = fetch_local_board_data("work_orders")
                    
                    deals_df, deals_meta = process_deals_board(raw_deals)
                    work_df, work_meta = process_work_orders_board(raw_work)
                    
                    st.session_state.deals_df = deals_df
                    st.session_state.work_orders_df = work_df
                    st.session_state.deals_meta = deals_meta
                    st.session_state.work_meta = work_meta
                    st.session_state.data_loaded = True
                    st.session_state.active_source = "Local Demo Data"
                    st.success("Loaded local CSV files successfully!")
                except Exception as e:
                    st.error(f"Failed to load local data: {e}")
                    
    # Display Active Source Badge
    if st.session_state.data_loaded:
        st.info(f"🟢 **Active Source**: {st.session_state.active_source}")
        
    st.divider()
    if st.button("Clear Chat History", use_container_width=True):
        st.session_state.messages = []
        st.success("Chat history cleared.")
        
    if st.button("Force Re-Sync Data", use_container_width=True):
         st.session_state.data_loaded = False
         st.rerun()

# Executive Summary Feature
with st.expander("💼 Leadership Update (Weekly Executive Summary)", expanded=False):
    if st.session_state.data_loaded:
        if st.button("Generate Executive Summary", type="primary"):
            with st.spinner("Compiling summary..."):
                summary = generate_leadership_update(
                    st.session_state.deals_df, 
                    st.session_state.work_orders_df
                )
                
                col1, col2 = st.columns(2)
                with col1:
                    st.metric(
                        "Total Pipeline Value", 
                        format_large_number(summary['pipeline_snapshot']['total_pipeline_value']),
                        help=f"${summary['pipeline_snapshot']['total_pipeline_value']:,.2f}"
                    )
                    st.metric(
                        "Active Pipeline Deals", 
                        f"{summary['pipeline_snapshot']['total_deals']:,}"
                    )
                    st.metric(
                        "Closed Deals Revenue", 
                        format_large_number(summary['revenue_snapshot']['closed_deals_revenue']),
                        help=f"${summary['revenue_snapshot']['closed_deals_revenue']:,.2f}"
                    )
                with col2:
                    st.metric(
                        "Total Projects", 
                        f"{summary['operational_snapshot']['total_projects']:,}"
                    )
                    st.metric(
                        "Ongoing Work Value", 
                        format_large_number(summary['revenue_snapshot']['ongoing_work_value']),
                        help=f"${summary['revenue_snapshot']['ongoing_work_value']:,.2f}"
                    )
                    st.metric(
                        "Delayed Projects", 
                        f"{summary['operational_snapshot'].get('delayed_projects_count', 0):,}"
                    )
                
                st.divider()
                st.subheader("📈 Performance Visualizations")
                
                tab1, tab2 = st.tabs(["Pipeline & Revenue Analytics", "Operations & Project Delivery"])
                
                deals_df = st.session_state.deals_df
                work_df = st.session_state.work_orders_df
                
                with tab1:
                    if deals_df is not None and not deals_df.empty:
                        # 1. Pipeline by Sector
                        if 'Sector' in deals_df.columns and 'Value' in deals_df.columns:
                            st.write("**Sales Pipeline Value by Sector**")
                            pipeline_sector = deals_df.groupby('Sector')['Value'].sum().reset_index()
                            pipeline_sector = pipeline_sector.sort_values(by='Value', ascending=False)
                            st.bar_chart(
                                pipeline_sector, 
                                x='Sector', 
                                y='Value', 
                                color='#5a6eff',
                                use_container_width=True
                            )
                        
                        # 2. Pipeline by Stage
                        if 'Stage' in deals_df.columns and 'Value' in deals_df.columns:
                            st.write("**Pipeline Value by Sales Stage**")
                            pipeline_stage = deals_df.groupby('Stage')['Value'].sum().reset_index()
                            pipeline_stage = pipeline_stage.sort_values(by='Value', ascending=False)
                            st.bar_chart(
                                pipeline_stage, 
                                x='Stage', 
                                y='Value', 
                                color='#00f2fe',
                                use_container_width=True
                            )
                    else:
                        st.info("No sales deals data available to display charts.")
                        
                with tab2:
                    if work_df is not None and not work_df.empty:
                        # 1. Project Status distribution
                        if 'Status' in work_df.columns:
                            st.write("**Active Projects Status Distribution (Count)**")
                            status_count = work_df.groupby('Status').size().reset_index(name='Project Count')
                            st.bar_chart(
                                status_count, 
                                x='Status', 
                                y='Project Count', 
                                color='#27c767',
                                use_container_width=True
                            )
                        
                        # 2. Project Value by Sector
                        if 'Sector' in work_df.columns and 'Value' in work_df.columns:
                            st.write("**Project Execution Value by Sector**")
                            work_sector = work_df.groupby('Sector')['Value'].sum().reset_index()
                            work_sector = work_sector.sort_values(by='Value', ascending=False)
                            st.bar_chart(
                                work_sector, 
                                x='Sector', 
                                y='Value', 
                                color='#ff7a00',
                                use_container_width=True
                            )
                    else:
                        st.info("No work orders data available to display charts.")
    else:
        st.info("Sync data from the sidebar to view the Executive Summary.")

# Chat Interface
st.divider()
st.subheader("💬 Chat with the BI Agent")

# Display chat messages from history
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Suggested Questions (Quick Actions, displayed at bottom)
if st.session_state.data_loaded:
    st.markdown("**Suggested Questions:**")
    
    # Determine suggestions based on history
    default_suggestions = [
        "Give me my weekly leadership update.",
        "Are there any operational delays in current projects?",
        "What revenue did we close this month?"
    ]
    
    dynamic_suggestions = []
    if len(st.session_state.messages) > 0:
        # Find the last user message to base follow-ups on
        last_user_msg = next((msg["content"] for msg in reversed(st.session_state.messages) if msg["role"] == "user"), None)
        
        if last_user_msg:
            last_user_msg_lower = last_user_msg.lower()
            if "sector" in last_user_msg_lower:
                dynamic_suggestions = ["Which sector has the highest pipeline value?", "What are the active projects in the Energy sector?"]
            elif "revenue" in last_user_msg_lower or "close" in last_user_msg_lower:
                dynamic_suggestions = ["What is our average deal size?", "How much revenue is still stuck in negotiation?"]
            elif "delay" in last_user_msg_lower or "project" in last_user_msg_lower:
                dynamic_suggestions = ["What is the total value of all delayed projects?", "Which sector has the most delayed projects?"]
                
    # Use dynamic suggestions if available, otherwise fallback to defaults
    suggestions_to_show = dynamic_suggestions if dynamic_suggestions else default_suggestions
    
    # Create columns dynamically based on number of suggestions (max 3)
    cols = st.columns(min(len(suggestions_to_show), 3))
    for i, suggestion_text in enumerate(suggestions_to_show[:3]):
        with cols[i]:
            if st.button(suggestion_text, key=f"sugg_{i}", use_container_width=True):
                st.session_state.quick_query = suggestion_text

# Determine if the prompt came from the chat input or a quick action button
prompt = st.chat_input("E.g., How's our pipeline looking for the energy sector?")
if "quick_query" in st.session_state:
    prompt = st.session_state.quick_query
    del st.session_state.quick_query

if prompt:
    if not st.session_state.data_loaded:
        st.error("Please sync with Monday.com in the sidebar first before querying.")
    elif selected_provider == "OpenAI" and not openai_api_key and not groq_api_key:
        st.error("Please configure the OpenAI API Key in the .env file.")
    elif selected_provider == "Groq" and not groq_api_key:
        st.error("Please configure the Groq API Key in the .env file. Get one for free at console.groq.com.")
    else:
        # Display user message
        st.chat_message("user").markdown(prompt)
        # Add user message to chat history
        st.session_state.messages.append({"role": "user", "content": prompt})

        # Generate response
        with st.chat_message("assistant"):
            with st.spinner("Analyzing boards..."):
                response, context_used = process_query_with_agent(
                    prompt, 
                    st.session_state.deals_df, 
                    st.session_state.work_orders_df,
                    st.session_state.deals_meta,
                    st.session_state.work_meta,
                    llm_provider=selected_provider,
                    chat_history=st.session_state.messages[:-1] # Pass all but the immediate message we just appended
                )
                
                st.markdown(response)
                if context_used:
                    with st.expander("Tools Used"):
                        st.write(", ".join(context_used))
                        
        # Add assistant response to chat history
        st.session_state.messages.append({"role": "assistant", "content": response})
        st.rerun()

