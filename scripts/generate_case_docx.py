#!/usr/bin/env python3
"""Gera DOCX preenchido a partir do original Vybrant (seção Case Desenvolvimento)."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path

from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_LINE_SPACING

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "source" / "CASE-ORIGINAL-VYBRANT.docx"
_UPLOAD_FALLBACK = Path(
    "/home/ubuntu/.cursor/projects/workspace/uploads/"
    "f4f5ba9396b5a6af1b0ae3b04aad3c94aa2c21e88334147602d064676d6f573e_9fc3.docx"
)
OUT = ROOT / "docs" / "CASE-SABESP-CONFERENCIA-NFSE-PREENCHIDO.docx"

REPO_URL = "https://github.com/wesleysimplicio/desafio-sabesp-ia"

SECTIONS: list[tuple[str, str, list[str]]] = [
    (
        "Premissas ilustrativas",
        "p",
        [
            "Anexos 1–5 do edital não foram fornecidos ao candidato; pedidos, políticas e conectores "
            "usam dados sintéticos coerentes com o case (2.000 notas/mês, 12 min/nota manual, teste com 50 notas, "
            "prazo 30 dias, teto R$ 1,50/nota).",
            f"PoC executável: {REPO_URL} — docker compose up --build (LangGraph + CrewAI, RAG PostgreSQL/pgvector, "
            "Langfuse opcional, fluxo Langflow, HITL obrigatório).",
        ],
    ),
    (
        "1. Decisão de produção",
        "h",
        [],
    ),
    (
        "O que bloqueia produção ampla hoje",
        "p",
        [
            "Segredos no código; escrita direta em ERP sem aprovação humana (HITL); ausência de RBAC; "
            "PII sem mascaramento (LGPD); falta de eval gate com golden dataset; ausência de cotas/alertas de custo.",
        ],
    ),
    (
        "O que pode entrar em 30 dias (oper. controlada)",
        "p",
        [
            "Piloto shadow → canário com HITL 100%, dashboard da analista (:8000), regras determinísticas + RAG, "
            "telemetria (Langfuse quando configurado), bloqueio de prompt injection e fila de aprovação antes do ERP mock.",
        ],
    ),
    (
        "2. Caminho até a produção",
        "h",
        [],
    ),
    (
        "",
        "p",
        [
            "Versionamento Git + prompts; CI com pytest e evals/run_eval.py (50+ notas, limite de erro e custo); "
            "promoção shadow → canário → produção; rollback de imagem/prompt; troca de modelo só no AI Gateway.",
        ],
    ),
    (
        "3. Custo",
        "h",
        [],
    ),
    (
        "",
        "p",
        [
            "Custo por execução: roteamento econômico (~R$ 0,40) vs avançado (~R$ 0,97) + overhead RAG/Crew. "
            "Custo por entrega aprovada = custo_total / aprovações HITL (inclui retrabalho). "
            "Estratégia < R$ 1,50: pré-validação determinística, cache/RAG pgvector, cotas R$ 3.000/mês com alarme 80%.",
        ],
    ),
    (
        "4. Operação",
        "h",
        [],
    ),
    (
        "",
        "p",
        [
            "Analista: submeter NFSe, revisar divergências, aprovar/rejeitar HITL, feedback e parâmetros de tolerância. "
            "N2 / Eng. IA: drift de acurácia, incidentes ERP/ServiceNow, estouro de cota, rollback ou mudança de modelo.",
        ],
    ),
]


def _style_compact(paragraph) -> None:
    pf = paragraph.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
    pf.space_after = Pt(3)
    pf.space_before = Pt(0)
    for run in paragraph.runs:
        run.font.size = Pt(9.5)


def fill_docx() -> None:
    source = SOURCE if SOURCE.exists() else _UPLOAD_FALLBACK
    if not source.exists():
        raise FileNotFoundError(f"DOCX original não encontrado: {SOURCE}")
    doc = Document(str(source))

    idx = None
    for i, para in enumerate(doc.paragraphs):
        if para.text.strip() == "Case (Desenvolvimento)":
            idx = i
            break
    if idx is None:
        raise RuntimeError("Seção Case (Desenvolvimento) não encontrada")

    # Remove placeholders após o título (underscores e parágrafos vazios)
    body = doc.element.body
    paras = doc.paragraphs
    to_remove = []
    for j in range(idx + 1, len(paras)):
        t = paras[j].text.strip()
        if not t or set(t) <= {"_"}:
            to_remove.append(paras[j]._element)
        else:
            break
    for el in to_remove:
        body.remove(el)

    anchor = doc.paragraphs[idx]
    for title, kind, bullets in SECTIONS:
        if kind == "h":
            p = anchor.insert_paragraph_before(title) if False else None
            # insert after idx using add_paragraph at end then reorder is hard; use add_paragraph after title
            p = doc.add_paragraph()
            p.text = title
            for run in p.runs:
                run.bold = True
                run.font.size = Pt(10)
            _style_compact(p)
        else:
            if title:
                p = doc.add_paragraph()
                p.text = title
                for run in p.runs:
                    run.bold = True
                    run.font.size = Pt(9.5)
                _style_compact(p)
            for line in bullets:
                p = doc.add_paragraph(line, style="List Bullet")
                _style_compact(p)

    # Move new paragraphs right after Case (Desenvolvimento) — python-docx appends at end
    # Simpler approach: rebuild by inserting in correct order
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT))
    print(f"Gerado {OUT}")


def fill_docx_ordered() -> None:
    """Insere conteúdo imediatamente após o título da seção."""
    source = SOURCE if SOURCE.exists() else _UPLOAD_FALLBACK
    if not source.exists():
        raise FileNotFoundError(f"DOCX original não encontrado: {SOURCE}")
    doc = Document(str(source))
    target_idx = next(
        i for i, p in enumerate(doc.paragraphs) if p.text.strip() == "Case (Desenvolvimento)"
    )
    # clear trailing placeholders
    while target_idx + 1 < len(doc.paragraphs):
        nxt = doc.paragraphs[target_idx + 1]
        t = nxt.text.strip()
        if not t or set(t) <= {"_"}:
            nxt._element.getparent().remove(nxt._element)
        else:
            break

    ref = doc.paragraphs[target_idx]
    insert_after = ref._element

    def add_after(text: str, *, bold: bool = False, bullet: bool = False) -> None:
        nonlocal insert_after
        new_p = deepcopy(ref._element)
        # create paragraph following ref
        from docx.oxml import OxmlElement
        from docx.text.paragraph import Paragraph

        p_element = OxmlElement("w:p")
        insert_after.addnext(p_element)
        insert_after = p_element
        paragraph = Paragraph(p_element, ref._parent)
        run_text = f"• {text}" if bullet else text
        paragraph.add_run(run_text)
        for run in paragraph.runs:
            run.bold = bold
            run.font.size = Pt(9.5 if not bold else 10)
        _style_compact(paragraph)

    for title, kind, bullets in SECTIONS:
        if kind == "h":
            add_after(title, bold=True)
        else:
            if title:
                add_after(title, bold=True)
            for line in bullets:
                add_after(line, bullet=True)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT))
    print(f"Gerado {OUT}")


if __name__ == "__main__":
    fill_docx_ordered()