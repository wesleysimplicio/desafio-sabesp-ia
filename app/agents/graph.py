from __future__ import annotations

import uuid
from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from app.agents.crew_conference import run_crew_summary
from app.domain.conference_rules import compare_nfse_to_po, detect_prompt_injection
from app.domain.models import (
    ConferenceResult,
    ConferenceStatus,
    DivergenceSeverity,
    NFSeInput,
)
from app.infrastructure.ai_gateway import AIGateway
from app.infrastructure.pii import mask_pii
from app.infrastructure.rag import find_po_metadata, search_rag
from app.infrastructure.repositories import create_run, finalize_run
from app.infrastructure.telemetry import TraceContext


class GraphState(TypedDict, total=False):
    run_id: str
    nfse: dict[str, Any]
    trace: list[dict[str, Any]]
    masked_text: str
    rag_hits: list[dict[str, Any]]
    divergences: list[dict[str, Any]]
    crew_summary: str
    routed_model: str
    execution_cost_brl: float
    confidence: float
    conforme: bool
    blocked_reason: str | None
    result: dict[str, Any]


gateway = AIGateway()


def _node_ingest_pii(state: GraphState) -> GraphState:
    nfse = NFSeInput.model_validate(state["nfse"])
    trace = state.get("trace", [])
    span_ctx = state.get("_trace_ctx")
    if span_ctx:
        sp = span_ctx.span("ingestao_mascaramento_pii")
    raw = nfse.raw_text or nfse.model_dump_json()
    masked = mask_pii(raw)
    trace.append({"node": "ingest_pii", "status": "ok", "pii_masked": True})
    out: GraphState = {**state, "masked_text": masked, "trace": trace}
    if span_ctx:
        sp.end(output={"masked_preview": masked[:200]})
    return out


def _node_rag(state: GraphState) -> GraphState:
    nfse = NFSeInput.model_validate(state["nfse"])
    trace = state.get("trace", [])
    span_ctx = state.get("_trace_ctx")
    if span_ctx:
        sp = span_ctx.span("rag_pgvector")
    query = f"{nfse.pedido_compra} {nfse.descricao_servico} {nfse.codigo_servico}"
    hits = search_rag(query)
    trace.append({"node": "rag_search", "hits": len(hits)})
    out: GraphState = {**state, "rag_hits": hits, "trace": trace}
    if span_ctx:
        sp.end(output={"hits": len(hits)})
    return out


def _node_conference(state: GraphState) -> GraphState:
    nfse = NFSeInput.model_validate(state["nfse"])
    trace = state.get("trace", [])
    span_ctx = state.get("_trace_ctx")
    if span_ctx:
        sp = span_ctx.span("conferencia_deterministica")
    if detect_prompt_injection(nfse.raw_text):
        blocked = "Prompt injection detectado — bloqueio de segurança."
        trace.append({"node": "security_block", "reason": blocked})
        out: GraphState = {
            **state,
            "divergences": [],
            "conforme": False,
            "blocked_reason": blocked,
            "confidence": 0.0,
            "trace": trace,
        }
        if span_ctx:
            sp.end(output={"blocked": True})
        return out
    po_meta = find_po_metadata(nfse.pedido_compra, state.get("rag_hits", []))
    policy = ""
    for h in state.get("rag_hits", []):
        if h.get("doc_type") == "policy":
            policy = h.get("content", "")
    divs = compare_nfse_to_po(nfse, po_meta, policy)
    critical = [d for d in divs if d.severity == DivergenceSeverity.CRITICAL]
    conforme = len(critical) == 0
    confidence = 0.95 if conforme and not divs else 0.7 if conforme else 0.4
    trace.append({"node": "rules", "divergences": len(divs), "conforme": conforme})
    out = {
        **state,
        "divergences": [d.model_dump() for d in divs],
        "conforme": conforme,
        "confidence": confidence,
        "blocked_reason": None,
        "trace": trace,
    }
    if span_ctx:
        sp.end(output={"conforme": conforme, "divergences": len(divs)})
    return out


