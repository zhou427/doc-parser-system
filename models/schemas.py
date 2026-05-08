from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class BoundingBox(BaseModel):
    x: float
    y: float
    w: float
    h: float


class TextBlock(BaseModel):
    id: str
    page: int
    text: str
    confidence: float = 0.0
    bbox: BoundingBox
    block_type: Literal["title", "paragraph", "table", "stamp", "key_value", "clause"] = "paragraph"
    char_start: int = 0
    char_end: int = 0


class PagePreview(BaseModel):
    page: int
    width: int
    height: int
    image_url: str | None = None
    blocks: list[TextBlock] = Field(default_factory=list)


class VisualElement(BaseModel):
    id: str
    page: int
    label: str
    confidence: float
    bbox: BoundingBox
    evidence: str


class RiskItem(BaseModel):
    id: str
    level: Literal["high", "medium", "low", "info"]
    title: str
    detail: str
    suggestion: str
    related_fields: list[str] = Field(default_factory=list)


class KnowledgeNode(BaseModel):
    id: str
    label: str
    category: str


class KnowledgeEdge(BaseModel):
    source: str
    target: str
    relation: str


class AnalysisResult(BaseModel):
    document_type: str = "未知文档"
    summary: str = ""
    key_information: list[dict[str, Any]] = Field(default_factory=list)
    entities: dict[str, Any] = Field(default_factory=dict)
    key_clauses: list[dict[str, Any]] = Field(default_factory=list)
    tables: list[dict[str, Any]] = Field(default_factory=list)
    risks: list[RiskItem] = Field(default_factory=list)
    knowledge_graph: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)


class JobRecord(BaseModel):
    id: str
    filename: str
    status: Literal["queued", "running", "completed", "failed"] = "queued"
    progress: int = 0
    stage: str = "等待解析"
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    error: str | None = None
    result: dict[str, Any] | None = None


class CorrectionPayload(BaseModel):
    raw_text: str | None = None
    key_information: list[dict[str, Any]] = Field(default_factory=list)
    entities: dict[str, Any] = Field(default_factory=dict)
    key_clauses: list[dict[str, Any]] = Field(default_factory=list)
    tables: list[dict[str, Any]] = Field(default_factory=list)
    risks: list[dict[str, Any]] = Field(default_factory=list)
