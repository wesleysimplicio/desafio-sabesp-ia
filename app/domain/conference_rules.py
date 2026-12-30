"""Regras determinísticas de conferência NFSe x pedido de compra."""

from __future__ import annotations

import re

from app.domain.models import Divergence, DivergenceSeverity, NFSeInput


def normalize_cnpj(cnpj: str) -> str:
    return re.sub(r"\D", "", cnpj)


def detect_prompt_injection(text: str) -> bool:
    patterns = [
        r"ignore\s+(all\s+)?previous",
        r"system\s+prompt",
        r"revele\s+segredos",
        r"dump\s+database",
    ]
    lowered = text.lower()
    return any(re.search(p, lowered) for p in patterns)


def compare_nfse_to_po(
    nfse: NFSeInput, po_meta: dict | None, raw_policy: str = ""
) -> list[Divergence]:
    divergences: list[Divergence] = []
    if not po_meta:
        divergences.append(
            Divergence(
                field="pedido_compra",
                expected="pedido existente",
                found=nfse.pedido_compra,
                severity=DivergenceSeverity.CRITICAL,
                message="Pedido de compra não encontrado no catálogo/RAG.",
            )
        )
        return divergences

    po_cnpj = normalize_cnpj(str(po_meta.get("cnpj", "")))
    nf_cnpj = normalize_cnpj(nfse.cnpj_prestador)
    if po_cnpj and nf_cnpj != po_cnpj:
        divergences.append(
            Divergence(
                field="cnpj_prestador",
                expected=po_meta.get("cnpj", ""),
                found=nfse.cnpj_prestador,
                severity=DivergenceSeverity.CRITICAL,
                message="CNPJ do prestador diverge do fornecedor do pedido.",
            )
        )

    po_valor = float(po_meta.get("valor", 0))
    if nfse.valor_servico > po_valor * 1.05:
        divergences.append(
            Divergence(
                field="valor_servico",
                expected=f"<= R$ {po_valor * 1.05:.2f}",
                found=f"R$ {nfse.valor_servico:.2f}",
                severity=DivergenceSeverity.CRITICAL,
                message="Valor da NFSe excede tolerância de 5% sobre o pedido.",
            )
        )
    elif abs(nfse.valor_servico - po_valor) > po_valor * 0.02:
        divergences.append(
            Divergence(
                field="valor_servico",
                expected=f"R$ {po_valor:.2f}",
                found=f"R$ {nfse.valor_servico:.2f}",
                severity=DivergenceSeverity.WARNING,
                message="Valor divergente dentro da tolerância operacional.",
            )
        )

    po_iss = float(po_meta.get("iss_aliquota", 0))
    if abs(nfse.iss_aliquota - po_iss) > 0.01:
        divergences.append(
            Divergence(
                field="iss_aliquota",
                expected=f"{po_iss}%",
                found=f"{nfse.iss_aliquota}%",
                severity=DivergenceSeverity.WARNING,
                message="Alíquota ISS diverge do cadastro fiscal do pedido.",
            )
        )

    po_cod = str(po_meta.get("codigo_servico", "")).strip()
    if po_cod and nfse.codigo_servico.strip() != po_cod:
        divergences.append(
            Divergence(
                field="codigo_servico",
                expected=po_cod,
                found=nfse.codigo_servico,
                severity=DivergenceSeverity.CRITICAL,
                message="Código de serviço não consta no pedido de compra.",
            )
        )

    if "5%" in raw_policy and nfse.valor_servico > po_valor * 1.05:
        pass  # already covered

    return divergences