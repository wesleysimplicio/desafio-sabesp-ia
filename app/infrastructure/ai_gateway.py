from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import ClassVar

from app.config import get_settings


@dataclass
class GatewayResponse:
    model: str
    content: str
    tokens_in: int
    tokens_out: int
    latency_ms: int
    cost_brl: float


class AIGateway:
    """Gateway com roteamento econômico/avançado e modo simulado sem chaves."""

    ECONOMIC = "sabesp-gw/econ-v1"
    ADVANCED = "sabesp-gw/advanced-v1"

    COST_TABLE: ClassVar[dict[str, float]] = {
        ECONOMIC: 0.28,
        ADVANCED: 0.78,
    }

    def __init__(self) -> None:
        self.settings = get_settings()

    def route_model(self, complexity_score: float) -> str:
        if complexity_score >= 0.45:
            return self.ADVANCED
        return self.ECONOMIC

    def complete(self, prompt: str, complexity_score: float = 0.2) -> GatewayResponse:
        model = self.route_model(complexity_score)
        t0 = time.perf_counter()
        if self.settings.ai_gateway_mode == "simulated":
            # Latência simulada proporcional ao modelo
            time.sleep(0.02 if model == self.ECONOMIC else 0.05)
            content = (
                "Análise simulada: campos extraídos e cruzados com pedido. "
                "Ver divergências estruturadas no payload."
            )
            tokens_in = max(120, len(prompt) // 4)
            tokens_out = 180 if model == self.ECONOMIC else 320
        else:
            raise NotImplementedError(
                "Modo live requer AI Gateway configurado (sem segredos no repositório)."
            )
        latency_ms = int((time.perf_counter() - t0) * 1000) + random.randint(5, 25)
        cost = self.COST_TABLE[model]
        # pequena variação para métricas realistas
        cost += random.uniform(0, 0.04)
        return GatewayResponse(
            model=model,
            content=content,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            latency_ms=latency_ms,
            cost_brl=round(cost, 4),
        )