from pydantic import BaseModel, Field
from typing import Optional, List

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    customer_id: str = "cust_001"
    conversation_id: Optional[str] = None
    file_ids: List[str] = Field(default_factory=list)

class ChatResponse(BaseModel):
    conversation_id: str
    answer: str
    intent: str
    route: dict
    confidence: float
    verification: dict
    escalated: bool
    human_handoff: bool
    metrics: dict
