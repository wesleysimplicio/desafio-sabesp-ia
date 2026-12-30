from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import text

from app.domain.models import ConferenceResult, ConferenceStatus, HitlDecision
from app.infrastructure.database import session_scope


def create_run(run_id: str, payload: dict[str, Any]) -> None:
    with session_scope() as session:
        session.execute(
            text(
                """
                INSERT INTO conference_runs (id, status, input_payload)
                VALUES (:id, :status, CAST(:payload AS jsonb))
                """
            ),
            {"id": run_id, "status": ConferenceStatus.RUNNING.value, "payload": json.dumps(payload)},
        )


def finalize_run(result: ConferenceResult, graph_trace: list[dict[str, Any]]) -> None:
    status = ConferenceStatus.AWAITING_HITL if result.conforme else ConferenceStatus.REJECTED
    if result.blocked_reason:
        status = ConferenceStatus.FAILED
    with session_scope() as session:
        session.execute(
            text(
                """
                UPDATE conference_runs SET
                  status = :status,
                  output_payload = CAST(:output AS jsonb),
                  divergences = CAST(:div AS jsonb),
                  confidence = :conf,
                  routed_model = :model,
                  execution_cost_brl = :cost,
                  graph_trace = CAST(:trace AS jsonb),
                  completed_at = NOW()
                WHERE id = :id
                """
            ),
            {
                "id": result.run_id,
                "status": status.value,
                "output": result.model_dump_json(),
                "div": json.dumps([d.model_dump() for d in result.divergences]),
                "conf": result.confidence,
                "model": result.routed_model,
                "cost": result.execution_cost_brl,
                "trace": json.dumps(graph_trace),
            },
        )
        if result.conforme and not result.blocked_reason:
            hitl_id = str(uuid.uuid4())
            session.execute(
                text(
                    """
                    INSERT INTO hitl_items (id, run_id, status)
                    VALUES (:id, :run_id, 'pending')
                    """
                ),
                {"id": hitl_id, "run_id": result.run_id},
            )


def enqueue_audit(event_type: str, actor: str | None, payload: dict[str, Any]) -> None:
    with session_scope() as session:
        session.execute(
            text(
                """
                INSERT INTO audit_log (event_type, actor, payload)
                VALUES (:type, :actor, CAST(:payload AS jsonb))
                """
            ),
            {"type": event_type, "actor": actor, "payload": json.dumps(payload)},
        )


def list_hitl_pending() -> list[dict[str, Any]]:
    with session_scope() as session:
        rows = session.execute(
            text(
                """
                SELECT h.id, h.run_id, h.status, h.created_at,
                       r.input_payload, r.output_payload, r.divergences,
                       r.execution_cost_brl, r.routed_model, r.confidence
                FROM hitl_items h
                JOIN conference_runs r ON r.id = h.run_id
                WHERE h.status = 'pending'
                ORDER BY h.created_at ASC
                """
            )
        ).mappings().all()
    return [dict(r) for r in rows]


def decide_hitl(item_id: str, decision: HitlDecision, role: str) -> dict[str, Any]:
    if role not in ("aprovador", "admin"):
        raise PermissionError("RBAC: usuário sem permissão para aprovar HITL.")
    with session_scope() as session:
        row = session.execute(
            text("SELECT run_id, status FROM hitl_items WHERE id = :id"),
            {"id": item_id},
        ).fetchone()
        if not row:
            raise ValueError("Item HITL não encontrado")
        if row[1] != "pending":
            raise ValueError("Item já decidido")
        run_id = row[0]
        erp_written = decision.decision == "approved"
        session.execute(
            text(
                """
                UPDATE hitl_items SET status = :status, decision = :decision,
                  decided_by = :by, decision_notes = :notes, erp_written = :erp,
                  decided_at = NOW()
                WHERE id = :id
                """
            ),
            {
                "id": item_id,
                "status": "decided",
                "decision": decision.decision,
                "by": decision.decided_by,
                "notes": decision.notes,
                "erp": erp_written,
            },
        )
        new_status = ConferenceStatus.APPROVED if erp_written else ConferenceStatus.REJECTED
        session.execute(
            text("UPDATE conference_runs SET status = :st WHERE id = :id"),
            {"st": new_status.value, "id": run_id},
        )
        if erp_written:
            session.execute(
                text(
                    """
                    INSERT INTO monthly_cost_rollup (month_key, executions, approved_deliveries, total_cost_brl)
                    VALUES (to_char(NOW(), 'YYYY-MM'), 1, 1,
                      (SELECT execution_cost_brl FROM conference_runs WHERE id = :id))
                    ON CONFLICT (month_key) DO UPDATE SET
                      executions = monthly_cost_rollup.executions + 1,
                      approved_deliveries = monthly_cost_rollup.approved_deliveries + 1,
                      total_cost_brl = monthly_cost_rollup.total_cost_brl + EXCLUDED.total_cost_brl
                    """
                ),
                {"id": run_id},
            )
        else:
            session.execute(
                text(
                    """
                    INSERT INTO monthly_cost_rollup (month_key, executions, approved_deliveries, total_cost_brl)
                    VALUES (to_char(NOW(), 'YYYY-MM'), 1, 0,
                      (SELECT execution_cost_brl FROM conference_runs WHERE id = :id))
                    ON CONFLICT (month_key) DO UPDATE SET
                      executions = monthly_cost_rollup.executions + 1,
                      total_cost_brl = monthly_cost_rollup.total_cost_brl + EXCLUDED.total_cost_brl
                    """
                ),
                {"id": run_id},
            )
    enqueue_audit(
        "hitl_decision",
        decision.decided_by,
        {"item_id": item_id, "decision": decision.decision, "erp_written": erp_written},
    )
    return {"run_id": str(run_id), "erp_written": erp_written}


def dashboard_metrics() -> dict[str, Any]:
    with session_scope() as session:
        rollup = session.execute(
            text(
                """
                SELECT executions, approved_deliveries, total_cost_brl
                FROM monthly_cost_rollup
                WHERE month_key = to_char(NOW(), 'YYYY-MM')
                """
            )
        ).fetchone()
        traces = session.execute(
            text(
                """
                SELECT trace_id, span_name, model, latency_ms, cost_brl, created_at
                FROM telemetry_events ORDER BY id DESC LIMIT 10
                """
            )
        ).mappings().all()
        approval_stats = session.execute(
            text(
                """
                SELECT
                  COUNT(*) FILTER (WHERE decision = 'approved') AS approved,
                  COUNT(*) FILTER (WHERE decision = 'rejected') AS rejected,
                  COUNT(*) FILTER (WHERE status = 'pending') AS pending
                FROM hitl_items
                """
            )
        ).fetchone()
    executions = rollup[0] if rollup else 0
    approved = rollup[1] if rollup else 0
    total_cost = float(rollup[2] if rollup and rollup[2] else 0)
    cost_per_approved = (total_cost / approved) if approved else 0.0
    return {
        "executions_month": executions,
        "approved_month": approved,
        "total_cost_month_brl": round(total_cost, 2),
        "cost_per_approved_brl": round(cost_per_approved, 4),
        "cap_per_note_brl": 1.50,
        "cap_monthly_brl": 3000.0,
        "hitl": {
            "approved": approval_stats[0] if approval_stats else 0,
            "rejected": approval_stats[1] if approval_stats else 0,
            "pending": approval_stats[2] if approval_stats else 0,
        },
        "recent_traces": [dict(t) for t in traces],
        "generated_at": datetime.now(UTC).isoformat(),
    }