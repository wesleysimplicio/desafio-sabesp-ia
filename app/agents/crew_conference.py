"""CrewAI: agentes especializados acionados dentro do nó LangGraph."""

from __future__ import annotations

from crewai import Agent, Crew, Process, Task

from app.config import get_settings


def build_crew(nfse_summary: str, po_summary: str, divergences_text: str) -> Crew:
    llm_model = "openai/gpt-4o-mini"  # resolvido pelo gateway simulado via env em produção

    extractor = Agent(
        role="Especialista em Extração NFSe",
        goal="Extrair e validar campos estruturados da NFSe.",
        backstory="Analista fiscal com foco em NFS-e de serviços corporativos.",
        verbose=False,
        allow_delegation=False,
        llm=llm_model,
    )
    auditor = Agent(
        role="Auditor Fiscal",
        goal="Verificar consistência fiscal (ISS, código de serviço, retenções).",
        backstory="Auditor com experiência em conformidade LC 116.",
        verbose=False,
        allow_delegation=False,
        llm=llm_model,
    )
    validator = Agent(
        role="Validador de Pedido de Compra",
        goal="Cruzar NFSe com pedido de compra e políticas de suprimentos.",
        backstory="Especialista em suprimentos e controles de terceiros.",
        verbose=False,
        allow_delegation=False,
        llm=llm_model,
    )

    task_extract = Task(
        description=f"Extraia e resuma campos críticos da NFSe:\n{nfse_summary}",
        expected_output="Resumo estruturado dos campos NFSe.",
        agent=extractor,
    )
    task_audit = Task(
        description=f"Audite aspectos fiscais. Divergências já detectadas:\n{divergences_text}",
        expected_output="Parecer fiscal objetivo.",
        agent=auditor,
    )
    task_validate = Task(
        description=f"Valide aderência ao pedido e políticas:\nPO: {po_summary}",
        expected_output="Parecer de conformidade com pedido de compra.",
        agent=validator,
    )

    return Crew(
        agents=[extractor, auditor, validator],
        tasks=[task_extract, task_audit, task_validate],
        process=Process.sequential,
        verbose=False,
        memory=False,
    )


def run_crew_summary(nfse_summary: str, po_summary: str, divergences_text: str) -> str:
    """Executa CrewAI; em modo simulado sem API, retorna síntese determinística."""

    if get_settings().ai_gateway_mode == "simulated":
        return (
            "[CrewAI/simulado] Extração OK | Auditoria fiscal revisada | "
            f"Validação PO: {po_summary[:120]}... | Divergências: {divergences_text or 'nenhuma'}"
        )
    crew = build_crew(nfse_summary, po_summary, divergences_text)
    result = crew.kickoff()
    return str(result)