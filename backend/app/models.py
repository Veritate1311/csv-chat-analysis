from pydantic import BaseModel
from typing import Optional, List, Dict, Any


class ChatRequest(BaseModel):
    question: str
    file: Optional[str] = None  # optional active file scope


class ChatResponse(BaseModel):
    answer: str
    answer_type: str  # text | chart | clarification | off_topic | error
    chart: Optional[Dict[str, Any]] = None


# Upload/dataset responses use plain dicts (dynamic chart shapes), so no rigid
# Pydantic model is needed there — FastAPI serializes dicts directly.
