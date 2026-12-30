# Desafio Sabesp (Vybrant) — Conferência NFSe com LLMOps

Solução executável de referência para conferência de **Notas Fiscais de Serviço (NFSe)** contra pedidos de compra, com **LangGraph**, **CrewAI**, **RAG PostgreSQL/pgvector**, **Langfuse** (opcional), **HITL obrigatório**, eval gate de **50 notas** e esteira CI/CD.

## Documento do case (entrega escrita)

- Markdown: [docs/CASE-SABESP-CONFERENCIA-NFSE.md](docs/CASE-SABESP-CONFERENCIA-NFSE.md)
- PDF (≤ 3 páginas): [docs/CASE-SABESP-CONFERENCIA-NFSE.pdf](docs/CASE-SABESP-CONFERENCIA-NFSE.pdf)
- DOCX preenchido (seção *Case Desenvolvimento*): [docs/CASE-SABESP-CONFERENCIA-NFSE-PREENCHIDO.docx](docs/CASE-SABESP-CONFERENCIA-NFSE-PREENCHIDO.docx)

Parâmetros do case: **2.000 notas/mês**, conferência manual **12 min/nota**, teste piloto **50 notas**, prazo **30 dias**, teto **R$ 1,50/nota (R$ 3.000/mês)**.

## Arquitetura

- Diagramas: [docs/ARQUITETURA.md](docs/ARQUITETURA.md)
- Fluxo Langflow: [architecture/langflow-nfse-pipeline.json](architecture/langflow-nfse-pipeline.json)

```mermaid
flowchart TB
  WEB[Dashboard :8000] --> API[FastAPI Clean Architecture]
  API --> G[LangGraph]
  G --> RAG[(pgvector)]
  G --> C[CrewAI]
  C --> GW[AI Gateway simulated/live]
  G --> HITL[HITL fila]
  HITL --> ERP[ERP mock]
  G --> OBS[Langfuse + telemetry_events]
```

## Subir tudo (1 comando)

```bash
docker compose up --build
```

| Serviço | Porta | Descrição |
|--------|-------|-----------|
| `app` | **8000** | Dashboard, API, HITL |
| `postgres` | 5432 | RAG + métricas + telemetria local |

Modo padrão: `AI_GATEWAY_MODE=simulated` (**sem chaves externas**). Configure `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` no `.env` para exportar traces.

### Operação no navegador

1. Abra [http://localhost:8000](http://localhost:8000)
2. Escolha caso pronto (conforme, divergência valor/CNPJ, serviço fora do pedido, prompt injection)
3. Acompanhe divergências, modelo roteado e custo
4. Aprove/rejeite em [http://localhost:8000/hitl](http://localhost:8000/hitl) (RBAC: papel aprovador)

## Testes e avaliação

```bash
# Com Postgres local (ou docker compose up postgres -d)
export DATABASE_URL=postgresql+psycopg2://nfse:nfse@localhost:5432/nfse_conference
psql "$DATABASE_URL" -f scripts/init_db.sql
pip install -r requirements.txt
pytest
python evals/run_eval.py
python scripts/generate_case_pdf.py
```

O eval gate falha (`exit 1`) se acurácia < 88%, houver falso positivo crítico ou custo médio por nota conforme > R$ 1,50.

## Estrutura

```
app/                 # Domínio, agentes LangGraph/CrewAI, infra, API
evals/               # Golden dataset 50 + run_eval.py
infra/terraform/     # IaC cloud ilustrativa
.github/workflows/   # CI: ruff, pytest, eval, PDF, docker build
```

## Stack solicitada

- **LangGraph** — orquestração com state machine explícita  
- **CrewAI** — agentes de Extração, Auditoria Fiscal e Validação PC  
- **PostgreSQL + pgvector** — RAG de políticas/pedidos  
- **Langfuse** — observabilidade (opcional via env)  
- **Langflow** — export JSON para visão visual do pipeline  

## Premissas ilustrativas

O candidato recebeu apenas o `.docx` principal (sem os 5 anexos). Pedidos, políticas e números operacionais usam dados sintéticos coerentes com o enunciado — ver seção no documento do case.