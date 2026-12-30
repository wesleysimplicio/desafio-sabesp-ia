from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ConferenceStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    AWAITING_HITL = "awaiting_hitl"
    APPROVED = "approved"
    REJECTED = "rejected"
    FAILED = "failed"


class DivergenceSeverity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class NFSeInput(BaseModel):
    numero_nfse: str
    pedido_compra: str
    cnpj_prestador: str
    valor_servico: float
    iss_aliquota: float
    codigo_servico: str
    descricao_servico: str
    raw_text: str = ""
    case_id: str | None = None


class Divergence(BaseModel):
    field: str
    expected: str
    found: str
    severity: DivergenceSeverity
    message: str


class ConferenceResult(BaseModel):
    run_id: str
    status: ConferenceStatus
    conforme: bool
    divergences: list[Divergence] = Field(default_factory=list)
    confidence: float
    routed_model: str
    execution_cost_brl: float
    rag_hits: list[dict[str, Any]] = Field(default_factory=list)
    crew_summary: str = ""
    pii_masked: bool = True
    blocked_reason: str | None = None


class HitlDecision(BaseModel):
    decision: str
    decided_by: str
    notes: str = ""