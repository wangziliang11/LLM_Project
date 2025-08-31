from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

class StoryRequest(BaseModel):
    text: str = Field(..., description="原始故事文本")
    style: Optional[str] = Field(None, description="文生图风格")
    max_beats: int = Field(6, ge=1, le=20, description="拆分要点数量上限")

class StoryResponse(BaseModel):
    beats: List[str]
    images: List[str]  # data URL（SVG）
    article_html: str
    meta: Dict[str, Any] = {}