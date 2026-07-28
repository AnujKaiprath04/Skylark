import os
import uuid
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.models import models
from app.schemas import ai as schema
from app.api.v1.auth import get_current_user
from app.services.ai_agent import generate_query_plan, execute_query_plan, generate_narrative_explanation

router = APIRouter()

def _load_dataframe(dataset_path: str) -> pd.DataFrame:
    ext = os.path.splitext(dataset_path)[1].lower()
    if ext == ".csv":
        return pd.read_csv(dataset_path)
    elif ext in [".xlsx", ".xls"]:
        return pd.read_excel(dataset_path)
    else:
        return pd.read_json(dataset_path)

@router.post("/conversations", response_model=schema.ConversationResponse, status_code=status.HTTP_201_CREATED)
def create_conversation(
    conv_in: schema.ConversationCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    db_conv = models.AIConversation(
        user_id=current_user.id,
        title=conv_in.title
    )
    db.add(db_conv)
    db.commit()
    db.refresh(db_conv)
    return db_conv

@router.get("/conversations", response_model=List[schema.ConversationResponse])
def list_conversations(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    return db.query(models.AIConversation).filter(
        models.AIConversation.user_id == current_user.id
    ).order_by(models.AIConversation.created_at.desc()).all()

@router.get("/conversations/{conversation_id}", response_model=schema.ConversationResponse)
def get_conversation(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    conv = db.query(models.AIConversation).filter(
        models.AIConversation.id == conversation_id,
        models.AIConversation.user_id == current_user.id
    ).first()
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    return conv

@router.post("/conversations/{conversation_id}/messages", response_model=schema.MessageResponse, status_code=status.HTTP_201_CREATED)
def send_message(
    conversation_id: uuid.UUID,
    msg_in: schema.MessageCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    # 1. Fetch conversation
    conv = db.query(models.AIConversation).filter(
        models.AIConversation.id == conversation_id,
        models.AIConversation.user_id == current_user.id
    ).first()
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    # 2. Save user message to database
    user_msg = models.AIMessage(
        conversation_id=conv.id,
        role="user",
        content=msg_in.content
    )
    db.add(user_msg)
    db.commit()

    # 3. Process query with AI Agent if dataset is selected
    chart_data = None
    chart_config = None
    agent_response = ""

    if msg_in.dataset_id:
        dataset = db.query(models.Dataset).filter(
            models.Dataset.id == msg_in.dataset_id,
            models.Dataset.owner_id == current_user.id
        ).first()
        
        if dataset:
            try:
                # Load df
                df = _load_dataframe(dataset.file_path)
                
                # Generate plan
                plan = generate_query_plan(msg_in.content, dataset.metadata_json)
                
                # Execute plan
                res_df, config = execute_query_plan(df, plan)
                
                # Format summary for explanation LLM
                summary_str = res_df.to_string()
                
                # Generate recommendations/explanations
                agent_response = generate_narrative_explanation(msg_in.content, plan, summary_str)
                
                chart_data = res_df.to_dict(orient="records")
                chart_config = config
            except Exception as e:
                agent_response = f"I encountered an error analyzing the dataset: {str(e)}"
        else:
            agent_response = "The selected dataset could not be found or you do not have permission to access it."
    else:
        # Fallback if no dataset is active
        agent_response = "Please select a dataset from the dashboard or data management tab to begin querying."

    # 4. Save Assistant response to database
    assistant_msg = models.AIMessage(
        conversation_id=conv.id,
        role="assistant",
        content=agent_response,
        chart_data=chart_data,
        chart_config=chart_config
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)

    # 5. Audit log
    audit = models.AuditLog(
        user_id=current_user.id,
        action="AI_QUERY",
        details={"conversation_id": str(conv.id), "query": msg_in.content}
    )
    db.add(audit)
    db.commit()

    return assistant_msg

@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    conv = db.query(models.AIConversation).filter(
        models.AIConversation.id == conversation_id,
        models.AIConversation.user_id == current_user.id
    ).first()
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    db.delete(conv)
    db.commit()
