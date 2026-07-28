from pydantic import BaseModel
from typing import Optional, List, Any
from uuid import UUID
from datetime import datetime

# Message schemas
class MessageBase(BaseModel):
    role: str
    content: str
    chart_data: Optional[Any] = None
    chart_config: Optional[Any] = None

class MessageCreate(BaseModel):
    content: str
    dataset_id: Optional[UUID] = None

class MessageResponse(MessageBase):
    id: UUID
    conversation_id: UUID
    created_at: datetime

    class Config:
        from_attributes = True

# Conversation schemas
class ConversationBase(BaseModel):
    title: str

class ConversationCreate(ConversationBase):
    pass

class ConversationResponse(ConversationBase):
    id: UUID
    user_id: UUID
    created_at: datetime
    messages: List[MessageResponse] = []

    class Config:
        from_attributes = True