def _node_crew(state: GraphState) -> GraphState:
    nfse = NFSeInput.model_validate(state["nfse"])
    trace = state.get("trace", [])
    span_ctx = state.get("_trace_ctx")
    if span_ctx:
        sp = span_ctx.span("crewai_agentes")
    po_meta = find_po_metadata(nfse.pedido_compra, state.get("rag_hits", []))
    div_text = ", ".join(
        f"{d['field']}:{d['severity']}" for d in state.get("divergences", [])
    )
    summary = run_crew_summary(
        nfse.model_dump_json(),
        str(po_meta or {}),
        div_text,
    )
    trace.append({"node": "crewai", "summary_len": len(summary)})
    out: GraphState = {**state, "crew_summary": summary, "trace": trace}
    if span_ctx:
        sp.end(output={"summary": summary[:300]})
    return out


def _node_cost(state: GraphState) -> GraphState:
    trace = state.get("trace", [])
    span_ctx = state.get("_trace_ctx")
    complexity = 0.2
    if state.get("divergences"):
        complexity = 0.55
    if state.get("blocked_reason"):
        complexity = 0.1
    if span_ctx:
        sp = span_ctx.span("ai_gateway_custo", complexity=complexity)
    resp = gateway.complete("conferencia nfse", complexity_score=complexity)
    total_cost = resp.cost_brl + 0.05  # overhead RAG/Crew infra
    trace.append(
        {
            "node": "cost",
            "model": resp.model,
            "cost_brl": round(total_cost, 4),
            "latency_ms": resp.latency_ms,
        }
    )
    out: GraphState = {
        **state,
        "routed_model": resp.model,
        "execution_cost_brl": round(total_cost, 4),
        "trace": trace,
    }
    if span_ctx:
        sp.end(
            output={"model": resp.model, "cost": total_cost},
            cost_brl=total_cost,
            model=resp.model,
            tokens_in=resp.tokens_in,
            tokens_out=resp.tokens_out,
            latency_ms=resp.latency_ms,
        )
    return out


def _node_finalize(state: GraphState) -> GraphState:
    from app.domain.models import Divergence

    run_id = state["run_id"]
    div_models = [Divergence.model_validate(d) for d in state.get("divergences", [])]
    result = ConferenceResult(
        run_id=run_id,
        status=ConferenceStatus.AWAITING_HITL if state.get("conforme") else ConferenceStatus.REJECTED,
        conforme=bool(state.get("conforme")),
        divergences=div_models,
        confidence=float(state.get("confidence", 0)),
        routed_model=state.get("routed_model", ""),
        execution_cost_brl=float(state.get("execution_cost_brl", 0)),
        rag_hits=state.get("rag_hits", []),
        crew_summary=state.get("crew_summary", ""),
        blocked_reason=state.get("blocked_reason"),
    )
    if result.blocked_reason:
        result.status = ConferenceStatus.FAILED
    finalize_run(result, state.get("trace", []))
    return {**state, "result": result.model_dump()}


def build_graph():
    g = StateGraph(GraphState)
    g.add_node("ingest_pii", _node_ingest_pii)
    g.add_node("rag", _node_rag)
    g.add_node("conference", _node_conference)
    g.add_node("crew", _node_crew)
    g.add_node("cost", _node_cost)
    g.add_node("finalize", _node_finalize)
    g.set_entry_point("ingest_pii")
    g.add_edge("ingest_pii", "rag")
    g.add_edge("rag", "conference")
    g.add_edge("conference", "crew")
    g.add_edge("crew", "cost")
    g.add_edge("cost", "finalize")
    g.add_edge("finalize", END)
    return g.compile()


_compiled_graph = None


def run_pipeline(nfse: NFSeInput) -> ConferenceResult:
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_graph()
    run_id = str(uuid.uuid4())
    create_run(run_id, nfse.model_dump())
    tracer = TraceContext("nfse_pipeline", {"run_id": run_id, "pedido": nfse.pedido_compra})
    initial: GraphState = {
        "run_id": run_id,
        "nfse": nfse.model_dump(),
        "trace": [],
        "_trace_ctx": tracer,  # type: ignore[typeddict-unknown-key]
    }
    final = _compiled_graph.invoke(initial)
    return ConferenceResult.model_validate(final["result"])