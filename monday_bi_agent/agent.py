import os
import json
from openai import OpenAI
import openai
from groq import Groq
import groq
from typing import Dict, Any, Tuple

from analytics_engine import (
    get_revenue_metrics,
    get_pipeline_health,
    get_sector_performance,
    get_operational_metrics,
    generate_leadership_update
)

# Clients initialized inline based on user choice

# Define tools for OpenAI Function Calling
tools = [
    {
        "type": "function",
        "function": {
            "name": "get_revenue_metrics",
            "description": "Calculate closed revenue and revenue in execution (completed or ongoing work orders). Use this when asked 'What revenue did we close?' or 'How much revenue is ongoing?'",
            "parameters": {"type": "object", "properties": {}}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_pipeline_health",
            "description": "Analyze pipeline distribution, stages, conversion risks, late stage counts, and average deal size. Use for 'How is our pipeline looking?' or 'Is the pipeline healthy?'",
            "parameters": {"type": "object", "properties": {}}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_sector_performance",
            "description": "Evaluate which sectors or industries generate the most revenue in pipeline or in active work orders.",
            "parameters": {"type": "object", "properties": {}}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_operational_metrics",
            "description": "Analyze project execution, delays, status distributions, and active projects in work orders.",
            "parameters": {"type": "object", "properties": {}}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "generate_leadership_update",
            "description": "Generate a holistic executive summary containing revenue, pipeline, operational, and sectoral metrics. Use when asked for an executive summary or leadership update.",
            "parameters": {"type": "object", "properties": {}}
        }
    }
]

def process_query_with_agent(
    user_query: str, 
    deals_df, 
    work_orders_df, 
    deals_metadata: dict, 
    work_orders_metadata: dict,
    llm_provider: str = "OpenAI",
    chat_history: list = None
) -> Tuple[str, list]:
    """
    Routs the query using OpenAI, calls the proper analytics function locally, 
    and returns a synthesized response.
    Returns: (text_response, sources/context_used)
    """
    if llm_provider == "OpenAI" and not os.getenv("OPENAI_API_KEY"):
        return "⚠️ OpenAI API Key is missing. Please add it to your environment variables.", []
    elif llm_provider == "Groq" and not os.getenv("GROQ_API_KEY"):
         return "⚠️ Groq API Key is missing. Please add it to your environment variables.", []
         
    # Init client
    if llm_provider == "OpenAI":
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        fast_model = "gpt-4o-mini"
        reasoning_model = "gpt-4o"
    else:
        client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        fast_model = "llama-3.3-70b-versatile"
        reasoning_model = "llama-3.3-70b-versatile"

    system_prompt = f"""You are a Senior Business Intelligence AI Agent assisting founders. 
Your role is to analyze Monday.com data and answer executive-level business questions.
Respond with insight, context, reasoning, and business interpretations, not just raw numbers.

Important Context regarding Data limitations:
- Deals Board Warnings: {'; '.join(deals_metadata.get('confidence_warnings', []))}
- Work Orders Board Warnings: {'; '.join(work_orders_metadata.get('confidence_warnings', []))}

When relevant, casually mention data caveats to the user so they know. e.g., "Note: X Deals were missing sector labels."
Prioritize using the tool that best fits the query to fetch the exact numbers, then synthesize.
"""

    messages = [
        {"role": "system", "content": system_prompt}
    ]
    
    # Inject chat history if available (limit to last 5 turns to save tokens)
    if chat_history:
        for msg in chat_history[-10:]: # 5 user + 5 assistant
            messages.append({"role": msg["role"], "content": msg["content"]})
            
    # Append the current query
    messages.append({"role": "user", "content": user_query})

    try:
        # Step 1: Send query and let model decide which tool to call
        response = client.chat.completions.create(
            model=fast_model, 
            messages=messages,
            tools=tools,
            tool_choice="auto",
            temperature=0.2
        )
        
        response_message = response.choices[0].message
        
        # Groq SDK and OpenAI SDK have slightly different structures sometimes, 
        # but function calling tool_calls is usually compatible natively.
        tool_calls = response_message.tool_calls
        
        # If the model didn't call a tool, just return its normal response
        if not tool_calls:
            return response_message.content, ["General Conversation"]
            
        messages.append(response_message)
        context_used = []
        
        # Step 2: Call the corresponding functions
        for tool_call in tool_calls:
            function_name = tool_call.function.name
            context_used.append(function_name)
            
            # Route to our local python functions
            function_result = ""
            if function_name == "get_revenue_metrics":
                function_result = json.dumps(get_revenue_metrics(deals_df, work_orders_df), default=str)
            elif function_name == "get_pipeline_health":
                function_result = json.dumps(get_pipeline_health(deals_df), default=str)
            elif function_name == "get_sector_performance":
                function_result = json.dumps(get_sector_performance(deals_df, work_orders_df), default=str)
            elif function_name == "get_operational_metrics":
                function_result = json.dumps(get_operational_metrics(work_orders_df), default=str)
            elif function_name == "generate_leadership_update":
                function_result = json.dumps(generate_leadership_update(deals_df, work_orders_df), default=str)
            else:
                function_result = '{"error": "Unknown function invoked."}'
                
            messages.append(
                {
                    "tool_call_id": tool_call.id,
                    "role": "tool",
                    "name": function_name,
                    "content": function_result,
                }
            )
            
        # Step 3: Send the results back for the final synthesis
        final_response = client.chat.completions.create(
            model=reasoning_model,
            messages=messages,
            temperature=0.4
        )
        
        return final_response.choices[0].message.content, context_used
        
    except (openai.RateLimitError, openai.AuthenticationError) as e:
        if llm_provider == "OpenAI" and os.getenv("GROQ_API_KEY"):
            # Try calling again using Groq provider
            response_text, context_used = process_query_with_agent(
                user_query=user_query,
                deals_df=deals_df,
                work_orders_df=work_orders_df,
                deals_metadata=deals_metadata,
                work_orders_metadata=work_orders_metadata,
                llm_provider="Groq",
                chat_history=chat_history
            )
            fallback_note = "*(Note: Automatically fell back to Groq AI provider due to OpenAI API key quota or authentication issues)*\n\n"
            return fallback_note + response_text, context_used
            
        if isinstance(e, openai.RateLimitError):
            return f"🚨 **OpenAI Quota Exceeded:** The provided API key does not have enough credits or has hit its rate limit. Please check your billing details at platform.openai.com. \n\n*Details: {str(e)}*", []
        else:
            return f"🚨 **OpenAI Authentication Error:** The provided API key is invalid or expired. Please check your key. \n\n*Details: {str(e)}*", []
    except groq.APIError as e:
        return f"🚨 **Groq API Error:** {str(e)}", []
    except Exception as e:
        return f"🚨 **Error processing query:** {str(e)}", []
