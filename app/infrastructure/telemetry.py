from __future__ import annotations

import json
import uuid
from typing import Any

from sqlalchemy import text

from app.config import get_settings
from app.infrastructure.database import session_scope

_langfuse_client = None


def get_langfuse():
    global _langfuse_client
    settings = get_settings()
    if not settings.langfuse_public_key or not settings.langfuse_secret_key:
        return None
    if _langfuse_client is None:
        from langfuse import Langfuse

        _langfuse_client = Langfuse(
            public_key=settings.langfuse_public_key,
            secret_key=settings.langfuse_secret_key,
            host=settings.langfuse_host,
        )
    return _langfuse_client


class TraceContext:
    def __init__(self, name: str, metadata: dict[str, Any] | None = None) -> None:
        self.trace_id = str(uuid.uuid4())
        self.name = name
        self.metadata = metadata or {}
        self._lf = get_langfuse()
        self._trace = None
        if self._lf:
            self._trace = self._lf.trace(id=self.trace_id, name=name, metadata=self.metadata)

    def span(self, name: str, **kwargs: Any) -> SpanContext:
        return SpanContext(self, name, kwargs)


class SpanContext:
    def __init__(self, trace: TraceContext, name: str, data: dict[str, Any]) -> None:
        self.trace = trace
        self.name = name
        self.data = data
        self._lf_span = None
        if trace._trace:
            self._lf_span = trace._trace.span(name=name, metadata=data)

    def end(self, output: Any = None, cost_brl: float | None = None, **extra: Any) -> None:
        payload = {
            "trace_id": self.trace.trace_id,
            "span_name": self.name,
            "model": extra.get("model", self.data.get("model")),
            "tokens_in": extra.get("tokens_in", self.data.get("tokens_in")),
            "tokens_out": extra.get("tokens_out", self.data.get("tokens_out")),
            "latency_ms": extra.get("latency_ms", self.data.get("latency_ms")),
            "cost_brl": cost_brl,
            "metadata": json.dumps({**self.data, "output": output}),
        }
        with session_scope() as session:
            session.execute(
                text(
                    """
                    INSERT INTO telemetry_events
                    (trace_id, span_name, model, tokens_in, tokens_out, latency_ms, cost_brl, metadata)
                    VALUES (:trace_id, :span_name, :model, :tokens_in, :tokens_out, :latency_ms, :cost_brl, CAST(:metadata AS jsonb))
                    """
                ),
                payload,
            )
        if self._lf_span:
            self._lf_span.end(output=output)