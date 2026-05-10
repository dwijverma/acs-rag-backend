from datetime import datetime

from pydantic import BaseModel, Field

from app.models.common import (
    AssetType,
    DocumentStatus,
    JobStatus,
    JsonDict,
    UserRole,
    utc_now,
)


class User(BaseModel):
    microsoft_id: str | None = None
    email: str
    name: str | None = None
    role: UserRole = UserRole.EMPLOYEE
    department: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    last_login_at: datetime | None = None


class DocumentRecord(BaseModel):
    filename: str
    content_type: str | None = None
    status: DocumentStatus = DocumentStatus.PROCESSING
    uploaded_by: str | None = None
    uploaded_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    chunk_count: int = 0
    asset_count: int = 0
    version: int = 1
    health: JsonDict = Field(default_factory=dict)
    metadata: JsonDict = Field(default_factory=dict)


class AssetRecord(BaseModel):
    document_id: str
    chunk_id: str | None = None
    asset_type: AssetType
    filename: str
    mime_type: str
    data_base64: str
    caption: str | None = None
    page_index: int = 0
    block_index: int | None = None
    width: int | None = None
    height: int | None = None
    size_bytes: int | None = None
    created_at: datetime = Field(default_factory=utc_now)
    metadata: JsonDict = Field(default_factory=dict)


class ChunkRecord(BaseModel):
    document_id: str
    document_name: str
    chunk_id: str
    chunk_index: int
    text: str
    section_path: list[str] = Field(default_factory=list)
    embedding: list[float]
    token_count: int = 0
    assets: list[JsonDict] = Field(default_factory=list)
    status: DocumentStatus = DocumentStatus.ACTIVE
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    metadata: JsonDict = Field(default_factory=dict)


class IngestionJobRecord(BaseModel):
    document_id: str | None = None
    filename: str
    status: JobStatus = JobStatus.QUEUED
    current_step: str = "queued"
    log_path: str | None = None
    error_message: str | None = None
    started_at: datetime = Field(default_factory=utc_now)
    completed_at: datetime | None = None
    created_by: str | None = None
    stats: JsonDict = Field(default_factory=dict)


class QueryTraceRecord(BaseModel):
    user_id: str | None = None
    user_email: str | None = None
    query: str
    dense_results: list[JsonDict] = Field(default_factory=list)
    sparse_results: list[JsonDict] = Field(default_factory=list)
    merged_results: list[JsonDict] = Field(default_factory=list)
    reranked_results: list[JsonDict] = Field(default_factory=list)
    final_context: str = ""
    final_answer: str = ""
    answer_blocks: list[JsonDict] = Field(default_factory=list)
    latency_ms: int | None = None
    model_names: JsonDict = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utc_now)


class FeedbackRecord(BaseModel):
    trace_id: str
    user_id: str | None = None
    rating: int
    comment: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
