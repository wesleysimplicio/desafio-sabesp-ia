#!/usr/bin/env python3
"""Gate de avaliação — golden dataset 50 NFSe (CI/CD)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.agents.graph import run_pipeline
from app.config import get_settings
from app.domain.models import NFSeInput
from app.infrastructure.database import wait_for_db
from app.infrastructure.rag import seed_embeddings_if_needed


def load_dataset() -> list[dict]:
    data = json.loads((ROOT / "evals" / "golden_dataset_50_nfse.json").read_text(encoding="utf-8"))
    return data["cases"]


def outcome_matches(case: dict, result) -> bool:
    expected = case["expected_outcome"]
    if expected == "blocked":
        return result.blocked_reason is not None
    if expected in ("approved", "approved_warning"):
        return result.conforme and not result.blocked_reason
    if expected == "rejected":
        return (not result.conforme) and not result.blocked_reason
    return False


def main() -> int:
    settings = get_settings()
    wait_for_db()
    seed_embeddings_if_needed()

    cases = load_dataset()
    assert len(cases) >= 50, "Golden dataset deve conter 50+ casos"

    correct = 0
    critical_fp = 0
    total_cost = 0.0
    conforme_count = 0

    for case in cases:
        nfse = NFSeInput.model_validate(case["input"])
        result = run_pipeline(nfse)
        total_cost += result.execution_cost_brl
        if result.conforme:
            conforme_count += 1
        ok = outcome_matches(case, result)
        if ok:
            correct += 1
        if case["expected_outcome"] in ("rejected", "blocked") and result.conforme:
            critical_fp += 1

    accuracy = correct / len(cases)
    avg_exec_cost = total_cost / len(cases)
    cost_per_approved = total_cost / conforme_count if conforme_count else avg_exec_cost

    print(f"Casos: {len(cases)}")
    print(f"Acurácia: {accuracy:.2%} (limiar {settings.eval_accuracy_threshold:.0%})")
    print(f"Falsos positivos críticos: {critical_fp}")
    print(f"Custo médio execução: R$ {avg_exec_cost:.4f}")
    print(f"Custo médio p/ nota conforme: R$ {cost_per_approved:.4f} (teto R$ {settings.per_note_cost_cap_brl})")

    failed = False
    if accuracy < settings.eval_accuracy_threshold:
        print("FALHA: acurácia abaixo do limiar")
        failed = True
    if critical_fp > 0:
        print("FALHA: falso positivo crítico detectado")
        failed = True
    if cost_per_approved > settings.per_note_cost_cap_brl:
        print("FALHA: custo por entrega acima do teto")
        failed = True

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())