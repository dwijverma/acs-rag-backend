from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    user_input: str = Field(..., min_length=1)
    user_id: str | None = None
    user_email: str | None = None


class AnswerBlock(BaseModel):
    type: str
    content: str | None = None
    asset_id: str | None = None
    caption: str | None = None
    url: str | None = None


class QueryResponse(BaseModel):
    answer: str
    answer_blocks: list[AnswerBlock] = Field(default_factory=list)
    sources_used: list[str] = Field(default_factory=list)
    trace_id: str | None = None


class DocumentResponse(BaseModel):
    id: str
    filename: str
    status: str
    chunk_count: int
    asset_count: int
    uploaded_at: str
    health: dict


class AnalyticsSummary(BaseModel):
    total_queries: int
    avg_latency_ms: float | None = None
    low_confidence_queries: int = 0
    top_documents: list[dict] = Field(default_factory=list)
